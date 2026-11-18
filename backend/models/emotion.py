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

import re
import logging
import os
import joblib
from scipy.sparse import hstack

# Shared with train_emotion_bn.py so both use the exact same normalization
# — avoids train/serve skew. See bn_text_utils.py docstring for details.
from models.bn_text_utils import normalize_bn_text

logger = logging.getLogger(__name__)

# --- Bangla script detection ---------------------------------------------
# U+0980–U+09FF is the Unicode block for Bengali script. Same regex used in
# toxicity.py, kept consistent across the two.
_BANGLA_RE = re.compile(r"[\u0980-\u09FF]")


def _is_bangla(text: str) -> bool:
    return bool(_BANGLA_RE.search(text))


# --- English pipeline (self-trained TF-IDF, dair-ai/emotion) --------------
_en_model = None
_en_vectorizer = None
_en_labels = None
_en_load_error = None

_EN_MODEL_PATH = os.path.join(os.path.dirname(__file__), "emotion_model.pkl")
_EN_VEC_PATH = os.path.join(os.path.dirname(__file__), "emotion_vectorizer.pkl")
_EN_LABELS_PATH = os.path.join(os.path.dirname(__file__), "emotion_labels.pkl")


def _load_english_model():
    global _en_model, _en_vectorizer, _en_labels, _en_load_error
    if _en_model is not None or _en_load_error is not None:
        return
    try:
        logger.info("🔄 Loading English emotion model...")
        _en_model = joblib.load(_EN_MODEL_PATH)
        _en_vectorizer = joblib.load(_EN_VEC_PATH)
        _en_labels = joblib.load(_EN_LABELS_PATH)
        logger.info("✅ English emotion model loaded")
    except Exception as e:
        _en_load_error = e
        logger.error(f"❌ Failed to load English emotion model: {e}")


# --- Bangla pipeline (self-trained TF-IDF word+char, EmoNoBa) -------------
_bn_model = None
_bn_word_vectorizer = None
_bn_char_vectorizer = None
_bn_labels = None
_bn_load_error = None

_BN_MODEL_PATH = os.path.join(os.path.dirname(__file__), "emotion_model_bn.pkl")
_BN_VEC_PATH = os.path.join(os.path.dirname(__file__), "emotion_vectorizer_bn.pkl")
_BN_LABELS_PATH = os.path.join(os.path.dirname(__file__), "emotion_labels_bn.pkl")


def _load_bangla_model():
    global _bn_model, _bn_word_vectorizer, _bn_char_vectorizer, _bn_labels, _bn_load_error
    if _bn_model is not None or _bn_load_error is not None:
        return
    try:
        logger.info("🔄 Loading self-trained Bangla emotion model...")
        _bn_model = joblib.load(_BN_MODEL_PATH)

        # train_emotion_bn.py saves a (word_vectorizer, char_vectorizer)
        # tuple so the same word+char feature space can be rebuilt here.
        vectorizers = joblib.load(_BN_VEC_PATH)
        _bn_word_vectorizer, _bn_char_vectorizer = vectorizers

        _bn_labels = joblib.load(_BN_LABELS_PATH)
        logger.info("✅ Bangla emotion model loaded")
    except Exception as e:
        _bn_load_error = e
        logger.error(f"❌ Failed to load Bangla emotion model: {e}")


_load_english_model()
_load_bangla_model()


def predict(text: str) -> dict:
    if not text or not text.strip():
        return _empty_result()

    if _is_bangla(text):
        return _predict_bangla(text)
    return _predict_english(text)


def _predict_english(text: str) -> dict:
    if _en_model is None:
        if _en_load_error:
            logger.warning("⚠️ English emotion model unavailable, returning empty fallback")
        return _empty_result()

    try:
        vec = _en_vectorizer.transform([text[:1000]])
        probs = _en_model.predict_proba(vec)[0]

        scores = {label: round(float(p), 4) for label, p in zip(_en_labels, probs)}
        return _finalize(scores)
    except Exception as e:
        logger.error(f"❌ emotion predict() (English) error: {e}")
        return _empty_result()


def _predict_bangla(text: str) -> dict:
    if _bn_model is None or _bn_word_vectorizer is None or _bn_char_vectorizer is None:
        if _bn_load_error:
            logger.warning("⚠️ Bangla emotion model unavailable, returning empty fallback")
        return _empty_result()

    try:
        truncated = text[:1000]

        # Apply the same normalization used at training time (imported from
        # bn_text_utils, shared with train_emotion_bn.py) before vectorizing.
        normalized = normalize_bn_text(truncated)

        if not normalized:
            return _empty_result()

        # Rebuild the same word+char feature space used at training time,
        # then stack them the same way (hstack, word first then char).
        vec_word = _bn_word_vectorizer.transform([normalized])
        vec_char = _bn_char_vectorizer.transform([normalized])
        vec = hstack([vec_word, vec_char]).tocsr()

        probs = _bn_model.predict_proba(vec)[0]
        scores = {label: round(float(p), 4) for label, p in zip(_bn_labels, probs)}
        return _finalize(scores)
    except Exception as e:
        logger.error(f"❌ emotion predict() (Bangla) error: {e}")
        return _empty_result()


def _finalize(scores: dict) -> dict:
    dominant = max(scores, key=scores.get)
    negative_emotion = scores.get("anger", 0) + scores.get("fear", 0) + scores.get("sadness", 0)

    return {
        **scores,
        "dominant_emotion": dominant,
        "negative_emotion_score": round(negative_emotion, 4),
    }


def _empty_result() -> dict:
    return {
        "sadness": 0.0, "joy": 0.0, "love": 0.0, "anger": 0.0,
        "fear": 0.0, "surprise": 0.0,
        "dominant_emotion": "neutral", "negative_emotion_score": 0.0,
    }
