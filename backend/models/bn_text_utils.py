import re
import unicodedata

_URL_RE = re.compile(r"(https?://\S+|www\.\S+)")
_PUNCT_RE = re.compile(r"[^\w\s\u0980-\u09FF]")  # keep Bangla block + word chars
_MULTISPACE_RE = re.compile(r"\s+")
_REPEAT_CHAR_RE = re.compile(r"(.)\1{2,}")  # 3+ same char in a row -> 2


def normalize_bn_text(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text))
    text = _URL_RE.sub(" ", text)
    text = _PUNCT_RE.sub(" ", text)
    text = _REPEAT_CHAR_RE.sub(r"\1\1", text)
    text = _MULTISPACE_RE.sub(" ", text).strip()
    return text


# --- Language routing: bn / banglish / en ------------------------------------
_BANGLA_RE = re.compile(r"[\u0980-\u09FF]")
_LATIN_WORD_RE = re.compile(r"[a-zA-Z']+")

# Distinctive romanized-Bangla words. Words that are also common English words
# (to, so, sob, ar, ba, ta, tar, jay...) are deliberately left out.
BANGLISH_MARKERS = {
    "ami", "amar", "amake", "amra", "amader", "tumi", "tomar", "tomake", "tomra",
    "apni", "apnar", "apnader", "tara", "tader", "ei", "eita", "eta", "ota", "oi",
    "ki", "keno", "kothay", "kobe", "kemon", "kore", "korbo", "korche", "koreche",
    "korse", "korsi", "korlam", "korte", "hoy", "hoye", "hoyeche", "hobe", "hocche",
    "holo", "nai", "nei", "ache", "achhe", "chilo", "thake", "gelo", "bhai", "vai",
    "apu", "bhalo", "valo", "bhalobasha", "bolo", "bole", "bolen", "bolchi", "bolbo",
    "dekhe", "dekhi", "shob", "khub", "onek", "ekta", "ekhon", "ekhane", "shudhu",
    "kintu", "jonno", "theke", "moto", "mone", "manush", "desh", "sorkar", "shala",
    "shalar", "boka", "chor", "dhonnobad", "dhonyobad", "kharap", "lagche", "laglo",
    "lage", "pare", "parbe", "parena", "noy", "nao", "dao", "dilo", "tobe", "jodi",
    "tahole", "ekdom", "darun", "shundor", "sundor", "jibon", "keu", "kichu", "kisu",
}


def detect_lang(text: str) -> str:
    """'bn' (Bangla script), 'banglish' (romanized Bangla) or 'en'."""
    if _BANGLA_RE.search(text):
        return "bn"
    words = [w.lower() for w in _LATIN_WORD_RE.findall(text)]
    if len(words) < 2:
        return "en"
    hits = sum(1 for w in words if w in BANGLISH_MARKERS)
    if hits >= 2 and hits / len(words) >= 0.2:
        return "banglish"
    return "en"
