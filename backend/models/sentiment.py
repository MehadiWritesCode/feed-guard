import logging

logger = logging.getLogger(__name__)

POSITIVE_EMOTIONS = ["joy", "love"]
NEGATIVE_EMOTIONS = ["sadness", "anger", "fear"]


def predict(emotion_scores: dict) -> dict:

    if not emotion_scores:
        return _empty_result()

    try:
        positive = sum(emotion_scores.get(e, 0) for e in POSITIVE_EMOTIONS)
        negative = sum(emotion_scores.get(e, 0) for e in NEGATIVE_EMOTIONS)
        neutral = emotion_scores.get("surprise", 0)

        if positive > negative and positive > neutral:
            label = "positive"
        elif negative > positive:
            label = "negative"
        else:
            label = "neutral"

        return {
            "sentiment_label": label,
            "sentiment_score": round(positive - negative, 4),
        }
    except Exception as e:
        logger.error(f"❌ sentiment predict() error: {e}")
        return _empty_result()


def _empty_result() -> dict:
    return {"sentiment_label": "neutral", "sentiment_score": 0.0}
