import re
import unicodedata

_URL_RE = re.compile(r"(https?://\S+|www\.\S+)")
_HTML_RE = re.compile(r"<[^>]+>")
_PUNCT_RE = re.compile(r"[^\w\s\u0980-\u09FF]")  # keep Bangla block + word chars
_MULTISPACE_RE = re.compile(r"\s+")
_REPEAT_CHAR_RE = re.compile(r"(.)\1{2,}")  # 3+ same char in a row -> 2
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# Sites insert ’ or ; inside words to dodge filters (জে’লা, কাঁ;টা) -> JOIN, don't split
_INWORD_JUNK_RE = re.compile(r"(?<=[\u0980-\u09FF])[’'ʼ‘;`](?=[\u0980-\u09FF])")
_AGO_RE = re.compile(r"\b\d+\s*(?:seconds?|minutes?|hours?|days?)\s+ago\b", re.I)
_MONTHS = "জানুয়ারি|ফেব্রুয়ারি|মার্চ|এপ্রিল|মে|জুন|জুলাই|আগস্ট|সেপ্টেম্বর|অক্টোবর|নভেম্বর|ডিসেম্বর"
_DATE_RE = re.compile(rf"\d{{1,2}}\s+(?:{_MONTHS}),?\s+\d{{4}}(?:\s+\d{{1,2}}:\d{{2}})?")


def normalize_bn_text(text: str) -> str:
    """MUST stay identical to clean_text() in prepare_all.py (train/serve sync)."""
    text = unicodedata.normalize("NFC", str(text))
    # ZWNJ/ZWJ: REMOVE (not space) -- otherwise words split in half
    text = text.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "").replace("\ufffd", "")
    text = _HTML_RE.sub(" ", text)
    text = _URL_RE.sub(" ", text)
    text = text.translate(_BN_DIGITS)
    text = _INWORD_JUNK_RE.sub("", text)   # BEFORE punctuation strip
    text = _AGO_RE.sub(" ", text)
    text = _DATE_RE.sub(" ", text)
    text = _PUNCT_RE.sub(" ", text)
    text = _REPEAT_CHAR_RE.sub(r"\1\1", text)
    return _MULTISPACE_RE.sub(" ", text).strip()


# --- Language routing: bn / banglish / en ------------------------------------
_BANGLA_RE = re.compile(r"[\u0980-\u09FF]")
_LATIN_WORD_RE = re.compile(r"[a-zA-Z']+")

# Distinctive romanized-Bangla words (pronouns, particles, common verbs/nouns/insults).
# Words that are also ordinary English words (to, so, sob, ar, ba, ta, jay, jan...) are
# deliberately left out. Names that appear in English news (ami, nai) count only together
# with other evidence -- see detect_lang().
BANGLISH_MARKERS = set("""
ami amar amake amare amra amader tumi tomar tomake tomra apni apnar apnake apnader
tui tor tore toke tora tader oder ora oke eder eke tara shobai sobai sobar
ei eita eta ota oi ki keno kothay kobe kemon kokhon jokhon tokhon ekhon ekhane okhane
kore korbo korche koreche korse korsi korlam korte korecho korcho korchi kora
hoy hoye hoyeche hobe hocche hoise holo holo thake thakbe achi achen ache achhe chilo chilam
nai nei na noy nai gelo jabo jaben jabe asbo asbe ashbe aschi nibo nebo nite dibo dite
bolo bole bolen bolchi bolbo boltesi dekhe dekhi dekhbo dekhen shuno shunechi
niye niya diye theke sathe shathe moddhe upor niche bhitor bahire
bhai vai apu dada bhaiya bon bou chele meye manush lok
shob khub onek besi kom ekta ekti duita kichu kisu kono ekdom ekdin ekhono abar tobe jodi tahole kintu tai
shudhu shurdhu jonno moto mone mon kotha katha kaj ghor bari desh sorkar neta
bhalo valo bhalobasha valobasha kharap sundor shundor darun mara jibon
dhonnobad dhonyobad dhonnobad kosto dukkho khushi khusi rag bhoy
shala shalar shalara boka chor gadha pagol chagol khankir madarchod magi
lagche laglo lage pare parbe parena nao dao dilo felbo felte mere dhore
keu kew keo ekhane
""".split())

# Very common English function words. If the text has any of these it is far more
# likely English (e.g. "Rep. Ami Bera introduced a bill").
_EN_STOP = set("""
the is are was were be been am a an and or but of to in on at for with this that these
those it its they them he she we you your my our his her not no do does did have has had
will would can could should i me what who why how when where which about from by as
if so than then there their just very
""".split())


def detect_lang(text: str) -> str:
    """'bn' (Bangla script), 'banglish' (romanized Bangla) or 'en'."""
    if _BANGLA_RE.search(text):
        return "bn"
    words = [w.lower() for w in _LATIN_WORD_RE.findall(text)]
    if len(words) < 2:
        return "en"
    hits = sum(1 for w in words if w in BANGLISH_MARKERS)
    en_hits = sum(1 for w in words if w in _EN_STOP)
    ratio = hits / len(words)
    if hits >= 2 and ratio >= 0.2:
        return "banglish"
    # One marker is enough when nothing in the text looks like English function words.
    if hits >= 1 and en_hits == 0 and len(words) >= 3:
        return "banglish"
    return "en"
