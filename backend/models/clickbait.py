import logging
import os
import joblib

logger = logging.getLogger(__name__)

_model = None
_vectorizer = None
_load_error = None

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "clickbait_model.pkl")
_VEC_PATH = os.path.join(os.path.dirname(__file__), "clickbait_vectorizer.pkl")


def _load_model():
    global _model, _vectorizer, _load_error
    if _model is not None or _load_error is not None:
        return
    try:
        logger.info("🔄 Loading clickbait model...")
        _model = joblib.load(_MODEL_PATH)
        _vectorizer = joblib.load(_VEC_PATH)
        logger.info("✅ Clickbait model loaded")
    except Exception as e:
        _load_error = e
        logger.error(f"❌ Failed to load clickbait model: {e}")


_load_model()


def predict(text: str) -> dict:
    if not text or not text.strip() or _model is None:
        return {"clickbait_score": 0.0}

    try:
        vec = _vectorizer.transform([text[:1000]])
        score = float(_model.predict_proba(vec)[0][1])
        return {"clickbait_score": round(score, 4)}
    except Exception as e:
        logger.error(f"❌ clickbait predict() error: {e}")
        return {"clickbait_score": 0.0}
