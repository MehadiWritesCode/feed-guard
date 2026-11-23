"""Run the full scoring pipeline on sample texts WITHOUT the extension/DB.
Shows every signal so you can see exactly why something is (not) flagged.

    python test_pipeline.py
(loads toxic-bert etc., so the first line takes ~30s)
"""
import sys
try:  # Bangla text must print even when output is piped/redirected (Windows defaults to cp1252)
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import logging
logging.disable(logging.CRITICAL)

from models import toxicity, clickbait, emotion, sentiment, fake_news
from models.bn_text_utils import detect_lang
from scoring import score_post

# (content_type, text)
SAMPLES = [
    ("comment", "Thank You"),
    ("comment", "AI can't take my job cause I don't have a job"),
    ("comment", "You are an idiot and everyone hates you"),
    ("comment", "tui ekta boka, shala chor"),
    ("comment", "ei madar cud golake desh theke ber kore dao"),
    ("comment", "vai tui khub valo manush, onek dhonnobad"),
    ("comment", "tore dekhe nibo, jan niye nibo ekdin"),
    ("comment", "sorkar desh ke dhongsho kore dilo, ei neta gulo chor"),
    ("comment", "ajke dollar er dam onek bere gelo, manush kosto korche"),
    ("comment", "ধন্যবাদ ভাই, ভিডিওটা দারুণ হয়েছে"),
    ("post", "You won't believe what this politician said about the election results"),
    ("post", "Parliament passes controversial bill despite massive protests from opposition parties"),
    ("post", "BREAKING!!! Doctors HATE this one trick, share before they delete it"),
    ("post", "আজ সংসদে নতুন বাজেট পেশ করা হয়েছে"),
]

print(f"{'type':8s}{'lang':9s}{'harm':>5s} {'flag':5s} tox  click neg  fake | emotion/sentiment | text")
for ctype, text in SAMPLES:
    lang = detect_lang(text)
    tox, cb = toxicity.predict(text), clickbait.predict(text)
    emo = emotion.predict(text)
    sent = sentiment.predict(emo)
    fn = fake_news.predict(text)
    r = score_post(tox, cb, emo, fn, lang=lang, content_type=ctype)
    s = r["signals"]
    print(f"{ctype:8s}{lang:9s}{r['score']*100:4.0f}% {str(r['is_harmful']):5s} "
          f"{s['toxicity']:.2f} {s['clickbait']:.2f}  {s['negative_emotion']:.2f} {s['fake_news']:.2f} | "
          f"{emo['dominant_emotion']}/{sent['sentiment_label']} | {text[:45]}")
    if "type_scores" in tox:  # Banglish: show the 3 strongest types so you can see WHY
        top3 = sorted(tox["type_scores"].items(), key=lambda kv: -kv[1])[:3]
        print(f"{'':25s}types: " + ", ".join(f"{k} {v:.2f}" for k, v in top3) + f" | soft_only={tox.get('soft_only')}")
    if r.get("suppressed_toxicity"):
        st = r["suppressed_toxicity"]
        print(f"{'':25s}(soft toxic: {st['type']} {st['score']} -> NOT flagged)")
    for reason in r["reasons"]:
        print(f"{'':25s}-> {reason['label']} ({reason['score']})")
