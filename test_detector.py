#!/usr/bin/env python3
"""Unit tests simulating real character-by-character typing for LayoutDetector."""

from detector import LayoutDetector
from keymap import keystrokes_to_text, text_to_keystrokes


def simulate_typing(detector: LayoutDetector, intended_text: str, active_lang: str):
    """Simulate typing `intended_text` while `active_lang` is active.

    Returns (switched: bool, trigger: str, chars_at_switch: int, converted_prefix: str).
    """
    strokes = text_to_keystrokes(intended_text)
    buf = []
    for i, s in enumerate(strokes, 1):
        buf.append(s)
        if detector.should_switch_midword(buf, active_lang):
            other = "ru" if active_lang == "en" else "en"
            return True, "midword", i, keystrokes_to_text(buf, other)
    if detector.should_switch_word_end(buf, active_lang):
        other = "ru" if active_lang == "en" else "en"
        return True, "space", len(buf), keystrokes_to_text(buf, other)
    return False, "none", 0, ""


def main() -> None:
    det = LayoutDetector()
    failures = []

    # 1. Russian words typed while EN layout is active -> MUST SWITCH
    ru_in_en = [
        "привет", "короче", "сделай", "автоматизация", "раскладка", "клавиатура",
        "спасибо", "пожалуйста", "нормально", "хорошо", "сегодня", "завтра",
        "люблю", "объект", "больше", "быть", "жизнь", "человек", "компьютер",
        "как", "что", "это", "все", "всё", "ещё", "не", "да", "на", "по",
        "Привет", "Добрый", "Здравствуйте", "программа", "работает",
    ]
    print("=== Russian typed in EN layout (expect SWITCH) ===")
    for word in ru_in_en:
        switched, trig, idx, conv = simulate_typing(det, word, "en")
        wrong = keystrokes_to_text(text_to_keystrokes(word), "en")
        status = f"OK ({trig} @{idx}: '{wrong[:idx]}' -> '{conv}')" if switched else f"MISS ('{wrong}')"
        print(f"  {word:16s} | {status}")
        if not switched:
            failures.append(f"Missed EN->RU for '{word}' ('{wrong}')")

    # 2. English words & CLI commands typed while RU layout is active -> MUST SWITCH
    en_in_ru = [
        "hello", "world", "python", "github", "linux", "hyprland", "config",
        "function", "return", "import", "keyboard", "switcher", "sudo", "git",
        "docker", "cargo", "pacman", "systemctl", "hyprctl", "localhost",
        "install", "update", "commit", "push", "pull", "status", "Hello",
        "ls", "cd", "rm", "npm", "main", "async", "await", "const",
    ]
    print("\n=== English typed in RU layout (expect SWITCH) ===")
    for word in en_in_ru:
        switched, trig, idx, conv = simulate_typing(det, word, "ru")
        wrong = keystrokes_to_text(text_to_keystrokes(word), "ru")
        status = f"OK ({trig} @{idx}: '{wrong[:idx]}' -> '{conv}')" if switched else f"MISS ('{wrong}')"
        print(f"  {word:16s} | {status}")
        if not switched:
            failures.append(f"Missed RU->EN for '{word}' ('{wrong}')")

    # 3. Valid Russian words typed in RU layout -> MUST NOT SWITCH
    ru_in_ru = [
        "привет", "короче", "сделай", "автоматизация", "раскладка", "клавиатура",
        "спасибо", "пожалуйста", "нормально", "хорошо", "сегодня", "завтра",
        "люблю", "объект", "больше", "быть", "жизнь", "человек", "компьютер",
        "пшеница", "руда", "рудник", "знать", "как", "что", "это", "не", "да",
        "ок", "тг", "вк", "хз", "лол", "норм", "типо", "щас",
    ]
    print("\n=== Valid Russian in RU layout (expect NO switch) ===")
    for word in ru_in_ru:
        switched, trig, idx, conv = simulate_typing(det, word, "ru")
        if switched:
            print(f"  FALSE POSITIVE: {word} ({trig} @{idx} -> '{conv}')")
            failures.append(f"False positive RU->EN on '{word}' ({trig} @{idx} -> '{conv}')")
    print(f"  Checked {len(ru_in_ru)} RU words.")

    # 4. Valid English words, contractions, domains, filenames, acronyms in EN -> MUST NOT SWITCH
    en_in_en = [
        "hello", "world", "python", "github", "linux", "hyprland", "config",
        "function", "return", "import", "keyboard", "switcher", "sudo", "git",
        "don't", "it's", "can't", "won't", "you're", "I'm", "let's", "that's",
        "main.py", "google.com", "config.json", "index.html", ".bashrc",
        "arr[i]", "API", "SSH", "URL", "CPU", "GPU", "VPN", "ok", "ls", "cd",
        "npm", "vim", "zsh", "lol", "btw", "idk", "tbh", "async", "await",
    ]
    print("\n=== Valid English in EN layout (expect NO switch) ===")
    for word in en_in_en:
        switched, trig, idx, conv = simulate_typing(det, word, "en")
        if switched:
            print(f"  FALSE POSITIVE: {word} ({trig} @{idx} -> '{conv}')")
            failures.append(f"False positive EN->RU on '{word}' ({trig} @{idx} -> '{conv}')")
    print(f"  Checked {len(en_in_en)} EN words.")

    print("\n=== SUMMARY ===")
    if failures:
        print(f"FAILED ({len(failures)} issues):")
        for f in failures:
            print("  -", f)
        raise SystemExit(1)
    else:
        print("ALL TESTS PASSED! 0 misses, 0 false positives.")


if __name__ == "__main__":
    main()
