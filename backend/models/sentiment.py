import logging

logger = logging.getLogger(__name__)

POSITIVE_EMOTIONS = ["joy", "love"]
NEGATIVE_EMOTIONS = ["sadness", "anger", "fear", "disgust"]

# Need a clear gap between positive and negative mass to call it non-neutral.
MIN_GAP = 0.15


def predict(emotion_scores: dict) -> dict:
    if not emotion_scores:
        return _empty_result()

    try:
        # If the emotion model was not confident (flat distribution, typical
        # for news/political text), do NOT invent a sentiment from it.
        if emotion_scores.get("emotion_reliable") is False:
            return {"sentiment_label": "neutral", "sentiment_score": 0.0, "sentiment_reliable": False}

        positive = sum(emotion_scores.get(e, 0) for e in POSITIVE_EMOTIONS)
        negative = sum(emotion_scores.get(e, 0) for e in NEGATIVE_EMOTIONS)
        score = round(positive - negative, 4)

        # The emotion gate already decided this label is trustworthy, so sentiment
        # must agree with it (before: dominant=joy but sentiment=neutral happened,
        # because the summed negatives could outweigh the single top class).
        dominant = emotion_scores.get("dominant_emotion")
        if dominant in POSITIVE_EMOTIONS:
            label = "positive"
        elif dominant in NEGATIVE_EMOTIONS:
            label = "negative"
        else:  # surprise / neutral
            label = "neutral"

        return {"sentiment_label": label, "sentiment_score": score, "sentiment_reliable": True}
    except Exception as e:
        logger.error(f"sentiment predict() error: {e}")
        return _empty_result()


def _empty_result() -> dict:
    return {"sentiment_label": "neutral", "sentiment_score": 0.0, "sentiment_reliable": False}
