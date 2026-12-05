#!/usr/bin/env python3
"""kb-autoswitcher: Automatic EN <-> RU keyboard layout switcher for Hyprland/Wayland."""

import argparse
import json
import logging
import os
import selectors
import signal
import subprocess
import sys
import time
from pathlib import Path

from detector import LayoutDetector, MODEL_PATH
from evdev_reader import KeyboardDevice, POINTER_BUTTONS, discover_keyboards
from hyprland import HyprlandController
from keymap import (
    ALT_KEYS,
    CTRL_KEYS,
    DIGIT_KEYS,
    HOTKEY_NAMES,
    KEY_BACKSLASH,
    KEY_BACKSPACE,
    KEY_EQUAL,
    KEY_MAP,
    KEY_MINUS,
    KEY_SLASH,
    KEY_SPACE,
    META_KEYS,
    MODIFIER_KEYS,
    RESET_KEYS,
    SHIFT_KEYS,
    Keystroke,
    keystrokes_to_text,
)
from uinput_kbd import VirtualKeyboard

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"

TAINT_KEYS = DIGIT_KEYS | {KEY_MINUS, KEY_EQUAL, KEY_SLASH, KEY_BACKSLASH}


def load_config(path: Path) -> dict:
    defaults = {
        "en_layout_index": 0,
        "ru_layout_index": 1,
        "min_chars_midword": 3,
        "word_timeout_seconds": 3.0,
        "key_replay_delay_ms": 4,
        "layout_switch_settle_ms": 20,
        "manual_convert_key": "PAUSE",
        "excluded_window_classes": [
            "keepassxc",
            "1password",
            "bitwarden",
            "org.keepassxc.keepassxc",
            "pinentry-gtk",
            "pinentry-qt",
            "gcr-prompter",
        ],
        "notify_on_switch": False,
        "debug": False,
    }
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
            defaults.update(user_cfg)
        except Exception as e:
            logging.warning("Failed to parse %s: %s (using defaults)", path, e)
    return defaults


class AutoSwitcherDaemon:
    def __init__(self, cfg: dict, dry_run: bool = False) -> None:
        self.cfg = cfg
        self.dry_run = dry_run
        self.running = True

        if not MODEL_PATH.exists():
            logging.info("Language model not found, building %s ...", MODEL_PATH)
            import build_model
            build_model.main()

        self.detector = LayoutDetector(MODEL_PATH)
        self.hypr = HyprlandController(
            en_index=int(cfg["en_layout_index"]),
            ru_index=int(cfg["ru_layout_index"]),
        )
        self.vkbd: VirtualKeyboard | None = None if dry_run else VirtualKeyboard()

        self.selector = selectors.DefaultSelector()
        self.keyboards: dict[int, KeyboardDevice] = {}

        # Modifier & word buffer state
        self.pressed_mods: set[int] = set()
        self.word_buf: list[Keystroke] = []
        self.word_tainted: bool = False
        self.already_switched_word: bool = False
        self.last_key_time: float = 0.0

        # Last word memory for manual convert / undo hotkey
        self.last_word_strokes: list[Keystroke] = []
        self.last_word_had_space: bool = False
        self.last_word_time: float = 0.0

        self.excluded_classes = {
            c.lower() for c in cfg.get("excluded_window_classes", [])
        }
        hotkey_name = str(cfg.get("manual_convert_key", "PAUSE")).upper()
        self.manual_hotkey: int | None = HOTKEY_NAMES.get(hotkey_name)

        self.replay_delay = max(1, int(cfg.get("key_replay_delay_ms", 4))) / 1000.0
        self.settle_delay = max(5, int(cfg.get("layout_switch_settle_ms", 20))) / 1000.0
        self.min_chars_midword = max(2, int(cfg.get("min_chars_midword", 3)))
        self.word_timeout = float(cfg.get("word_timeout_seconds", 3.0))

    def _reset_word(self) -> None:
        self.word_buf.clear()
        self.word_tainted = False
        self.already_switched_word = False

    def _is_window_excluded(self) -> bool:
        win = self.hypr.active_window_class
        return bool(win and win in self.excluded_classes)

    def _register_hypr_socket(self) -> None:
        fd = self.hypr.fd
        if fd is not None:
            try:
                self.selector.register(fd, selectors.EVENT_READ, data=("hypr", None))
            except KeyError:
                pass

    def _scan_keyboards(self, initial: bool = False) -> bool:
        existing_paths = {d.path for d in self.keyboards.values()}
        new_devs, perm_denied = discover_keyboards(existing_paths)
        for dev in new_devs:
            self.keyboards[dev.fd] = dev
            self.selector.register(dev.fd, selectors.EVENT_READ, data=("input", dev))
            logging.info("Attached %s: %s (%s)", dev.kind, dev.name, dev.path)

        has_kbd = any(d.kind == "kbd" for d in self.keyboards.values())
        if initial and not has_kbd:
            if perm_denied:
                logging.error(
                    "Нет доступа к /dev/input/event* (Permission denied).\n"
                    "Выполните один раз:\n"
                    "  sudo usermod -aG input $USER\n"
                    "и перезайдите в сессию (или для мгновенного запуска без перезахода:\n"
                    "  sudo setfacl -m u:$USER:r /dev/input/event*)"
                )
            else:
                logging.error("Не найдено ни одной физической клавиатуры в /dev/input/event*")
            return False
        return True

    def _notify(self, old_text: str, new_text: str, target_lang: str) -> None:
        if not self.cfg.get("notify_on_switch"):
            return
        try:
            subprocess.Popen(
                [
                    "notify-send",
                    "-t",
                    "1200",
                    "-u",
                    "low",
                    f"Раскладка → {target_lang.upper()}",
                    f"{old_text} → {new_text}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass

    def _perform_switch(
        self,
        strokes: list[Keystroke],
        had_space: bool,
        reason: str,
    ) -> None:
        if not strokes:
            return
        cur_lang = self.hypr.current_lang
        target_lang = "ru" if cur_lang == "en" else "en"
        old_text = keystrokes_to_text(strokes, cur_lang)
        new_text = keystrokes_to_text(strokes, target_lang)

        logging.info(
            "[%s] %s -> %s: '%s' -> '%s'%s",
            reason,
            cur_lang.upper(),
            target_lang.upper(),
            old_text,
            new_text,
            " (+space)" if had_space else "",
        )

        if self.dry_run or self.vkbd is None:
            return

        bs_count = len(strokes) + (1 if had_space else 0)
        self.vkbd.send_backspaces(bs_count, delay=self.replay_delay)
        if self.hypr.switch_layout(target_lang):
            time.sleep(self.settle_delay)
            self.vkbd.replay_strokes(
                strokes,
                append_space=had_space,
                delay=self.replay_delay,
            )
            self._notify(old_text, new_text, target_lang)

    def _handle_key_event(self, code: int, value: int, now: float) -> None:
        # Track modifier key states (1=press, 2=repeat, 0=release)
        if code in MODIFIER_KEYS:
            if value == 0:
                self.pressed_mods.discard(code)
            else:
                self.pressed_mods.add(code)
            return

        # Only react to key press (1) and key repeat (2 for backspace)
        if value == 0:
            return

        # Ignore shortcuts with Ctrl / Alt / Super held
        if self.pressed_mods & (CTRL_KEYS | ALT_KEYS | META_KEYS):
            self._reset_word()
            return

        # Manual convert / undo hotkey (e.g. Pause)
        if self.manual_hotkey is not None and code == self.manual_hotkey and value == 1:
            if self.word_buf:
                strokes = list(self.word_buf)
                self._perform_switch(strokes, had_space=False, reason="manual")
                self.already_switched_word = True
            elif self.last_word_strokes and (now - self.last_word_time) < 10.0:
                self._perform_switch(
                    list(self.last_word_strokes),
                    had_space=self.last_word_had_space,
                    reason="manual/undo",
                )
            return

        # Timeout between words
        if self.last_key_time and (now - self.last_key_time) > self.word_timeout:
            self._reset_word()
        self.last_key_time = now

        # Backspace pops last buffered character
        if code == KEY_BACKSPACE:
            if self.word_buf:
                self.word_buf.pop()
                if not self.word_buf:
                    self._reset_word()
            return

        # Navigation / control keys reset the current word
        if code in RESET_KEYS:
            self._reset_word()
            return

        # Space finishes the current word (may trigger word-end switch for short words)
        if code == KEY_SPACE:
            if value == 1 and self.word_buf:
                strokes_copy = list(self.word_buf)
                self.last_word_strokes = strokes_copy
                self.last_word_had_space = True
                self.last_word_time = now

                if (
                    not self.word_tainted
                    and not self.already_switched_word
                    and not self._is_window_excluded()
                ):
                    if self.detector.should_switch_word_end(
                        strokes_copy, self.hypr.current_lang
                    ):
                        self._perform_switch(
                            strokes_copy, had_space=True, reason="word-end"
                        )
            self._reset_word()
            return

        # Digits, slashes, hyphens taint the current word (paths, flags, passwords, URLs)
        if code in TAINT_KEYS:
            self.word_tainted = True
            return

        # Ignore key repeat for normal letters to avoid weirdness
        if value != 1:
            return

        # Printable character in KEY_MAP
        if code in KEY_MAP:
            shift = bool(self.pressed_mods & SHIFT_KEYS)
            self.word_buf.append(Keystroke(code=code, shift=shift))
            self.last_word_strokes = list(self.word_buf)
            self.last_word_had_space = False
            self.last_word_time = now

            if (
                not self.word_tainted
                and not self.already_switched_word
                and not self._is_window_excluded()
            ):
                if self.detector.should_switch_midword(
                    self.word_buf,
                    self.hypr.current_lang,
                    min_chars=self.min_chars_midword,
                ):
                    self._perform_switch(
                        list(self.word_buf), had_space=False, reason="mid-word"
                    )
                    self.already_switched_word = True
            return

        # Any other unknown key resets buffer
        self._reset_word()

    def run(self) -> int:
        if not self._scan_keyboards(initial=True):
            return 1
        self._register_hypr_socket()

        logging.info(
            "kb-autoswitcher started | layout=%s | window=%s | manual_hotkey=%s | dry_run=%s",
            self.hypr.current_lang.upper(),
            self.hypr.active_window_class or "<unknown>",
            self.cfg.get("manual_convert_key", "PAUSE"),
            self.dry_run,
        )

        last_rescan = time.monotonic()
        while self.running:
            try:
                ready = self.selector.select(timeout=1.0)
            except InterruptedError:
                continue

            now = time.monotonic()
            for key, _ in ready:
                kind, obj = key.data
                if kind == "hypr":
                    prev_lang = self.hypr.current_lang
                    events = self.hypr.read_events()
                    for ev_name, _ in events:
                        if ev_name == "activewindow":
                            self._reset_word()
                            logging.debug("Active window -> %s", self.hypr.active_window_class)
                        elif ev_name == "activelayout":
                            if self.hypr.current_lang != prev_lang:
                                logging.debug("Layout -> %s", self.hypr.current_lang)
                    if self.hypr.fd is None:
                        try:
                            self.selector.unregister(key.fd)
                        except KeyError:
                            pass
                elif kind == "input":
                    dev: KeyboardDevice = obj
                    try:
                        events = dev.read_events()
                    except OSError:
                        logging.info("Device disconnected: %s", dev.name)
                        try:
                            self.selector.unregister(dev.fd)
                        except KeyError:
                            pass
                        self.keyboards.pop(dev.fd, None)
                        dev.close()
                        continue

                    if dev.kind == "pointer":
                        for ev in events:
                            if ev.code in POINTER_BUTTONS and ev.value == 1:
                                self._reset_word()
                    else:
                        for ev in events:
                            self._handle_key_event(ev.code, ev.value, now)

            # Periodic hotplug scan & Hyprland socket reconnect
            if now - last_rescan >= 5.0:
                last_rescan = now
                self._scan_keyboards(initial=False)
                if self.hypr.fd is None:
                    self.hypr.connect_events()
                    self._register_hypr_socket()

        self.cleanup()
        return 0

    def stop(self) -> None:
        self.running = False

    def cleanup(self) -> None:
        for dev in list(self.keyboards.values()):
            dev.close()
        self.keyboards.clear()
        self.hypr.close()
        if self.vkbd:
            self.vkbd.close()
        self.selector.close()
        logging.info("kb-autoswitcher stopped.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Automatic EN <-> RU keyboard layout switcher for Hyprland/Wayland."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help="Path to config.json",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Detect mismatches and log them without switching layout or injecting keys",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose debug logging",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    level = logging.DEBUG if (args.debug or cfg.get("debug")) else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    daemon = AutoSwitcherDaemon(cfg, dry_run=args.dry_run)

    def _handle_sig(signum, _frame):
        daemon.stop()

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    sys.exit(daemon.run())


if __name__ == "__main__":
    main()
