def detect_clickbait(text: str) -> dict:
    """Placeholder clickbait detector"""
    if not text or len(text) < 10:
        return {"score": 0.0, "label": "not_clickbait", "confidence": 0.0}

    # Placeholder logic
    score = 0.5
    return {
        "score": score,
        "label": "clickbait" if score > 0.6 else "not_clickbait",
        "confidence": 0.0
    }
