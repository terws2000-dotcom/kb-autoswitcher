"""Pure-Python /dev/input/event* keyboard discovery and non-blocking event reader."""

import fcntl
import glob
import os
import struct
from dataclasses import dataclass

from keymap import EV_KEY, KEY_A, KEY_ENTER, KEY_Q, KEY_SPACE, KEY_Z
from uinput_kbd import INPUT_EVENT_STRUCT, VIRTUAL_DEVICE_NAME

# Linux x86_64 evdev ioctl constants (verified against linux/input.h)
EVIOCGNAME_256 = 0x81004506
EVIOCGBIT_0_8 = 0x80084520
EVIOCGBIT_KEY_96 = 0x80604521

EVENT_SIZE = INPUT_EVENT_STRUCT.size  # 24 bytes on 64-bit Linux


def _bit_is_set(buf: bytes, bit: int) -> bool:
    byte_idx = bit // 8
    if byte_idx >= len(buf):
        return False
    return bool(buf[byte_idx] & (1 << (bit % 8)))


BTN_LEFT = 0x110   # 272
BTN_RIGHT = 0x111  # 273
BTN_MIDDLE = 0x112 # 274
POINTER_BUTTONS = {BTN_LEFT, BTN_RIGHT, BTN_MIDDLE}


def _classify_device(fd: int, name: str) -> str | None:
    """Return 'kbd', 'pointer', or None (skip our own virtual device and irrelevant devices)."""
    low = name.lower()
    if VIRTUAL_DEVICE_NAME in low or "autoswitcher" in low:
        return None

    # Check EV_KEY support
    ev_bits = bytearray(8)
    try:
        fcntl.ioctl(fd, EVIOCGBIT_0_8, ev_bits)
    except OSError:
        return None
    if not _bit_is_set(ev_bits, EV_KEY):
        return None

    key_bits = bytearray(96)
    try:
        fcntl.ioctl(fd, EVIOCGBIT_KEY_96, key_bits)
    except OSError:
        return None

    required_kbd = (KEY_Q, KEY_A, KEY_Z, KEY_SPACE, KEY_ENTER)
    if all(_bit_is_set(key_bits, k) for k in required_kbd):
        return "kbd"

    if _bit_is_set(key_bits, BTN_LEFT):
        return "pointer"

    return None


@dataclass
class KeyEvent:
    code: int
    value: int  # 0 = release, 1 = press, 2 = repeat
    timestamp: float


class KeyboardDevice:
    def __init__(self, path: str, fd: int, name: str, kind: str = "kbd") -> None:
        self.path = path
        self.fd = fd
        self.name = name
        self.kind = kind

    def read_events(self) -> list[KeyEvent]:
        """Read all currently buffered EV_KEY events without blocking."""
        events: list[KeyEvent] = []
        try:
            data = os.read(self.fd, EVENT_SIZE * 64)
        except BlockingIOError:
            return events
        except OSError:
            raise

        count = len(data) // EVENT_SIZE
        for i in range(count):
            sec, usec, ev_type, code, value = INPUT_EVENT_STRUCT.unpack_from(
                data, i * EVENT_SIZE
            )
            if ev_type == EV_KEY:
                events.append(KeyEvent(code=code, value=value, timestamp=sec + usec / 1e6))
        return events

    def close(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass


def discover_keyboards(existing_paths: set[str] | None = None) -> tuple[list[KeyboardDevice], bool]:
    """Scan /dev/input/event* and open any newly found physical keyboards.

    Returns (new_devices, permission_denied_any).
    """
    existing = existing_paths or set()
    found: list[KeyboardDevice] = []
    perm_denied = False

    for path in sorted(glob.glob("/dev/input/event*")):
        if path in existing:
            continue
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except PermissionError:
            perm_denied = True
            continue
        except OSError:
            continue

        name_buf = bytearray(256)
        try:
            fcntl.ioctl(fd, EVIOCGNAME_256, name_buf)
            name = name_buf.split(b"\x00", 1)[0].decode("utf-8", errors="ignore")
        except OSError:
            os.close(fd)
            continue

        kind = _classify_device(fd, name)
        if kind is not None:
            found.append(KeyboardDevice(path=path, fd=fd, name=name, kind=kind))
        else:
            os.close(fd)

    return found, perm_denied
