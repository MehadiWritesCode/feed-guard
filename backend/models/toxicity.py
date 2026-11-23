# backend/models/toxicity.py
import logging
import os

import joblib
from scipy.sparse import hstack

# Shared with the training scripts so train and serve use the exact same
# normalization (avoids train/serve skew). Also the single source of truth for
# language routing: "bn" (Bangla script) / "banglish" (romanized) / "en".
from models.bn_text_utils import normalize_bn_text, detect_lang

logger = logging.getLogger(__name__)
_DIR = os.path.dirname(__file__)  # absolute, so it works from any working directory

# Dataset labels that mean "trolling / political chaos" rather than abuse. A comment
# whose ONLY detected types are these is NOT flagged red by default (political
# criticism and jokes should not get a harmful-content badge). Set
# FLAG_SOFT_TOXIC_TYPES=1 to flag them too.
SOFT_TYPES = {"Troll-based", "Political-Chaos"}
# Abuse types the model predicts RELIABLY (F1 ~0.70-0.81 on the held-out set): never suppressed.
HARD_TYPES = {"Vulgar-based", "Religious-Hostility", "Threat-based", "Race-based", "Sexual-based"}
# Insult / Loathe are predicted poorly (F1 ~0.55 / ~0.49): they only count if they clearly
# outrank the soft types.
WEAK_TYPES = {"Insult-based", "Loathe-based"}
# The type predictions are noisy (Insult/Loathe/Troll have F1 of only ~0.4-0.55), so an abuse
# type must clear a HIGHER bar than a soft type before it counts as "serious".
TYPE_MIN_PROB = float(os.getenv("TOXICITY_TYPE_MIN_PROB", "0.40"))      # soft types
SERIOUS_MIN_PROB = float(os.getenv("TOXICITY_SERIOUS_MIN_PROB", "0.50"))  # abuse types


# --- English pipeline (unitary/toxic-bert, pretrained) ---------------------
_en_pipeline = None
_en_load_error = None


def _load_english_model():
    global _en_pipeline, _en_load_error
    if _en_pipeline is not None or _en_load_error is not None:
        return
    try:
        from transformers import pipeline

        logger.info("🔄 Loading unitary/toxic-bert (English, this can take ~10-30s the first time)...")
        _en_pipeline = pipeline("text-classification", model="unitary/toxic-bert", top_k=None, device=-1)
        logger.info("✅ toxic-bert loaded")
    except Exception as e:
        _en_load_error = e
        logger.error(f"❌ Failed to load toxic-bert: {e}")


# --- Bangla-script pipeline (self-trained TF-IDF word+char + classifier) ----
_bn_model = None
_bn_word_vectorizer = None
_bn_char_vectorizer = None
_bn_load_error = None


def _load_bangla_model():
    global _bn_model, _bn_word_vectorizer, _bn_char_vectorizer, _bn_load_error
    if _bn_model is not None or _bn_load_error is not None:
        return
    try:
        logger.info("🔄 Loading self-trained Bangla toxicity model...")
        _bn_model = joblib.load(os.path.join(_DIR, "toxicity_model_bn.pkl"))
        _bn_word_vectorizer, _bn_char_vectorizer = joblib.load(os.path.join(_DIR, "toxicity_vectorizer_bn.pkl"))
        logger.info("✅ Bangla toxicity model loaded")
    except Exception as e:
        _bn_load_error = e
        logger.error(f"❌ Failed to load Bangla toxicity model: {e}")


# --- Banglish pipeline (train_toxicity_banglish.py) ---------------------------
_bl = None  # dict with binary model, types model, vectorizers, type names
_bl_load_error = None


def _load_banglish_model():
    global _bl, _bl_load_error
    if _bl is not None or _bl_load_error is not None:
        return
    try:
        logger.info("🔄 Loading Banglish toxicity model...")
        meta = joblib.load(os.path.join(_DIR, "toxicity_labels_banglish.pkl"))
        _bl = {
            "bin": joblib.load(os.path.join(_DIR, "toxicity_model_banglish.pkl")),
            "types": joblib.load(os.path.join(_DIR, "toxicity_types_model_banglish.pkl")),
            "vecs": tuple(joblib.load(os.path.join(_DIR, "toxicity_vectorizer_banglish.pkl"))),
            "type_names": meta["types"],
        }
        logger.info("✅ Banglish toxicity model loaded")
    except Exception as e:
        _bl_load_error = e
        logger.error(f"❌ Failed to load Banglish toxicity model: {e}")


_load_english_model()
_load_bangla_model()
_load_banglish_model()


def decide_types(type_probs: dict, bl_score: float, en_score: float):
    """-> (top_type, soft_only).

    A Banglish toxic score is flagged unless it is "soft only": no hard abuse type, and the
    weak types (Insult/Loathe) do not outrank trolling / political-chaos. Example: harsh
    political criticism is labelled Political-Chaos 1.00 + Loathe 0.99 by the dataset --
    that must not get a red badge, whereas Threat/Vulgar/Race/Religious/Sexual always can.
    """
    def best(group):
        return max((p for t, p in type_probs.items() if t in group), default=0.0)

    hard, weak, soft = best(HARD_TYPES), best(WEAK_TYPES), best(SOFT_TYPES)
    flag_ok = hard >= SERIOUS_MIN_PROB or (weak >= SERIOUS_MIN_PROB and weak > soft)

    passing = {
        t: p for t, p in type_probs.items()
        if p >= (TYPE_MIN_PROB if t in SOFT_TYPES else SERIOUS_MIN_PROB)
    }
    top_type = max(passing, key=passing.get) if passing else None
    soft_only = (not flag_ok) and bool(passing) and bl_score >= en_score
    return top_type, soft_only


def predict(text: str) -> dict:
    if not text or not text.strip():
        return _empty_result()

    lang = detect_lang(text)
    if lang == "bn":
        return _predict_bangla(text)
    if lang == "banglish":
        return _predict_banglish(text)
    return _predict_english(text)


def _predict_english(text: str) -> dict:
    if _en_pipeline is None:
        if _en_load_error:
            logger.warning("⚠️ toxic-bert unavailable, returning 0.0 fallback")
        return _empty_result()

    try:
        # toxic-bert has a 512 token limit; truncate defensively
        raw = _en_pipeline(text[:2000], truncation=True)[0]  # list of {label, score}
        scores = {item["label"].lower(): round(float(item["score"]), 4) for item in raw}
        result = {
            "toxic": scores.get("toxic", 0.0),
            "severe_toxic": scores.get("severe_toxic", 0.0),
            "obscene": scores.get("obscene", 0.0),
            "threat": scores.get("threat", 0.0),
            "insult": scores.get("insult", 0.0),
            "identity_hate": scores.get("identity_hate", 0.0),
        }
        result["toxicity_score"] = result["toxic"]
        return result
    except Exception as e:
        logger.error(f"❌ toxicity predict() (English) error: {e}")
        return _empty_result()


def _predict_bangla(text: str) -> dict:
    if _bn_model is None or _bn_word_vectorizer is None or _bn_char_vectorizer is None:
        if _bn_load_error:
            logger.warning("⚠️ Bangla toxicity model unavailable, returning 0.0 fallback")
        return _empty_result()

    try:
        normalized = normalize_bn_text(text[:2000])
        if not normalized:
            return _empty_result()
        vec = hstack([_bn_word_vectorizer.transform([normalized]),
                      _bn_char_vectorizer.transform([normalized])]).tocsr()
        hate_score = round(float(_bn_model.predict_proba(vec)[0][1]), 4)  # binary: [P(not), P(hate)]
        result = _empty_result()
        result["toxic"] = hate_score
        result["toxicity_score"] = hate_score
        return result
    except Exception as e:
        logger.error(f"❌ toxicity predict() (Bangla) error: {e}")
        return _empty_result()


def _predict_banglish(text: str) -> dict:
    """Banglish model (trained on Code-mixed Chaos) + toxic-bert for English words.

    Banglish comments are often code-mixed ("tui fucking boka"), so we take the MAX of
    the two. The type breakdown only comes from the Banglish model.
    """
    en_score = _predict_english(text)["toxicity_score"]  # 0.0 if toxic-bert unavailable

    if _bl is None:
        if _bl_load_error:
            logger.warning("⚠️ Banglish toxicity model unavailable, using toxic-bert only")
        result = _empty_result()
        result["toxic"] = result["toxicity_score"] = en_score
        return result

    try:
        normalized = normalize_bn_text(text[:2000].lower())
        if not normalized:
            return _empty_result()
        vec = hstack([v.transform([normalized]) for v in _bl["vecs"]]).tocsr()

        bl_score = round(float(_bl["bin"].predict_proba(vec)[0][1]), 4)
        type_probs = dict(zip(_bl["type_names"], (round(float(p), 3) for p in _bl["types"].predict_proba(vec)[0])))

        top_type, soft_only = decide_types(type_probs, bl_score, en_score)

        result = _empty_result()
        score = max(bl_score, en_score)
        result["toxic"] = score
        result["toxicity_score"] = score
        result["toxicity_banglish_model"] = bl_score
        result["toxicity_english_model"] = en_score
        result["top_type"] = top_type
        result["type_scores"] = type_probs
        result["soft_only"] = soft_only
        return result
    except Exception as e:
        logger.error(f"❌ toxicity predict() (Banglish) error: {e}")
        return _empty_result()


def _empty_result() -> dict:
    return {
        "toxic": 0.0,
        "severe_toxic": 0.0,
        "obscene": 0.0,
        "threat": 0.0,
        "insult": 0.0,
        "identity_hate": 0.0,
        "toxicity_score": 0.0,
    }
