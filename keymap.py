"""Linux evdev keycodes and US <-> Russian (ЙЦУКЕН) layout mappings."""

from dataclasses import dataclass

# Linux input event types
EV_SYN = 0x00
EV_KEY = 0x01
SYN_REPORT = 0x00

# Modifier & control keycodes (from linux/input-event-codes.h)
KEY_ESC = 1
KEY_1 = 2
KEY_2 = 3
KEY_3 = 4
KEY_4 = 5
KEY_5 = 6
KEY_6 = 7
KEY_7 = 8
KEY_8 = 9
KEY_9 = 10
KEY_0 = 11
KEY_MINUS = 12
KEY_EQUAL = 13
KEY_BACKSPACE = 14
KEY_TAB = 15
KEY_Q = 16
KEY_W = 17
KEY_E = 18
KEY_R = 19
KEY_T = 20
KEY_Y = 21
KEY_U = 22
KEY_I = 23
KEY_O = 24
KEY_P = 25
KEY_LEFTBRACE = 26
KEY_RIGHTBRACE = 27
KEY_ENTER = 28
KEY_LEFTCTRL = 29
KEY_A = 30
KEY_S = 31
KEY_D = 32
KEY_F = 33
KEY_G = 34
KEY_H = 35
KEY_J = 36
KEY_K = 37
KEY_L = 38
KEY_SEMICOLON = 39
KEY_APOSTROPHE = 40
KEY_GRAVE = 41
KEY_LEFTSHIFT = 42
KEY_BACKSLASH = 43
KEY_Z = 44
KEY_X = 45
KEY_C = 46
KEY_V = 47
KEY_B = 48
KEY_N = 49
KEY_M = 50
KEY_COMMA = 51
KEY_DOT = 52
KEY_SLASH = 53
KEY_RIGHTSHIFT = 54
KEY_LEFTALT = 56
KEY_SPACE = 57
KEY_CAPSLOCK = 58
KEY_SCROLLLOCK = 70
KEY_KPENTER = 96
KEY_RIGHTCTRL = 97
KEY_RIGHTALT = 100
KEY_HOME = 102
KEY_UP = 103
KEY_PAGEUP = 104
KEY_LEFT = 105
KEY_RIGHT = 106
KEY_END = 107
KEY_DOWN = 108
KEY_PAGEDOWN = 109
KEY_INSERT = 110
KEY_DELETE = 111
KEY_PAUSE = 119
KEY_LEFTMETA = 125
KEY_RIGHTMETA = 126

SHIFT_KEYS = {KEY_LEFTSHIFT, KEY_RIGHTSHIFT}
CTRL_KEYS = {KEY_LEFTCTRL, KEY_RIGHTCTRL}
ALT_KEYS = {KEY_LEFTALT, KEY_RIGHTALT}
META_KEYS = {KEY_LEFTMETA, KEY_RIGHTMETA}
MODIFIER_KEYS = SHIFT_KEYS | CTRL_KEYS | ALT_KEYS | META_KEYS

RESET_KEYS = {
    KEY_ESC,
    KEY_TAB,
    KEY_ENTER,
    KEY_KPENTER,
    KEY_HOME,
    KEY_UP,
    KEY_PAGEUP,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_END,
    KEY_DOWN,
    KEY_PAGEDOWN,
    KEY_INSERT,
    KEY_DELETE,
}

DIGIT_KEYS = {
    KEY_1, KEY_2, KEY_3, KEY_4, KEY_5,
    KEY_6, KEY_7, KEY_8, KEY_9, KEY_0,
}

# Maps evdev keycode -> (en_lower, en_upper, ru_lower, ru_upper)
# Covers all keys that produce letters in either US English or Russian ЙЦУКЕН.
KEY_MAP: dict[int, tuple[str, str, str, str]] = {
    KEY_Q: ("q", "Q", "й", "Й"),
    KEY_W: ("w", "W", "ц", "Ц"),
    KEY_E: ("e", "E", "у", "У"),
    KEY_R: ("r", "R", "к", "К"),
    KEY_T: ("t", "T", "е", "Е"),
    KEY_Y: ("y", "Y", "н", "Н"),
    KEY_U: ("u", "U", "г", "Г"),
    KEY_I: ("i", "I", "ш", "Ш"),
    KEY_O: ("o", "O", "щ", "Щ"),
    KEY_P: ("p", "P", "з", "З"),
    KEY_LEFTBRACE: ("[", "{", "х", "Х"),
    KEY_RIGHTBRACE: ("]", "}", "ъ", "Ъ"),
    KEY_A: ("a", "A", "ф", "Ф"),
    KEY_S: ("s", "S", "ы", "Ы"),
    KEY_D: ("d", "D", "в", "В"),
    KEY_F: ("f", "F", "а", "А"),
    KEY_G: ("g", "G", "п", "П"),
    KEY_H: ("h", "H", "р", "Р"),
    KEY_J: ("j", "J", "о", "О"),
    KEY_K: ("k", "K", "л", "Л"),
    KEY_L: ("l", "L", "д", "Д"),
    KEY_SEMICOLON: (";", ":", "ж", "Ж"),
    KEY_APOSTROPHE: ("'", '"', "э", "Э"),
    KEY_GRAVE: ("`", "~", "ё", "Ё"),
    KEY_Z: ("z", "Z", "я", "Я"),
    KEY_X: ("x", "X", "ч", "Ч"),
    KEY_C: ("c", "C", "с", "С"),
    KEY_V: ("v", "V", "м", "М"),
    KEY_B: ("b", "B", "и", "И"),
    KEY_N: ("n", "N", "т", "Т"),
    KEY_M: ("m", "M", "ь", "Ь"),
    KEY_COMMA: (",", "<", "б", "Б"),
    KEY_DOT: (".", ">", "ю", "Ю"),
}

# Keys that are punctuation in EN but letters in RU
EN_PUNCT_RU_LETTER_KEYS = {
    KEY_LEFTBRACE,
    KEY_RIGHTBRACE,
    KEY_SEMICOLON,
    KEY_APOSTROPHE,
    KEY_GRAVE,
    KEY_COMMA,
    KEY_DOT,
}

# Reverse lookup for testing/utilities: char -> (keycode, shift, lang)
CHAR_TO_KEY: dict[str, tuple[int, bool, str]] = {}
for _code, (_en_l, _en_u, _ru_l, _ru_u) in KEY_MAP.items():
    CHAR_TO_KEY[_en_l] = (_code, False, "en")
    CHAR_TO_KEY[_en_u] = (_code, True, "en")
    CHAR_TO_KEY[_ru_l] = (_code, False, "ru")
    CHAR_TO_KEY[_ru_u] = (_code, True, "ru")

HOTKEY_NAMES: dict[str, int] = {
    "PAUSE": KEY_PAUSE,
    "SCROLLLOCK": KEY_SCROLLLOCK,
    "INSERT": KEY_INSERT,
}


@dataclass(frozen=True)
class Keystroke:
    code: int
    shift: bool


def keystrokes_to_text(strokes: list[Keystroke], lang: str) -> str:
    """Render a list of Keystrokes as text in 'en' or 'ru'."""
    out: list[str] = []
    for s in strokes:
        entry = KEY_MAP.get(s.code)
        if entry is None:
            continue
        if lang == "en":
            out.append(entry[1] if s.shift else entry[0])
        else:
            out.append(entry[3] if s.shift else entry[2])
    return "".join(out)


def text_to_keystrokes(text: str) -> list[Keystroke]:
    """Convert a string (EN or RU) to Keystroke list (for testing)."""
    strokes: list[Keystroke] = []
    for ch in text:
        info = CHAR_TO_KEY.get(ch)
        if info is not None:
            strokes.append(Keystroke(code=info[0], shift=info[1]))
    return strokes
