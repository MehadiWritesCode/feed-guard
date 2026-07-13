def analyze_sentiment(text: str) -> dict:
    """Placeholder sentiment analyzer"""
    if not text or len(text) < 5:
        return {"polarity": 0.0, "subjectivity": 0.0, "sentiment": "neutral"}

    return {
        "polarity": 0.0,
        "subjectivity": 0.5,
        "sentiment": "neutral"
    }
