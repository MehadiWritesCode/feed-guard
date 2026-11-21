"""Harmful-content scoring with explainable reasons.

OLD BUG: harmful = 0.25*cb + 0.35*tox + 0.2*neg_emotion + 0.2*fake, flagged if > 0.6.
The max any single signal can add is 0.35, so even a 100% toxic post scored 0.35
and was NEVER flagged. Now: flag if ANY signal is individually strong, or if the
weighted blend is high. Every flag comes with human-readable reasons.
"""

# Per-signal "this alone is enough" thresholds. Tune on real data.
SIGNAL_THRESHOLDS = {
    "toxicity": 0.70,
    "fake_news": 0.80,
    "clickbait": 0.80,
    "negative_emotion": 0.75,
}
BLEND_WEIGHTS = {"toxicity": 0.35, "clickbait": 0.25, "negative_emotion": 0.20, "fake_news": 0.20}
BLEND_THRESHOLD = 0.45


def score_post(tox: dict, cb: dict, emo: dict, fn: dict, lang: str = "en") -> dict:
    signals = {
        "toxicity": float(tox.get("toxicity_score", 0.0)),
        "clickbait": float(cb.get("clickbait_score", 0.0)),
        "negative_emotion": float(emo.get("negative_emotion_score", 0.0)),
        "fake_news": float(fn.get("fake_news_score", 0.0)),
    }

    # A signal that was skipped/unavailable must not drag the blend down.
    available = dict(BLEND_WEIGHTS)
    if fn.get("note"):  # too_short_for_analysis / model_unavailable
        available.pop("fake_news")
    if not emo.get("emotion_reliable", True):
        available.pop("negative_emotion")
    # Banglish: clickbait / fake-news models do not understand romanized Bangla, so a
    # LOW score there means "model does not understand", not "safe". Drop them, and
    # never flag from the blend -- only from a clearly strong single signal.
    limited = lang == "banglish"
    if limited:
        for k in ("clickbait", "fake_news"):
            available.pop(k, None)
    total_w = sum(available.values())
    blend = sum(signals[k] * w for k, w in available.items()) / total_w if total_w else 0.0

    strongest = max(signals.values())
    # Final score: whichever is higher, blend or the strongest single signal
    # (slightly discounted so a single signal rarely hits 100%).
    harmful_score = round(max(blend, 0.9 * strongest), 4)

    reasons = []
    labels = {
        "toxicity": "Toxic / hateful language",
        "clickbait": "Clickbait headline style",
        "negative_emotion": "Strong negative emotion ({})".format(emo.get("dominant_emotion")),
        "fake_news": "Likely misleading / fake news",
    }
    for k, v in sorted(signals.items(), key=lambda kv: -kv[1]):
        if k in available and v >= SIGNAL_THRESHOLDS[k]:
            reasons.append({"type": k, "score": round(v, 3), "label": labels[k]})

    is_harmful = bool(reasons) if limited else (bool(reasons) or blend >= BLEND_THRESHOLD)
    return {"score": harmful_score, "is_harmful": is_harmful, "reasons": reasons,
            "signals": signals, "limited": limited}
