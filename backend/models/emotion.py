import logging
import os
import joblib

logger = logging.getLogger(__name__)

_model = None
_vectorizer = None
_labels = None
_load_error = None

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "emotion_model.pkl")
_VEC_PATH = os.path.join(os.path.dirname(__file__), "emotion_vectorizer.pkl")
_LABELS_PATH = os.path.join(os.path.dirname(__file__), "emotion_labels.pkl")


def _load_model():
    global _model, _vectorizer, _labels, _load_error
    if _model is not None or _load_error is not None:
        return
    try:
        logger.info("🔄 Loading emotion model...")
        _model = joblib.load(_MODEL_PATH)
        _vectorizer = joblib.load(_VEC_PATH)
        _labels = joblib.load(_LABELS_PATH)
        logger.info("✅ Emotion model loaded")
    except Exception as e:
        _load_error = e
        logger.error(f"❌ Failed to load emotion model: {e}")


_load_model()


def predict(text: str) -> dict:
    if not text or not text.strip() or _model is None:
        return _empty_result()

    try:
        vec = _vectorizer.transform([text[:1000]])
        probs = _model.predict_proba(vec)[0]

        scores = {label: round(float(p), 4) for label, p in zip(_labels, probs)}
        dominant = max(scores, key=scores.get)
        negative_emotion = scores.get("anger", 0) + scores.get("fear", 0) + scores.get("sadness", 0)

        return {
            **scores,
            "dominant_emotion": dominant,
            "negative_emotion_score": round(negative_emotion, 4),
        }
    except Exception as e:
        logger.error(f"❌ emotion predict() error: {e}")
        return _empty_result()


def _empty_result() -> dict:
    return {
        "sadness": 0.0, "joy": 0.0, "love": 0.0, "anger": 0.0,
        "fear": 0.0, "surprise": 0.0,
        "dominant_emotion": "neutral", "negative_emotion_score": 0.0,
    }
