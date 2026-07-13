def detect_emotion(text: str) -> dict:
    """Placeholder emotion detector"""
    if not text or len(text) < 10:
        return {"emotion": "neutral", "score": 0.0}

    return {
        "emotion": "neutral",
        "score": 0.5,
        "label": "NEUTRAL"
    }
