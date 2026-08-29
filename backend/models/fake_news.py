import logging
import os
import joblib

logger = logging.getLogger(__name__)

_MODELS_DIR = os.path.dirname(__file__)

# One (model, vectorizer) pair per language. Both are trained with the same
# label convention: 0 = fake, 1 = real (see train_fake_news_bn.py / train_fake_news_en.py),
# so fake_news_score = P(real) either way -- wait, that's backwards for the
# public-facing name. We keep the *_score meaning "probability the content is
# fake", so we take P(label=0) below, regardless of which model answered.

_bn_model = None
_bn_vectorizer = None
_bn_threshold = 0.5  # overwritten by fake_news_threshold_bn.pkl if present
_bn_load_error = None

_en_model = None
_en_vectorizer = None
_en_threshold = 0.5  # no tuned threshold file for English yet -- default cutoff
_en_load_error = None

_BN_MODEL_PATH = os.path.join(_MODELS_DIR, "fake_news_model_bn.pkl")
_BN_VEC_PATH = os.path.join(_MODELS_DIR, "fake_news_vectorizer_bn.pkl")
_BN_THRESHOLD_PATH = os.path.join(_MODELS_DIR, "fake_news_threshold_bn.pkl")

_EN_MODEL_PATH = os.path.join(_MODELS_DIR, "fake_news_model_en.pkl")
_EN_VEC_PATH = os.path.join(_MODELS_DIR, "fake_news_vectorizer_en.pkl")

# Below this many words, TF-IDF has too little signal to trust (short captions,
# one-line statuses, memes) -- these aren't news articles in the first place.
_MIN_WORDS_FOR_ANALYSIS = 15

# Bengali Unicode block: U+0980 - U+09FF
_BENGALI_RANGE = ("\u0980", "\u09FF")


def _load_models():
    global _bn_model, _bn_vectorizer, _bn_threshold, _bn_load_error
    global _en_model, _en_vectorizer, _en_load_error

    if _bn_model is None and _bn_load_error is None:
        try:
            logger.info("🔄 Loading Bangla fake news model...")
            _bn_model = joblib.load(_BN_MODEL_PATH)
            _bn_vectorizer = joblib.load(_BN_VEC_PATH)
            try:
                _bn_threshold = float(joblib.load(_BN_THRESHOLD_PATH))
                logger.info(f"✅ Bangla fake news model loaded (threshold={_bn_threshold:.3f})")
            except Exception:
                # Threshold file missing/older model dump -- fall back to 0.5,
                # don't fail the whole model load over it.
                logger.warning("⚠️ No tuned threshold found for Bangla model, using default 0.5")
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
    """Returns fake_news_score: probability the post/article is fake (0-1),
    plus is_fake: whether that score crosses this language's tuned threshold."""
    if not text or not text.strip():
        return {"fake_news_score": 0.0, "is_fake": False}

    text = text.strip()

    # Very short text (captions, one-liners, memes) isn't a news article --
    # TF-IDF has nothing to work with, so don't force a score on it.
    if len(text.split()) < _MIN_WORDS_FOR_ANALYSIS:
        return {"fake_news_score": 0.0, "is_fake": False, "note": "too_short_for_analysis"}

    use_bengali = _is_bengali(text)

    if use_bengali:
        model, vectorizer, threshold = _bn_model, _bn_vectorizer, _bn_threshold
        lang = "bn"
    else:
        model, vectorizer, threshold = _en_model, _en_vectorizer, _en_threshold
        lang = "en"

    if model is None or vectorizer is None:
        logger.error(f"❌ No {lang} model available for fake_news prediction")
        return {"fake_news_score": 0.0, "is_fake": False, "note": f"{lang}_model_unavailable"}

    try:
        vec = vectorizer.transform([text[:2000]])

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

        return {
            "fake_news_score": round(score, 4),
            "is_fake": score >= threshold,
            "lang": lang,
        }
    except Exception as e:
        logger.error(f"❌ fake_news predict() error ({lang}): {e}")
        return {"fake_news_score": 0.0, "is_fake": False}
