import logging
import os
import re
import joblib

from models.bn_text_utils import normalize_bn_text

logger = logging.getLogger(__name__)

_MODELS_DIR = os.path.dirname(__file__)

_bn_model = None
_bn_vectorizer = None
_bn_load_error = None

_en_model = None
_en_vectorizer = None
_en_load_error = None

_BN_MODEL_PATH = os.path.join(_MODELS_DIR, "fake_news_model_bn.pkl")
_BN_VEC_PATH = os.path.join(_MODELS_DIR, "fake_news_vectorizer_bn.pkl")

_EN_MODEL_PATH = os.path.join(_MODELS_DIR, "fake_news_model_en.pkl")
_EN_VEC_PATH = os.path.join(_MODELS_DIR, "fake_news_vectorizer_en.pkl")

# Below this many words, TF-IDF has too little signal to trust (short captions,
# one-line statuses, memes) -- these aren't news articles in the first place.
_MIN_WORDS_FOR_ANALYSIS = 15

# ---- News-likeness gate ------------------------------------------------------------
# Both models were trained on NEWS ARTICLES (BanFakeNews / Reuters-style corpora): they learn
# "does this read like an authentic news report?", not "is this claim true". On anything else
# (a poem, a personal status, a prayer, a recipe) they are out of domain and answer with
# arbitrary, overconfident probabilities -- a Bangla reflection got P(fake)=0.95 and a
# "friends and tea" status got 0.99. So only score text that reads like a news REPORT:
# it must contain at least FAKE_NEWS_MIN_CUES reporting cues. Set FAKE_NEWS_MIN_CUES=0 to disable.
_MIN_CUES = int(os.getenv("FAKE_NEWS_MIN_CUES", "2"))

_BN_CUES = (
    "জানান", "জানিয়েছেন", "জানিয়েছে", "বলেন", "বলেছেন", "বলেছে", "জানা গেছে", "জানা যায়",
    "অনুযায়ী", "সূত্র", "প্রতিবেদন", "বিবৃতি", "ঘোষণা", "অভিযোগ", "গ্রেপ্তার", "গ্রেফতার",
    "নিহত", "আহত", "আদালত", "পুলিশ", "সরকার", "মন্ত্রণালয়", "উপদেষ্টা", "মন্ত্রী",
    "সংবাদ সম্মেলন", "সাংবাদিক", "বৈঠক",
)
_EN_CUES_RE = re.compile(
    r"\b(said|says|told|according to|reported|reports|announced|officials?|government|police|"
    r"minister|president|court|spokesperson|statement|sources?)\b",
    re.IGNORECASE,
)


def _news_cue_count(text: str, bengali: bool) -> int:
    if bengali:
        return sum(1 for c in _BN_CUES if c in text)
    return len({m.group(0).lower() for m in _EN_CUES_RE.finditer(text)})


# Bengali Unicode block: U+0980 - U+09FF
_BENGALI_RANGE = ("\u0980", "\u09FF")


def _load_models():
    global _bn_model, _bn_vectorizer, _bn_load_error
    global _en_model, _en_vectorizer, _en_load_error

    if _bn_model is None and _bn_load_error is None:
        try:
            logger.info("🔄 Loading Bangla fake news model...")
            _bn_model = joblib.load(_BN_MODEL_PATH)
            _bn_vectorizer = joblib.load(_BN_VEC_PATH)
            logger.info("✅ Bangla fake news model loaded")
        except Exception as e:
            _bn_load_error = e
            logger.error(f"❌ Failed to load Bangla fake news model: {e}")

    if _en_model is None and _en_load_error is None:
        try:
            logger.info("🔄 Loading English fake news model...")
            _en_model = joblib.load(_EN_MODEL_PATH)
            _en_vectorizer = joblib.load(_EN_VEC_PATH)
            logger.info("✅ English fake news model loaded")
        except Exception as e:
            _en_load_error = e
            logger.error(f"❌ Failed to load English fake news model: {e}")


_load_models()


def _is_bengali(text: str) -> bool:
    """Route to the Bangla model if a meaningful share of characters are Bengali script."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    bengali_count = sum(1 for c in letters if _BENGALI_RANGE[0] <= c <= _BENGALI_RANGE[1])
    return (bengali_count / len(letters)) > 0.3


def predict(text: str) -> dict:
    """Returns fake_news_score: probability the post/article is fake (0-1)."""
    if not text or not text.strip():
        return {"fake_news_score": 0.0}

    text = text.strip()

    # Very short text (captions, one-liners, memes) isn't a news article --
    # TF-IDF has nothing to work with, so don't force a score on it.
    if len(text.split()) < _MIN_WORDS_FOR_ANALYSIS:
        return {"fake_news_score": 0.0, "note": "too_short_for_analysis"}

    use_bengali = _is_bengali(text)

    if _MIN_CUES > 0 and _news_cue_count(text, use_bengali) < _MIN_CUES:
        # Not written like a news report -> the model has nothing valid to say.
        return {"fake_news_score": 0.0, "note": "not_news_like"}

    if use_bengali:
        model, vectorizer = _bn_model, _bn_vectorizer
        lang = "bn"
    else:
        model, vectorizer = _en_model, _en_vectorizer
        lang = "en"

    if model is None or vectorizer is None:
        logger.error(f"❌ No {lang} model available for fake_news prediction")
        return {"fake_news_score": 0.0, "note": f"{lang}_model_unavailable"}

    try:
        model_text = text[:2000]
        if lang == "bn":
            # train_fake_news_bn.py trains on cleaned text + whitespace tokens -> same here
            model_text = normalize_bn_text(model_text)
        vec = vectorizer.transform([model_text])

        if hasattr(model, "predict_proba"):
            # label 1 = real, label 0 = fake -> P(fake) is the probability of class 0
            proba = model.predict_proba(vec)[0]
            classes = list(model.classes_)
            fake_index = classes.index(0)
            score = float(proba[fake_index])
        else:
            # Should not happen -- both saved models are calibrated/native
            # predict_proba, but keep a hard-decision fallback just in case.
            pred = model.predict(vec)[0]
            score = 0.0 if int(pred) == 1 else 1.0

        return {"fake_news_score": round(score, 4), "lang": lang}
    except Exception as e:
        logger.error(f"❌ fake_news predict() error ({lang}): {e}")
        return {"fake_news_score": 0.0}
