#!/usr/bin/env python3
"""Build a compact EN/RU n-gram + dictionary language model from local system corpora."""

from collections import Counter
import gettext
import glob
import json
import math
import os
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "lang_model.json"

RU_WORD_RE = re.compile(r"[а-яё]{2,}", re.IGNORECASE)
EN_WORD_RE = re.compile(r"[a-z]{2,}", re.IGNORECASE)

# High-frequency conversational Russian words & slang (boosts everyday chat accuracy)
EXTRA_RU_WORDS = [
    "привет", "приветик", "пока", "короче", "типо", "типа", "вообще", "вобще",
    "кстати", "ладно", "нормально", "норм", "спасибо", "пожалуйста", "хорошо",
    "отлично", "конечно", "сейчас", "щас", "сегодня", "завтра", "вчера",
    "давай", "давайте", "понял", "поняла", "понятно", "ясно", "точно", "правда",
    "реально", "серьезно", "серьёзно", "просто", "может", "можно", "нужно",
    "надо", "хочу", "хочешь", "хочет", "хотим", "хотят", "могу", "можешь",
    "знаю", "знаешь", "думаю", "думаешь", "скажи", "сказать", "пишу", "писать",
    "написать", "делаю", "делаешь", "сделай", "сделать", "буду", "будет",
    "будем", "было", "была", "были", "быть", "есть", "нету", "нет", "да", "не",
    "но", "на", "по", "за", "из", "от", "до", "под", "над", "при", "про", "без",
    "для", "или", "если", "чтобы", "чтоб", "потому", "поэтому", "когда", "тогда",
    "куда", "откуда", "где", "тут", "здесь", "там", "сюда", "туда", "очень",
    "тоже", "также", "еще", "ещё", "уже", "все", "всё", "всех", "всем", "всегда",
    "никогда", "ничего", "никто", "нигде", "кто", "что", "чего", "чему", "чем",
    "как", "какой", "какая", "какое", "какие", "этот", "эта", "это", "эти",
    "тот", "та", "то", "те", "мой", "моя", "мое", "моё", "мои", "твой", "твоя",
    "наш", "наша", "ваш", "ваша", "его", "ее", "её", "их", "сам", "сама", "сами",
    "человек", "люди", "время", "день", "ночь", "утро", "вечер", "год", "месяц",
    "неделя", "работа", "работать", "дом", "дома", "друг", "друзья", "дело",
    "дела", "жизнь", "слово", "слова", "язык", "раскладка", "клавиатура",
    "компьютер", "телефон", "экран", "окно", "файл", "папка", "код", "программа",
    "скрипт", "сервер", "сайт", "интернет", "почта", "сообщение", "чат", "бот",
    "люблю", "нравится", "круто", "классно", "супер", "блин", "офигеть", "жесть",
    "прикол", "смешно", "ахах", "ахаха", "лол", "кек", "ок", "окей", "ага", "угу",
    "добрый", "доброе", "добрая", "здравствуйте", "здрасте", "извини", "извините",
    "прости", "простите", "подожди", "секунду", "минуту", "быстро", "медленно",
    "больше", "меньше", "лучше", "хуже", "дальше", "раньше", "позже", "сразу",
    "потом", "теперь", "снова", "опять", "вместе", "отдельно", "рядом", "около",
    "внутри", "снаружи", "сверху", "снизу", "слева", "справа", "вперед", "назад",
    "вверх", "вниз", "через", "между", "после", "перед", "вокруг", "против",
    "вместо", "кроме", "среди", "пока", "вроде", "будто", "словно", "хотя",
    "даже", "лишь", "только", "почти", "совсем", "совершенно", "абсолютно",
    "объект", "субъект", "объявление", "подъезд", "съезд", "объем", "объём",
    "нюанс", "бюджет", "компьютер", "интервью", "жюри", "парашют", "брошюра",
    "ёлка", "елка", "ёжик", "ежик", "мёд", "лёд", "счёт", "чёрный", "жёлтый",
    "зелёный", "тёплый", "лёгкий", "тяжёлый", "серьёзный", "надёжный",
    "пшеница", "пшено", "пчела", "руда", "рудник", "рудой",
    "ютуб", "яндекс", "гугл", "гитхаб", "телеграм", "ватсап", "дискорд",
    "спотифай", "нетфликс", "твич", "стим", "авито", "озон", "вайлдберриз",
    "википедия", "переводчик", "погода", "новости", "фильмы", "музыка",
    "кино", "сериалы", "аниме", "игры", "мемы", "карты", "такси", "сбер",
    "тинькофф", "госуслуги", "нейросеть", "нейросети", "нейронка", "нейронки",
    "чатгпт", "гпт", "клод", "джемини", "гемини", "дипсик", "грок", "мистраль",
    "квен", "перплексити", "миджорни", "копайлот", "курсор", "оллама",
    "промпт", "промпты", "токен", "токены", "гмайл", "браузер",
]

# Strict allowlists for 2-letter words so noisy .mo abbreviations (like 'gj', 'lf', 'yt', 'св')
# do not pollute the 2-letter word sets.
VALID_2_EN = {
    "am", "an", "as", "at", "be", "by", "do", "go", "he", "hi", "if", "in",
    "is", "it", "me", "my", "no", "of", "oh", "ok", "on", "or", "ox", "so",
    "to", "up", "us", "we", "ls", "cd", "rm", "cp", "mv", "ln", "du", "df",
    "ps", "ss", "su", "vi", "sh", "cc", "ld", "ar", "nm", "tr", "wc", "dd",
    "id", "io", "ui", "ux", "db", "os", "js", "ts", "py", "rs", "pr", "ci",
    "ip", "tv", "pc", "vk", "tg", "xd", "gg", "ez", "wp", "gl", "hf", "mb",
    "gb", "kb", "tb", "hz", "ms", "px", "em", "vw", "vh", "ru", "en", "eu",
    "uk", "de", "fr", "vs", "uv", "rg", "fd",
}
VALID_2_RU = {
    "не", "да", "на", "по", "но", "за", "из", "от", "до", "он", "ты", "мы",
    "вы", "то", "ну", "же", "ли", "бы", "во", "ко", "со", "ни", "об", "их",
    "ей", "им", "её", "ее", "уж", "аж", "ту", "те", "та", "ти", "ни", "ой",
    "ай", "ах", "ох", "эх", "ух", "фу", "ха", "хи", "ну", "на", "ок", "тг",
    "вк", "пк", "тв", "дз", "хз", "рф", "яд", "ад", "ум", "ус", "уж", "ёж",
    "еж", "ил", "ив", "як", "яр", "юг", "ас",
}
# Known noisy 3-letter abbreviations in system .mo/cracklib that collide with common RU words
NOISY_EN_3 = {"dct", "gjg", "ytd", "lfn", "xnj"}

# Common English + CLI/dev words that may be missing from cracklib-small
EXTRA_EN_WORDS = [
    "git", "sudo", "ls", "cd", "pwd", "cat", "rm", "cp", "mv", "mkdir", "rmdir",
    "touch", "chmod", "chown", "grep", "rg", "fd", "awk", "sed", "find", "xargs",
    "curl", "wget", "ssh", "scp", "rsync", "tar", "zip", "unzip", "gzip",
    "vim", "nvim", "nano", "tmux", "zsh", "bash", "fish", "sh",
    "python", "python3", "pip", "uv", "node", "npm", "npx", "pnpm", "yarn", "bun",
    "cargo", "rustc", "rustup", "gcc", "clang", "cmake", "make", "ninja", "go",
    "docker", "podman", "kubectl", "helm", "terraform", "ansible",
    "pacman", "yay", "paru", "systemctl", "journalctl", "hyprctl", "wayland",
    "hyprland", "linux", "arch", "cachyos", "ubuntu", "debian", "fedora",
    "localhost", "http", "https", "json", "yaml", "toml", "html", "css", "sql",
    "async", "await", "const", "let", "var", "def", "func", "fn", "pub", "mut",
    "impl", "struct", "enum", "trait", "class", "import", "from", "export",
    "return", "yield", "true", "false", "null", "none", "nil", "void", "self",
    "this", "super", "print", "println", "console", "log", "debug", "info",
    "warn", "error", "fatal", "todo", "fixme", "hack", "note",
    "hello", "hey", "hi", "bye", "thanks", "thank", "please", "sorry", "ok",
    "okay", "yes", "no", "yeah", "yep", "nope", "sure", "cool", "nice", "great",
    "awesome", "good", "bad", "well", "fine", "what", "when", "where", "why",
    "how", "who", "which", "that", "this", "these", "those", "there", "here",
    "with", "from", "into", "about", "after", "before", "between", "under",
    "over", "again", "still", "just", "only", "also", "very", "much", "more",
    "most", "some", "many", "such", "even", "back", "down", "away", "always",
    "never", "often", "sometimes", "maybe", "probably", "actually", "really",
    "literally", "basically", "already", "yet", "soon", "now", "then", "today",
    "tomorrow", "yesterday", "config", "setup", "install", "update", "upgrade",
    "remove", "delete", "create", "build", "test", "run", "start", "stop",
    "restart", "status", "check", "diff", "commit", "push", "pull", "merge",
    "rebase", "branch", "checkout", "switch", "stash", "clone", "fetch", "init",
    "add", "reset", "revert", "cherry", "tag", "show", "blame", "grep",
    "env", "path", "home", "user", "root", "admin", "auth", "token", "key",
    "api", "cli", "gui", "tui", "sdk", "ide", "llm", "mcp", "cpu", "gpu", "ram",
    "ssd", "usb", "vpn", "dns", "tcp", "udp", "tls", "ssl", "jwt", "oauth",
    "regex", "glob", "async", "sync", "mutex", "thread", "queue", "stack",
    "heap", "cache", "proxy", "socket", "port", "host", "domain", "server",
    "client", "backend", "frontend", "fullstack", "devops", "deploy", "prod",
    "staging", "dev", "local", "remote", "repo", "issue", "pr", "review",
    "gmail", "youtube", "google", "yandex", "reddit", "gpt", "chatgpt",
    "openai", "claude", "anthropic", "gemini", "deepseek", "grok", "mistral",
    "llama", "qwen", "perplexity", "midjourney", "copilot", "cursor",
    "windsurf", "antigravity", "ollama", "huggingface", "sora", "kling",
    "runway", "suno", "udio", "elevenlabs", "notebooklm", "openrouter",
    "vllm", "comfyui", "flux",
    "discord", "telegram", "spotify", "netflix", "twitch", "steam",
    "wikipedia", "stackoverflow", "whatsapp", "instagram", "tiktok", "twitter",
    "facebook", "linkedin", "notion", "figma", "slack", "zoom", "vercel",
    "cloudflare", "supabase", "firebase", "postgres", "redis", "nginx",
    "firefox", "chromium", "brave", "chrome", "browser",
]


def collect_russian_words() -> Counter[str]:
    counts: Counter[str] = Counter()
    mo_files = glob.glob("/usr/share/locale/ru/LC_MESSAGES/*.mo")
    for path in mo_files:
        try:
            with open(path, "rb") as f:
                trans = gettext.GNUTranslations(f)
            for val in trans._catalog.values():
                if not isinstance(val, str):
                    continue
                for w in RU_WORD_RE.findall(val.lower()):
                    if len(w) <= 24:
                        counts[w] += 1
        except Exception:
            continue

    # Boost conversational words so chat vocabulary has strong weights
    for w in EXTRA_RU_WORDS:
        counts[w.lower()] += 40

    return counts


def collect_english_words() -> Counter[str]:
    counts: Counter[str] = Counter()

    # 1. System dictionary
    dict_path = "/usr/share/dict/cracklib-small"
    if os.path.exists(dict_path):
        with open(dict_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                w = line.strip().lower()
                if EN_WORD_RE.fullmatch(w) and len(w) <= 24:
                    counts[w] += 2

    # 2. English source strings (msgids) from .mo files give real word frequency!
    mo_files = glob.glob("/usr/share/locale/ru/LC_MESSAGES/*.mo")
    for path in mo_files:
        try:
            with open(path, "rb") as f:
                trans = gettext.GNUTranslations(f)
            for key in trans._catalog.keys():
                if isinstance(key, tuple):
                    text = key[0]
                elif isinstance(key, str):
                    text = key
                else:
                    continue
                for w in EN_WORD_RE.findall(text.lower()):
                    if len(w) <= 24:
                        counts[w] += 1
        except Exception:
            continue

    # 3. Boost everyday + dev/CLI words
    for w in EXTRA_EN_WORDS:
        counts[w.lower()] += 50

    return counts


def build_ngrams(
    word_counts: Counter[str],
    lang: str,
    min_word_freq: int = 1,
):
    """Build bigram & trigram log-probabilities, plus valid word & prefix sets."""
    bi_counts: Counter[str] = Counter()
    tri_counts: Counter[str] = Counter()
    words: set[str] = set()
    prefixes: set[str] = set()
    valid_2 = VALID_2_EN if lang == "en" else VALID_2_RU

    for word, freq in word_counts.items():
        if freq < min_word_freq:
            continue
        if len(word) == 2 and word not in valid_2:
            continue
        if lang == "en" and word in NOISY_EN_3:
            continue
        # Compress extreme frequency skew with log-dampening
        weight = 1.0 + math.log1p(freq)
        words.add(word)
        for plen in (2, 3, 4):
            if len(word) >= plen:
                prefixes.add(word[:plen])

        padded = f"^{word}$"
        for i in range(len(padded) - 1):
            bi_counts[padded[i : i + 2]] += weight
        for i in range(len(padded) - 2):
            tri_counts[padded[i : i + 3]] += weight

    # Ensure all curated 2-letter words are included
    words.update(valid_2)

    total_bi = sum(bi_counts.values())
    total_tri = sum(tri_counts.values())

    # Convert to rounded log-probabilities
    bi_logp = {
        k: round(math.log(v / total_bi), 3)
        for k, v in bi_counts.items()
        if v >= 1.5
    }
    tri_logp = {
        k: round(math.log(v / total_tri), 3)
        for k, v in tri_counts.items()
        if v >= 1.5
    }

    default_bi = round(math.log(0.25 / total_bi), 3)
    default_tri = round(math.log(0.2 / total_tri), 3)

    return {
        "bi": bi_logp,
        "tri": tri_logp,
        "default_bi": default_bi,
        "default_tri": default_tri,
        "words": sorted(words),
        "prefixes": sorted(prefixes),
    }


def main() -> None:
    print("Collecting Russian corpus...")
    ru_counts = collect_russian_words()
    print(f"  Russian unique words: {len(ru_counts)}")

    print("Collecting English corpus...")
    en_counts = collect_english_words()
    print(f"  English unique words: {len(en_counts)}")

    # Keep words with freq >= 2 (plus all extra words which have +40/+50) to reduce typos/noise
    ru_model = build_ngrams(ru_counts, lang="ru", min_word_freq=2)
    en_model = build_ngrams(en_counts, lang="en", min_word_freq=2)

    model = {
        "version": 1,
        "ru": ru_model,
        "en": en_model,
    }

    with open(MODEL_PATH, "w", encoding="utf-8") as f:
        json.dump(model, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = MODEL_PATH.stat().st_size / 1024
    print(
        f"Saved {MODEL_PATH} ({size_kb:.1f} KB) | "
        f"RU: {len(ru_model['words'])} words, {len(ru_model['tri'])} trigrams | "
        f"EN: {len(en_model['words'])} words, {len(en_model['tri'])} trigrams"
    )


if __name__ == "__main__":
    main()
