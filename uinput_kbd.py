"""Pure-Python /dev/uinput virtual keyboard for erasing & replaying keystrokes."""

import fcntl
import os
import struct
import time

from keymap import (
    EV_KEY,
    EV_SYN,
    KEY_BACKSPACE,
    KEY_LEFTSHIFT,
    KEY_MAP,
    KEY_SPACE,
    SYN_REPORT,
    Keystroke,
)

VIRTUAL_DEVICE_NAME = "kb-autoswitcher-virtual"

# Linux x86_64 ioctl constants (verified against linux/uinput.h)
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502

BUS_VIRTUAL = 0x06

# struct input_event { timeval (16 bytes on 64-bit), __u16 type, __u16 code, __s32 value }
INPUT_EVENT_STRUCT = struct.Struct("llHHi")
# struct uinput_setup { input_id (4x uint16), char name[80], uint32 ff_effects_max }
UINPUT_SETUP_STRUCT = struct.Struct("HHHH80sI")


class VirtualKeyboard:
    """Creates a uinput virtual keyboard capable of sending Backspaces & replaying keys."""

    def __init__(self, name: str = VIRTUAL_DEVICE_NAME) -> None:
        self.name = name
        self._fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        try:
            fcntl.ioctl(self._fd, UI_SET_EVBIT, EV_KEY)
            fcntl.ioctl(self._fd, UI_SET_EVBIT, EV_SYN)

            # Register all keys we might ever emit
            keys_to_enable = set(KEY_MAP.keys()) | {
                KEY_BACKSPACE,
                KEY_LEFTSHIFT,
                KEY_SPACE,
            }
            for code in keys_to_enable:
                fcntl.ioctl(self._fd, UI_SET_KEYBIT, code)

            setup = UINPUT_SETUP_STRUCT.pack(
                BUS_VIRTUAL,
                0x1234,
                0x5678,
                1,
                name.encode("utf-8")[:79],
                0,
            )
            fcntl.ioctl(self._fd, UI_DEV_SETUP, setup)
            fcntl.ioctl(self._fd, UI_DEV_CREATE)
            # Give udev/libinput/Hyprland a moment to register the virtual keyboard
            time.sleep(0.15)
        except Exception:
            self.close()
            raise

    def _emit(self, ev_type: int, code: int, value: int) -> None:
        now = time.time()
        sec = int(now)
        usec = int((now - sec) * 1_000_000)
        os.write(self._fd, INPUT_EVENT_STRUCT.pack(sec, usec, ev_type, code, value))

    def _syn(self) -> None:
        self._emit(EV_SYN, SYN_REPORT, 0)

    def tap_key(self, code: int, shift: bool = False, delay: float = 0.004) -> None:
        if shift:
            self._emit(EV_KEY, KEY_LEFTSHIFT, 1)
            self._syn()
            time.sleep(delay)

        self._emit(EV_KEY, code, 1)
        self._syn()
        time.sleep(delay)
        self._emit(EV_KEY, code, 0)
        self._syn()

        if shift:
            time.sleep(delay)
            self._emit(EV_KEY, KEY_LEFTSHIFT, 0)
            self._syn()

        time.sleep(delay)

    def send_backspaces(self, count: int, delay: float = 0.004) -> None:
        for _ in range(count):
            self.tap_key(KEY_BACKSPACE, shift=False, delay=delay)

    def replay_strokes(
        self,
        strokes: list[Keystroke],
        append_space: bool = False,
        delay: float = 0.004,
    ) -> None:
        for s in strokes:
            self.tap_key(s.code, shift=s.shift, delay=delay)
        if append_space:
            self.tap_key(KEY_SPACE, shift=False, delay=delay)

    def close(self) -> None:
        if self._fd >= 0:
            try:
                fcntl.ioctl(self._fd, UI_DEV_DESTROY)
            except OSError:
                pass
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = -1
