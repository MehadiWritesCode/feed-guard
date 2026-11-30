"""Harmful-content scoring with explainable reasons.

OLD BUG: harmful = 0.25*cb + 0.35*tox + 0.2*neg_emotion + 0.2*fake, flagged if > 0.6.
The max any single signal can add is 0.35, so even a 100% toxic post scored 0.35
and was NEVER flagged. Now: flag if ANY signal is individually strong, or if the
weighted blend is high. Every flag comes with human-readable reasons.
"""
import os

# Per-signal "this alone is enough" thresholds. Tune on real data.
SIGNAL_THRESHOLDS = {
    "toxicity": 0.70,
    "fake_news": 0.80,
    "clickbait": 0.80,
    "negative_emotion": 0.75,
}
# Banglish toxicity model: 0.8 gives ~0.77 recall / ~0.89 precision at an ASSUMED 5% toxic
# share (see train_toxicity_banglish.py output). The dataset is 50% toxic by construction,
# so keep this conservative until you test on your own feed.
BANGLISH_TOXICITY_THRESHOLD = float(os.getenv("TOXICITY_BANGLISH_THRESHOLD", "0.80"))
# Banglish comments that are only "trolling / political chaos" are NOT flagged by default.
FLAG_SOFT_TOXIC_TYPES = os.getenv("FLAG_SOFT_TOXIC_TYPES", "0") == "1"
BLEND_WEIGHTS = {"toxicity": 0.35, "clickbait": 0.25, "negative_emotion": 0.20, "fake_news": 0.20}
BLEND_THRESHOLD = 0.65
# Signals that may raise a red warning. Negative emotion may NOT flag on its own: a sad,
# scared or angry comment ("dollar er dam bere gelo, manush kosto korche") is not harmful
# content. It is returned as `heavy_emotion` for mood tracking / a soft note instead.
FLAGGABLE = ("toxicity", "clickbait", "fake_news")


def score_post(tox: dict, cb: dict, emo: dict, fn: dict, lang: str = "en", content_type: str = "post") -> dict:
    signals = {
        "toxicity": float(tox.get("toxicity_score", 0.0)),
        "clickbait": float(cb.get("clickbait_score", 0.0)),
        "negative_emotion": float(emo.get("negative_emotion_score", 0.0)),
        "fake_news": float(fn.get("fake_news_score", 0.0)),
    }

    thresholds = dict(SIGNAL_THRESHOLDS)
    if lang == "banglish":
        thresholds["toxicity"] = BANGLISH_TOXICITY_THRESHOLD
    # Banglish "soft only" toxicity (trolling / political criticism, no hard abuse type):
    # keep the raw score visible in `signals`, but it may not flag, drive the harm score
    # or enter the blend. Reported separately as `suppressed_toxicity`.
    suppress_tox = lang == "banglish" and bool(tox.get("soft_only")) and not FLAG_SOFT_TOXIC_TYPES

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
    if suppress_tox:
        available.pop("toxicity", None)
    # Comments: clickbait / fake-news are meaningless on a one-line reply
    # ("Thank You" scored 0.68 clickbait). Only toxicity + emotion count.
    if content_type == "comment":
        for k in ("clickbait", "fake_news"):
            available.pop(k, None)
    total_w = sum(available.values())
    blend = sum(signals[k] * w for k, w in available.items()) / total_w if total_w else 0.0

    # Only signals that are actually eligible may drive the score / reasons.
    strongest = max((signals[k] for k in available if k in FLAGGABLE), default=0.0)
    # Final score: whichever is higher, blend or the strongest single signal
    # (slightly discounted so a single signal rarely hits 100%).
    if limited or content_type == "comment":
        harmful_score = round(0.9 * strongest, 4)  # no blend for these: only a clear signal counts
    else:
        harmful_score = round(max(blend, 0.9 * strongest), 4)

    reasons = []
    labels = {
        "toxicity": "Toxic / hateful language",
        "clickbait": "Sensational headline style",
        "negative_emotion": "Strong negative emotion ({})".format(emo.get("dominant_emotion")),
        "fake_news": "Writing style resembles misleading news (model estimate, not a fact-check)",
    }
    for k, v in sorted(signals.items(), key=lambda kv: -kv[1]):
        if k in FLAGGABLE and k in available and v >= thresholds[k]:
            label = labels[k]
            if k == "toxicity" and tox.get("top_type"):
                label += f" ({tox['top_type']})"
            reasons.append({"type": k, "score": round(v, 3), "label": label})

    heavy = None
    if emo.get("emotion_reliable", True) and signals["negative_emotion"] >= thresholds["negative_emotion"]:
        heavy = {"emotion": emo.get("dominant_emotion"), "score": round(signals["negative_emotion"], 3)}

    is_harmful = bool(reasons) if (limited or content_type == "comment") else (bool(reasons) or blend >= BLEND_THRESHOLD)
    return {"score": harmful_score, "is_harmful": is_harmful, "reasons": reasons,
            "signals": signals, "limited": limited, "content_type": content_type, "heavy_emotion": heavy,
            "suppressed_toxicity": ({"type": tox.get("top_type"), "score": round(signals["toxicity"], 3)} if suppress_tox else None)}
