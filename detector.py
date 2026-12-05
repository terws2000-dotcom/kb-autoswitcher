"""Fast EN <-> RU keyboard layout mismatch detector."""

import json
import re
from pathlib import Path

from keymap import Keystroke, keystrokes_to_text

MODEL_PATH = Path(__file__).resolve().parent / "lang_model.json"

EN_PURE_RE = re.compile(r"^[a-z]+$")
RU_PURE_RE = re.compile(r"^[а-яё]+$")

# Common English contractions that legitimately contain an apostrophe
EN_CONTRACTIONS = {
    "i'm", "i've", "i'll", "i'd",
    "you're", "you've", "you'll", "you'd",
    "he's", "he'll", "he'd",
    "she's", "she'll", "she'd",
    "it's", "it'll", "it'd",
    "we're", "we've", "we'll", "we'd",
    "they're", "they've", "they'll", "they'd",
    "that's", "what's", "who's", "where's", "when's", "why's", "how's",
    "there's", "here's", "let's",
    "don't", "doesn't", "didn't", "won't", "wouldn't", "can't", "couldn't",
    "shouldn't", "isn't", "aren't", "wasn't", "weren't", "hasn't", "haven't",
    "hadn't", "mustn't", "needn't", "ain't",
}

# Common file extensions & TLDs (avoid switching filenames / domains like main.py or site.ru)
DOT_EXTENSIONS = {
    "py", "js", "ts", "tsx", "jsx", "rs", "go", "c", "h", "cpp", "hpp", "cc",
    "java", "kt", "rb", "php", "lua", "sh", "zsh", "bash", "fish", "pl",
    "md", "txt", "json", "yaml", "yml", "toml", "ini", "cfg", "conf", "env",
    "html", "htm", "css", "scss", "xml", "svg", "sql", "csv", "log", "lock",
    "png", "jpg", "jpeg", "gif", "webp", "mp4", "mp3", "pdf", "zip", "tar",
    "gz", "xz", "deb", "rpm", "iso", "img", "bin", "exe", "so", "dll", "service",
    "com", "org", "net", "io", "dev", "app", "ru", "su", "me", "gg", "ai",
    "co", "uk", "de", "fr", "jp", "cn", "ua", "by", "kz", "edu", "gov", "info",
}

# Short tokens (2-3 chars) that should NEVER be auto-switched when typed as-is
SAFE_SHORT_TOKENS = {
    # EN tech / chat abbreviations
    "ok", "id", "io", "ui", "ux", "db", "os", "js", "ts", "py", "rs", "sh",
    "pr", "ci", "cd", "ls", "rm", "cp", "mv", "ip", "tv", "pc", "vk", "tg",
    "xd", "gg", "ez", "wp", "gl", "hf", "mb", "gb", "kb", "tb", "hz", "ms",
    "px", "em", "vw", "vh", "ru", "en", "us", "eu", "uk", "de", "fr", "vs",
    "uv", "rg", "fd", "ln", "du", "df", "ps", "ss", "su", "vi", "cc", "ld",
    "ar", "nm", "tr", "wc", "bc", "dc", "ed", "ex", "nl", "od", "pr", "dd",
    "api", "cli", "gui", "tui", "sdk", "ide", "llm", "mcp", "cpu", "gpu",
    "ram", "ssd", "usb", "vpn", "dns", "tcp", "udp", "tls", "ssl", "jwt",
    "ssh", "scp", "ftp", "sql", "css", "xml", "svg", "png", "jpg", "gif",
    "mp3", "mp4", "pdf", "zip", "tar", "npm", "npx", "pip", "vim", "zsh",
    "awk", "sed", "cat", "pwd", "env", "var", "let", "def", "pub", "mut",
    "nil", "nan", "inf", "eof", "err", "log", "tmp", "bin", "lib", "src",
    "pkg", "doc", "dev", "ops", "lol", "kek", "omg", "wtf", "btw", "idk",
    "imo", "tbh", "brb", "afk", "thx", "pls", "plz", "irl", "fyi", "asap",
    # RU chat abbreviations
    "ок", "тг", "вк", "пк", "тв", "дз", "хз", "рф", "снг", "спс", "пж",
    "пжл", "кст", "ща", "щас", "че", "чё", "лол", "кек", "норм", "имхо",
}

# High-frequency 2-letter words eligible for Space-triggered switching
FREQ_2_RU = {
    "не", "да", "на", "по", "но", "за", "из", "от", "до", "он", "ты", "мы",
    "вы", "то", "ну", "же", "ли", "бы", "во", "ко", "со", "ни", "об", "их",
    "ей", "им", "её", "ее", "уж", "аж", "ту", "те", "та", "ти", "ни",
}
FREQ_2_EN = {
    "ls", "cd", "rm", "cp", "mv", "go", "do", "to", "no", "so", "in", "on",
    "if", "or", "is", "it", "as", "at", "an", "be", "by", "my", "me", "he",
    "we", "up", "hi", "ok", "of", "us", "am",
}

# Russian impossible/forbidden letter combinations (strong negative signal for RU)
RU_IMPOSSIBLE_START = ("ь", "ъ", "ы")
RU_IMPOSSIBLE_BIGRAMS = {
    "жы", "шы", "чя", "щя", "чю", "щю", "жя", "шя", "ця", "цё",
    "ьь", "ъъ", "ыы", "йй", "ёё", "ьъ", "ъь", "кь", "гь", "хь",
    "ць", "ъа", "ъо", "ъу", "ъы", "ъи", "ъэ", "йь", "йъ", "йы",
}

# Characters that are punctuation in EN layout but letters in RU layout
EN_PUNCT_CHARS = set("[];',.`~{}:\"<>")


class LayoutDetector:
    def __init__(self, model_path: Path = MODEL_PATH) -> None:
        with open(model_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.bi = {lang: data[lang]["bi"] for lang in ("en", "ru")}
        self.tri = {lang: data[lang]["tri"] for lang in ("en", "ru")}
        self.default_bi = {lang: data[lang]["default_bi"] for lang in ("en", "ru")}
        self.default_tri = {lang: data[lang]["default_tri"] for lang in ("en", "ru")}
        self.words = {lang: set(data[lang]["words"]) for lang in ("en", "ru")}
        self.prefixes = {lang: set(data[lang]["prefixes"]) for lang in ("en", "ru")}

    def _ngram_score(self, text: str, lang: str, is_complete: bool = False) -> float:
        """Average blended bigram + trigram log-probability for a word or prefix."""
        if not text:
            return -20.0
        padded = f"^{text}$" if is_complete else f"^{text}"
        bi_map = self.bi[lang]
        tri_map = self.tri[lang]
        def_bi = self.default_bi[lang]
        def_tri = self.default_tri[lang]

        bi_sum = 0.0
        bi_n = max(1, len(padded) - 1)
        for i in range(len(padded) - 1):
            bi_sum += bi_map.get(padded[i : i + 2], def_bi)

        tri_sum = 0.0
        tri_n = max(1, len(padded) - 2)
        if len(padded) >= 3:
            for i in range(len(padded) - 2):
                tri_sum += tri_map.get(padded[i : i + 3], def_tri)
            return 0.35 * (bi_sum / bi_n) + 0.65 * (tri_sum / tri_n)
        return bi_sum / bi_n

    def _looks_like_en_code_or_domain(self, en_low: str) -> bool:
        """Return True if an EN string looks like a contraction, filename, domain, or code."""
        if en_low in EN_CONTRACTIONS:
            return True
        if "'" in en_low:
            # Allow partial contractions like "don'" or "it'"
            if any(c.startswith(en_low) for c in EN_CONTRACTIONS):
                return True
        if "." in en_low:
            parts = en_low.split(".")
            if len(parts) == 2 and parts[0] and parts[1]:
                if parts[1] in DOT_EXTENSIONS or parts[0] in self.words["en"]:
                    return True
            # Leading dot (hidden file like .config, .bashrc, .env, .git)
            if en_low.startswith(".") and len(en_low) >= 2 and en_low[1:].isalpha():
                rest = en_low[1:]
                if rest in self.words["en"] or rest[:3] in self.prefixes["en"] or rest in {"bashrc", "zshrc", "env", "git", "ssh", "config", "local", "cache"}:
                    return True
        # Code indexing like arr[i] or foo; where prefix before punctuation is a valid EN word (>=3 chars)
        for sep in ("[", "]", ";"):
            idx = en_low.find(sep)
            if idx >= 3 and en_low[:idx] in self.words["en"]:
                return True
        return False

    def _has_ru_impossible(self, ru_low: str) -> bool:
        if not ru_low:
            return False
        if ru_low[0] in RU_IMPOSSIBLE_START:
            return True
        for i in range(len(ru_low) - 1):
            if ru_low[i : i + 2] in RU_IMPOSSIBLE_BIGRAMS:
                return True
        return False

    def _is_all_caps_acronym(self, strokes: list[Keystroke]) -> bool:
        return len(strokes) <= 4 and all(s.shift for s in strokes)

    def should_switch_midword(
        self,
        strokes: list[Keystroke],
        current_lang: str,
        min_chars: int = 3,
    ) -> bool:
        """Decide whether to switch layout mid-word after the first few characters."""
        n = len(strokes)
        if n < min_chars:
            return False
        if self._is_all_caps_acronym(strokes):
            return False

        other_lang = "ru" if current_lang == "en" else "en"
        cur_low = keystrokes_to_text(strokes, current_lang).lower()
        alt_low = keystrokes_to_text(strokes, other_lang).lower()

        if len(cur_low) < min_chars or len(alt_low) < min_chars:
            return False

        # Never switch safe short tokens
        if cur_low in SAFE_SHORT_TOKENS:
            return False

        # Never switch if current text is already a valid word in current language
        if cur_low in self.words[current_lang]:
            return False

        # Never switch mid-word if current text is a valid prefix of a real word in current language
        if n <= 4 and cur_low in self.prefixes[current_lang]:
            return False

        if current_lang == "en":
            # Protect EN contractions, filenames, domains, code snippets
            if self._looks_like_en_code_or_domain(cur_low):
                return False
            # Target must be pure Russian letters (no stray Shift+punct like { } < >)
            if not RU_PURE_RE.fullmatch(alt_low):
                return False
            if self._has_ru_impossible(alt_low):
                return False

            # Check if target is a valid Russian prefix / word
            alt_valid = (
                (n <= 4 and alt_low in self.prefixes["ru"])
                or (n > 4 and alt_low[:4] in self.prefixes["ru"])
                or (alt_low in self.words["ru"])
            )

            # Strong signal: EN text contains punctuation keys that are RU letters ([, ], ;, ,, ., ', `)
            has_en_punct = any(ch in EN_PUNCT_CHARS for ch in cur_low)
            ru_score = self._ngram_score(alt_low, "ru", is_complete=False)
            if has_en_punct:
                if alt_valid:
                    return ru_score > -8.2
                # Even OOV Russian words with EN punctuation (like '.ne,' -> 'ютуб' or 'ubn[f,' -> 'гитхаб')
                return n >= 4 and ru_score > -7.8

            # Pure ASCII letters in EN -> compare n-gram scores
            en_score = self._ngram_score(cur_low, "en", is_complete=False)
            margin = ru_score - en_score
            if not alt_valid:
                # Allow OOV Russian words >= 4 chars when EN is clearly gibberish and RU n-grams are strong
                return n >= 4 and en_score < -9.0 and ru_score > -7.6 and margin > 2.2
            if n == 3:
                return en_score < -8.8 and ru_score > -7.8 and margin > 1.5
            return en_score < -8.0 and ru_score > -8.0 and margin > 1.2

        else:  # current_lang == "ru" -> check if user meant English
            # Target must be pure English letters (skip if alt has punctuation like [ ] ; , .)
            if not EN_PURE_RE.fullmatch(alt_low):
                return False

            alt_valid = (
                (n <= 4 and alt_low in self.prefixes["en"])
                or (n > 4 and alt_low[:4] in self.prefixes["en"])
                or (alt_low in self.words["en"])
            )

            en_score = self._ngram_score(alt_low, "en", is_complete=False)
            ru_score = self._ngram_score(cur_low, "ru", is_complete=False)

            # Instant signal: impossible Russian letter sequence + valid English prefix
            if self._has_ru_impossible(cur_low) and alt_valid and en_score > -8.2:
                return True

            margin = en_score - ru_score
            if not alt_valid:
                return n >= 4 and ru_score < -9.0 and en_score > -7.6 and margin > 2.2
            if n == 3:
                return ru_score < -8.8 and en_score > -7.8 and margin > 1.5
            return ru_score < -8.0 and en_score > -8.0 and margin > 1.2

    def should_switch_word_end(
        self,
        strokes: list[Keystroke],
        current_lang: str,
    ) -> bool:
        """Decide whether to switch layout when a word finishes (e.g. Space pressed)."""
        n = len(strokes)
        if n < 2:
            return False
        if self._is_all_caps_acronym(strokes):
            return False

        other_lang = "ru" if current_lang == "en" else "en"
        cur_low = keystrokes_to_text(strokes, current_lang).lower()
        alt_low = keystrokes_to_text(strokes, other_lang).lower()

        if len(cur_low) < 2 or len(alt_low) < 2:
            return False

        if cur_low in SAFE_SHORT_TOKENS:
            return False
        if cur_low in self.words[current_lang]:
            return False

        if current_lang == "en":
            if self._looks_like_en_code_or_domain(cur_low):
                return False
            if not RU_PURE_RE.fullmatch(alt_low):
                return False
            if self._has_ru_impossible(alt_low):
                return False

            if n == 2:
                return alt_low in FREQ_2_RU

            if alt_low in self.words["ru"]:
                return True

            # Longer inflected RU word not in dictionary
            if n >= 4:
                en_score = self._ngram_score(cur_low, "en", is_complete=True)
                ru_score = self._ngram_score(alt_low, "ru", is_complete=True)
                return en_score < -8.5 and ru_score > -7.8 and (ru_score - en_score) > 1.5
            return False

        else:  # current_lang == "ru"
            if not EN_PURE_RE.fullmatch(alt_low):
                return False

            if n == 2:
                return alt_low in FREQ_2_EN

            if alt_low in self.words["en"]:
                return True

            if n >= 4:
                ru_score = self._ngram_score(cur_low, "ru", is_complete=True)
                en_score = self._ngram_score(alt_low, "en", is_complete=True)
                return ru_score < -8.5 and en_score > -7.8 and (en_score - ru_score) > 1.5
            return False
