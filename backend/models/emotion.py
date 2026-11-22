import logging
import os
import joblib
from scipy.sparse import hstack

from models.bn_text_utils import normalize_bn_text, detect_lang

logger = logging.getLogger(__name__)
_DIR = os.path.dirname(__file__)

POSITIVE = ("joy", "love")
NEGATIVE = ("sadness", "anger", "fear", "disgust")
ALL_EMOTIONS = ("sadness", "joy", "love", "anger", "fear", "surprise", "disgust")


# --- Reliability gate, per language -------------------------------------------
# The models have no "neutral" class and are trained on comments/tweets, so on
# news/political text they return flat distributions. A label is trusted only if
# the top probability and its margin over #2 are high enough; otherwise "neutral".
# Starting values -- tune per language on a validation set of YOUR feed posts.
def _env(name, default):
    return float(os.getenv(name, default))


GATES = {
    "en": (_env("EMOTION_EN_MIN_TOP", "0.35"), _env("EMOTION_EN_MIN_MARGIN", "0.10")),
    "bn": (_env("EMOTION_BN_MIN_TOP", "0.35"), _env("EMOTION_BN_MIN_MARGIN", "0.10")),
    "banglish": (_env("EMOTION_BANGLISH_MIN_TOP", "0.40"), _env("EMOTION_BANGLISH_MIN_MARGIN", "0.10")),
}

# --- Pipelines ------------------------------------------------------------------
_pipes = {}


def _load(lang):
    if lang in _pipes:
        return _pipes[lang]
    pipe = None
    try:
        if lang == "en":
            pipe = {
                "model": joblib.load(os.path.join(_DIR, "emotion_model.pkl")),
                "vecs": (joblib.load(os.path.join(_DIR, "emotion_vectorizer.pkl")),),
                "labels": joblib.load(os.path.join(_DIR, "emotion_labels.pkl")),
            }
        else:
            sfx = "bn" if lang == "bn" else "banglish"
            pipe = {
                "model": joblib.load(os.path.join(_DIR, f"emotion_model_{sfx}.pkl")),
                # saved as (word_vectorizer, char_vectorizer)
                "vecs": tuple(joblib.load(os.path.join(_DIR, f"emotion_vectorizer_{sfx}.pkl"))),
                "labels": joblib.load(os.path.join(_DIR, f"emotion_labels_{sfx}.pkl")),
            }
        logger.info(f"emotion[{lang}] model loaded")
    except Exception as e:
        logger.error(f"emotion[{lang}] model failed to load: {e}")
    _pipes[lang] = pipe
    return pipe


for _lang in ("en", "bn", "banglish"):
    _load(_lang)


def _features(pipe, text, lang):
    text = text[:1000]
    if lang == "en":
        return pipe["vecs"][0].transform([text])
    if lang == "banglish":
        text = text.lower()
    norm = normalize_bn_text(text)
    if not norm:
        return None
    return hstack([v.transform([norm]) for v in pipe["vecs"]]).tocsr()


def predict(text: str) -> dict:
    if not text or not text.strip():
        return _empty_result("en")

    lang = detect_lang(text)
    pipe = _load(lang)
    if pipe is None:
        return _empty_result(lang)

    try:
        vec = _features(pipe, text, lang)
        if vec is None:
            return _empty_result(lang)
        probs = pipe["model"].predict_proba(vec)[0]
        scores = {label: round(float(p), 4) for label, p in zip(pipe["labels"], probs)}
        return _finalize(scores, lang)
    except Exception as e:
        logger.error(f"emotion predict() ({lang}) error: {e}")
        return _empty_result(lang)


def _finalize(scores: dict, lang: str) -> dict:
    min_top, min_margin = GATES[lang]
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (top_label, top_p), (_, second_p) = ranked[0], ranked[1]
    margin = top_p - second_p
    reliable = top_p >= min_top and margin >= min_margin

    # Negative-emotion harm signal: only when the TRUSTED dominant emotion is itself
    # negative. (Before: "Thank You" -> joy 0.40 but sadness+anger+fear summed to 0.45,
    # which showed up as a 40% "harm" score for a thank-you comment.)
    dominant = top_label if reliable else "neutral"
    negative = sum(scores.get(e, 0.0) for e in NEGATIVE)
    out = {e: 0.0 for e in ALL_EMOTIONS}
    out.update(scores)
    out.update({
        "dominant_emotion": dominant,
        "raw_top_emotion": top_label,
        "emotion_confidence": round(top_p, 4),
        "emotion_margin": round(margin, 4),
        "emotion_reliable": reliable,
        "negative_emotion_score": round(negative, 4) if (reliable and dominant in NEGATIVE) else 0.0,
        "lang": lang,
    })
    return out


def _empty_result(lang="en") -> dict:
    out = {e: 0.0 for e in ALL_EMOTIONS}
    out.update({
        "dominant_emotion": "neutral", "raw_top_emotion": "neutral",
        "emotion_confidence": 0.0, "emotion_margin": 0.0,
        "emotion_reliable": False, "negative_emotion_score": 0.0, "lang": lang,
    })
    return out
