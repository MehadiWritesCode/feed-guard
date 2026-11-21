import logging
logging.disable(logging.CRITICAL)
from models import emotion, sentiment

tests = [
    "সরকার জনগণের সাথে প্রতারণা করছে, এই দুর্নীতিবাজ নেতারা লজ্জিত হওয়া উচিত",
    "আজ সংসদে নতুন বাজেট পেশ করা হয়েছে",
    "আমি আজ খুব খুশি, পরীক্ষায় ভালো ফল করেছি",
    "বিক্ষোভকারীদের ওপর পুলিশ টিয়ার গ্যাস ছুড়েছে, অনেকে আহত",
    "ডলারের দাম বেড়ে যাওয়ায় সাধারণ মানুষ দিশেহারা",
    "Parliament passes controversial bill despite massive protests",
    "I am so happy to see my friends today",
    "ami aj khub khushi, porikkhay valo koreche",
    "sorkar desh ke dhongsho kore dilo, ei chor gulo ke bichar chai",
    "vai apnader video ta darun hoyeche",
        "vai ei video te dekha jay sorkar kemon chor, desh ta shesh kore dilo",
    "ei video ta dekhe amar khub rag hocche, shob chor",
    "ajke dollar er dam bere gelo, manush onek kosto korche",
]
for t in tests:
    e = emotion.predict(t)
    s = sentiment.predict(e)
    print(f"[{e['lang']:8s}] {e['raw_top_emotion']:9s} -> {e['dominant_emotion']:9s} "
          f"conf={e['emotion_confidence']:.2f} margin={e['emotion_margin']:.2f} "
          f"sent={s['sentiment_label']:8s} | {t[:45]}")
