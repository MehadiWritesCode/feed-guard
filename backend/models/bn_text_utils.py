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
import unicodedata

_URL_RE = re.compile(r"(https?://\S+|www\.\S+)")
_PUNCT_RE = re.compile(r"[^\w\s\u0980-\u09FF]")  # keep Bangla block + word chars
_MULTISPACE_RE = re.compile(r"\s+")
_REPEAT_CHAR_RE = re.compile(r"(.)\1{2,}")  # 3+ same char in a row -> 2


def normalize_bn_text(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text))
    text = _URL_RE.sub(" ", text)
    text = _PUNCT_RE.sub(" ", text)
    text = _REPEAT_CHAR_RE.sub(r"\1\1", text)
    text = _MULTISPACE_RE.sub(" ", text).strip()
    return text
