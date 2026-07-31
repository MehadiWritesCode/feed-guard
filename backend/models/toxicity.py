# backend/models/toxicity.py
import logging

logger = logging.getLogger(__name__)

_pipeline = None
_load_error = None


def _load_model():
    """Lazy-load the HF pipeline once. Called at module import time."""
    global _pipeline, _load_error
    if _pipeline is not None or _load_error is not None:
        return

    try:
        from transformers import pipeline

        logger.info("🔄 Loading unitary/toxic-bert (this can take ~10-30s the first time)...")
        _pipeline = pipeline(
            "text-classification",
            model="unitary/toxic-bert",
            top_k=None,   # return scores for all labels, not just the top one
            device=-1,     # -1 = CPU (no GPU assumed, per roadmap constraints)
        )
        logger.info("✅ toxic-bert loaded")
    except Exception as e:
        _load_error = e
        logger.error(f"❌ Failed to load toxic-bert: {e}")


_load_model()


def predict(text: str) -> dict:

    if not text or not text.strip():
        return _empty_result()

    if _pipeline is None:
        if _load_error:
            logger.warning("⚠️ toxic-bert unavailable, returning 0.0 fallback")
        return _empty_result()

    try:
        # toxic-bert has a 512 token limit; truncate defensively
        truncated = text[:2000]
        raw = _pipeline(truncated, truncation=True)[0]  # list of {label, score} dicts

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
        logger.error(f"❌ toxicity predict() error: {e}")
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
