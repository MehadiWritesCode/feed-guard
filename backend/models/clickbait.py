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

# Shared with train_clickbait_bn.py so both use the exact same normalization
# — avoids train/serve skew. See bn_text_utils.py docstring for details.
from models.bn_text_utils import normalize_bn_text

logger = logging.getLogger(__name__)

# --- Bangla script detection ---------------------------------------------
# U+0980–U+09FF is the Unicode block for Bengali script. Same regex used in
# toxicity.py / emotion.py, kept consistent across all three.
_BANGLA_RE = re.compile(r"[\u0980-\u09FF]")


def _is_bangla(text: str) -> bool:
    return bool(_BANGLA_RE.search(text))


# --- English pipeline (self-trained TF-IDF, clickbait_data.csv) -----------
_en_model = None
_en_vectorizer = None
_en_load_error = None

_EN_MODEL_PATH = os.path.join(os.path.dirname(__file__), "clickbait_model.pkl")
_EN_VEC_PATH = os.path.join(os.path.dirname(__file__), "clickbait_vectorizer.pkl")


def _load_english_model():
    global _en_model, _en_vectorizer, _en_load_error
    if _en_model is not None or _en_load_error is not None:
        return
    try:
        logger.info("🔄 Loading English clickbait model...")
        _en_model = joblib.load(_EN_MODEL_PATH)
        _en_vectorizer = joblib.load(_EN_VEC_PATH)
        logger.info("✅ English clickbait model loaded")
    except Exception as e:
        _en_load_error = e
        logger.error(f"❌ Failed to load English clickbait model: {e}")


# --- Bangla pipeline (self-trained TF-IDF word+char, BanglaBait) ----------
_bn_model = None
_bn_word_vectorizer = None
_bn_char_vectorizer = None
_bn_load_error = None

_BN_MODEL_PATH = os.path.join(os.path.dirname(__file__), "clickbait_model_bn.pkl")
_BN_VEC_PATH = os.path.join(os.path.dirname(__file__), "clickbait_vectorizer_bn.pkl")


def _load_bangla_model():
    global _bn_model, _bn_word_vectorizer, _bn_char_vectorizer, _bn_load_error
    if _bn_model is not None or _bn_load_error is not None:
        return
    try:
        logger.info("🔄 Loading self-trained Bangla clickbait model...")
        _bn_model = joblib.load(_BN_MODEL_PATH)

        # train_clickbait_bn.py saves a (word_vectorizer, char_vectorizer)
        # tuple so the same word+char feature space can be rebuilt here.
        vectorizers = joblib.load(_BN_VEC_PATH)
        _bn_word_vectorizer, _bn_char_vectorizer = vectorizers

        logger.info("✅ Bangla clickbait model loaded")
    except Exception as e:
        _bn_load_error = e
        logger.error(f"❌ Failed to load Bangla clickbait model: {e}")


_load_english_model()
_load_bangla_model()


def predict(text: str) -> dict:
    if not text or not text.strip():
        return {"clickbait_score": 0.0}

    if _is_bangla(text):
        return _predict_bangla(text)
    return _predict_english(text)


def _predict_english(text: str) -> dict:
    if _en_model is None:
        if _en_load_error:
            logger.warning("⚠️ English clickbait model unavailable, returning 0.0 fallback")
        return {"clickbait_score": 0.0}

    try:
        vec = _en_vectorizer.transform([text[:1000]])
        score = float(_en_model.predict_proba(vec)[0][1])
        return {"clickbait_score": round(score, 4)}
    except Exception as e:
        logger.error(f"❌ clickbait predict() (English) error: {e}")
        return {"clickbait_score": 0.0}


def _predict_bangla(text: str) -> dict:
    if _bn_model is None or _bn_word_vectorizer is None or _bn_char_vectorizer is None:
        if _bn_load_error:
            logger.warning("⚠️ Bangla clickbait model unavailable, returning 0.0 fallback")
        return {"clickbait_score": 0.0}

    try:
        truncated = text[:1000]

        # Apply the same normalization used at training time (imported from
        # bn_text_utils, shared with train_clickbait_bn.py) before vectorizing.
        normalized = normalize_bn_text(truncated)

        if not normalized:
            return {"clickbait_score": 0.0}

        vec_word = _bn_word_vectorizer.transform([normalized])
        vec_char = _bn_char_vectorizer.transform([normalized])
        vec = hstack([vec_word, vec_char]).tocsr()

        score = float(_bn_model.predict_proba(vec)[0][1])
        return {"clickbait_score": round(score, 4)}
    except Exception as e:
        logger.error(f"❌ clickbait predict() (Bangla) error: {e}")
        return {"clickbait_score": 0.0}
