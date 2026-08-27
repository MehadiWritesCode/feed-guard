# backend/models/fake_news.py

import logging
import os
import joblib

logger = logging.getLogger(__name__)

_model = None
_vectorizer = None
_load_error = None

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "fake_news_model.pkl")
_VEC_PATH = os.path.join(os.path.dirname(__file__), "fake_news_vectorizer.pkl")


def _load_model():
    global _model, _vectorizer, _load_error
    if _model is not None or _load_error is not None:
        return
    try:
        logger.info("🔄 Loading fake news model...")
        _model = joblib.load(_MODEL_PATH)
        _vectorizer = joblib.load(_VEC_PATH)
        logger.info("✅ Fake news model loaded")
    except Exception as e:
        _load_error = e
        logger.error(f"❌ Failed to load fake news model: {e}")


_load_model()


def predict(text: str) -> dict:
    """Returns fake_news_score: probability the post/article is fake (0-1)."""
    if not text or not text.strip() or _model is None:
        return {"fake_news_score": 0.0}

    try:
        vec = _vectorizer.transform([text[:2000]])

        # VotingClassifier(voting="hard") has no predict_proba by default,
        # so fall back to a 0/1 decision if predict_proba isn't available.
        if hasattr(_model, "predict_proba"):
            score = float(_model.predict_proba(vec)[0][1])
        else:
            score = float(_model.predict(vec)[0])

        return {"fake_news_score": round(score, 4)}
    except Exception as e:
        logger.error(f"❌ fake_news predict() error: {e}")
        return {"fake_news_score": 0.0}
