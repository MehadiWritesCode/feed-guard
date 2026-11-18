/*
 * FeedGuard - An AI-powered Chrome extension that protects your mental health on Facebook.
 * Copyright (C) 2026 Md. Mehadi Hasan
 *
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * Licensed under the GNU AGPL-3.0-only, with additional terms under
 * Section 7 of the AGPL-3.0. See LICENSE and NOTICE for details.
 *
 * Original Author: Md. Mehadi Hasan
 */

# backend/models/toxicity.py
import re
import logging
import joblib
from scipy.sparse import hstack

# Shared with train_toxicity_bn.py so both use the exact same normalization
# — avoids train/serve skew. See bn_text_utils.py docstring for details.
from models.bn_text_utils import normalize_bn_text

logger = logging.getLogger(__name__)

# --- Bangla script detection ---------------------------------------------
# U+0980–U+09FF is the Unicode block for Bengali script.
_BANGLA_RE = re.compile(r"[\u0980-\u09FF]")


def _is_bangla(text: str) -> bool:
    return bool(_BANGLA_RE.search(text))


# --- English pipeline (unitary/toxic-bert, pretrained) ---------------------
_en_pipeline = None
_en_load_error = None


def _load_english_model():
    global _en_pipeline, _en_load_error
    if _en_pipeline is not None or _en_load_error is not None:
        return
    try:
        from transformers import pipeline

        logger.info("🔄 Loading unitary/toxic-bert (English, this can take ~10-30s the first time)...")
        _en_pipeline = pipeline(
            "text-classification",
            model="unitary/toxic-bert",
            top_k=None,
            device=-1,
        )
        logger.info("✅ toxic-bert loaded")
    except Exception as e:
        _en_load_error = e
        logger.error(f"❌ Failed to load toxic-bert: {e}")


# --- Bangla pipeline (self-trained TF-IDF word+char + classifier) ----------
_bn_model = None
_bn_word_vectorizer = None
_bn_char_vectorizer = None
_bn_load_error = None


def _load_bangla_model():
    global _bn_model, _bn_word_vectorizer, _bn_char_vectorizer, _bn_load_error
    if _bn_model is not None or _bn_load_error is not None:
        return
    try:
        logger.info("🔄 Loading self-trained Bangla toxicity model...")
        _bn_model = joblib.load("models/toxicity_model_bn.pkl")

        # train_toxicity_bn.py saves a (word_vectorizer, char_vectorizer)
        # tuple so the same word+char feature space can be rebuilt here.
        vectorizers = joblib.load("models/toxicity_vectorizer_bn.pkl")
        _bn_word_vectorizer, _bn_char_vectorizer = vectorizers

        logger.info("✅ Bangla toxicity model loaded")
    except Exception as e:
        _bn_load_error = e
        logger.error(f"❌ Failed to load Bangla toxicity model: {e}")


_load_english_model()
_load_bangla_model()


def predict(text: str) -> dict:

    if not text or not text.strip():
        return _empty_result()

    if _is_bangla(text):
        return _predict_bangla(text)
    return _predict_english(text)


def _predict_english(text: str) -> dict:
    if _en_pipeline is None:
        if _en_load_error:
            logger.warning("⚠️ toxic-bert unavailable, returning 0.0 fallback")
        return _empty_result()

    try:
        # toxic-bert has a 512 token limit; truncate defensively
        truncated = text[:2000]
        raw = _en_pipeline(truncated, truncation=True)[0]  # list of {label, score} dicts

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
        logger.error(f"❌ toxicity predict() (English) error: {e}")
        return _empty_result()


def _predict_bangla(text: str) -> dict:
    if _bn_model is None or _bn_word_vectorizer is None or _bn_char_vectorizer is None:
        if _bn_load_error:
            logger.warning("⚠️ Bangla toxicity model unavailable, returning 0.0 fallback")
        return _empty_result()

    try:
        truncated = text[:2000]

        # Apply the same normalization used at training time (imported from
        # bn_text_utils, shared with train_toxicity_bn.py) before vectorizing.
        normalized = normalize_bn_text(truncated)

        if not normalized:
            return _empty_result()

        # Rebuild the same word+char feature space used at training time,
        # then stack them the same way (hstack, word first then char).
        vec_word = _bn_word_vectorizer.transform([normalized])
        vec_char = _bn_char_vectorizer.transform([normalized])
        vec = hstack([vec_word, vec_char]).tocsr()

        # binary classifier: [P(not_hate), P(hate)]
        proba = _bn_model.predict_proba(vec)[0]
        hate_score = round(float(proba[1]), 4)

        # Our Bangla model is binary (hate vs not-hate), so it doesn't break
        # toxicity down into sub-categories the way toxic-bert does. We map
        # the single score onto "toxic" (and therefore toxicity_score), and
        # leave the English-only sub-categories at 0 rather than guessing.
        result = _empty_result()
        result["toxic"] = hate_score
        result["toxicity_score"] = hate_score
        return result
    except Exception as e:
        logger.error(f"❌ toxicity predict() (Bangla) error: {e}")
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
