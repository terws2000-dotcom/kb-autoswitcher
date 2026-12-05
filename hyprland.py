"""Hyprland IPC integration: layout tracking, window focus tracking, and layout switching."""

import json
import os
import socket
import subprocess


def _hypr_socket_path(name: str) -> str | None:
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    if not sig:
        return None
    candidates = []
    if xdg:
        candidates.append(os.path.join(xdg, "hypr", sig, name))
    candidates.append(os.path.join("/tmp/hypr", sig, name))
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _lang_from_keymap_name(name: str) -> str | None:
    low = name.lower()
    if "russian" in low or "рус" in low or low == "ru":
        return "ru"
    if "english" in low or low.startswith("us"):
        return "en"
    return None


class HyprlandController:
    """Tracks active keyboard layout and active window class via Hyprland IPC."""

    def __init__(self, en_index: int = 0, ru_index: int = 1) -> None:
        self.en_index = en_index
        self.ru_index = ru_index
        self.current_lang: str = "en"
        self.active_window_class: str = ""
        self.main_keyboard_name: str = ""
        self._sock: socket.socket | None = None
        self._recv_buf: str = ""

        self.refresh_state()
        self.connect_events()

    def refresh_state(self) -> None:
        """Query initial layout and active window from hyprctl."""
        try:
            out = subprocess.check_output(
                ["hyprctl", "devices", "-j"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            )
            data = json.loads(out)
            keyboards = data.get("keyboards", [])
            main_kbd = next((k for k in keyboards if k.get("main")), None)
            if main_kbd is None and keyboards:
                main_kbd = keyboards[0]
            if main_kbd:
                self.main_keyboard_name = main_kbd.get("name", "")
                idx = main_kbd.get("active_layout_index", 0)
                lang = _lang_from_keymap_name(main_kbd.get("active_keymap", ""))
                if lang:
                    self.current_lang = lang
                else:
                    self.current_lang = "ru" if idx == self.ru_index else "en"
        except Exception:
            pass

        try:
            out = subprocess.check_output(
                ["hyprctl", "activewindow", "-j"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            )
            win = json.loads(out)
            self.active_window_class = (win.get("class") or "").lower()
        except Exception:
            pass

    def connect_events(self) -> None:
        """Connect to Hyprland's .socket2.sock for real-time layout/window events."""
        self.close()
        sock_path = _hypr_socket_path(".socket2.sock")
        if not sock_path:
            return
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(sock_path)
            s.setblocking(False)
            self._sock = s
            self._recv_buf = ""
        except OSError:
            self._sock = None

    @property
    def fd(self) -> int | None:
        return self._sock.fileno() if self._sock else None

    def read_events(self) -> list[tuple[str, str]]:
        """Read pending Hyprland IPC events. Returns list of (event_name, payload)."""
        if not self._sock:
            return []
        try:
            chunk = self._sock.recv(4096)
        except BlockingIOError:
            return []
        except OSError:
            self.close()
            return []

        if not chunk:
            self.close()
            return []

        self._recv_buf += chunk.decode("utf-8", errors="ignore")
        events: list[tuple[str, str]] = []
        while "\n" in self._recv_buf:
            line, self._recv_buf = self._recv_buf.split("\n", 1)
            if ">>" not in line:
                continue
            ev_name, payload = line.split(">>", 1)
            if ev_name == "activelayout":
                # Format: KEYBOARD_NAME,LAYOUT_NAME
                if "," in payload:
                    kbd_name, layout_name = payload.rsplit(",", 1)
                    if (
                        not self.main_keyboard_name
                        or kbd_name == self.main_keyboard_name
                    ):
                        lang = _lang_from_keymap_name(layout_name)
                        if lang:
                            self.current_lang = lang
            elif ev_name == "activewindow":
                # Format: WINDOW_CLASS,WINDOW_TITLE
                win_class = payload.split(",", 1)[0].lower()
                self.active_window_class = win_class
            events.append((ev_name, payload))
        return events

    def switch_layout(self, target_lang: str) -> bool:
        """Switch Hyprland keyboard layout on all keyboards to 'en' or 'ru'."""
        idx = self.ru_index if target_lang == "ru" else self.en_index
        try:
            subprocess.run(
                ["hyprctl", "switchxkblayout", "all", str(idx)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
                check=True,
            )
            self.current_lang = target_lang
            return True
        except Exception:
            return False

    def close(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
