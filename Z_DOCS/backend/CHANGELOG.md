# Changelog

Notable changes to the AI models, data and documentation. Older history: `git log`.

## 2026-12-17 — Documentation brought in line with the code

No model or code was changed; only the documentation under `Z_DOCS/`.

### Added
- `analysis/limitation.md`: honest list of what FeedGuard cannot do, where the models are
  weak, security/privacy gaps, unfinished features and checked code inconsistencies.
- `analysis/output.md`: the real model numbers (at 0.50 and at the deployed thresholds), what the
  API returns, what the user sees, and observed examples.
- `SETUP-GUIDE.md` rewritten as a full manual: Supabase tables (SQL), Google sign-in, running
  the backend/dashboard/extension, retraining, graphs, quick tests, tunable settings.

### Corrected (the docs were out of date)
- `BLEND_THRESHOLD` is **0.65** in `scoring.py` (docs said 0.45).
- The post text is **not stored**: `main.py` writes `post_text = ""` (docs said "first 500
  characters"). The extension sends up to 1,000 characters (docs said 500).
- `generate_reports.py` lives in `scripts/` and is run from `backend/` as
  `python ../scripts/generate_reports.py`. References to a non-existent `data_audit.py` were removed.
- Banglish results added to `ML-MODELS.md` (toxicity accuracy 0.935; emotion accuracy 0.593).
- Scam detection is described as a plan only; there is no scam code in the repository.
- `EXTENSION-EXPLAINED.md` `content.js` section rewritten (the old text described functions
  that no longer exist); `TROUBLESHOOTING.md` lost an outdated entry about a relative path in
  `toxicity.py` and gained entries for ports, the "NOTHING found" panel and image-only posts.
- `DATABASE-SCHEMA.md`: notes on the missing `toxicity_score` in the generated types file and on
  posts and comments sharing one table.

### Found while checking (not fixed, see `analysis/limitation.md` section 6)
- `suppressed_toxicity` is not returned by `main.py`; `fetchWeeklyReport()` drops
  `avg_toxicity_score`, `avg_clickbait_score` and `dominant_emotion`; session counters count
  posts and comments differently; Banglish toxicity "deployed" threshold in the report (0.70)
  differs from `scoring.py` (0.80); no backend authentication.

## 2026-11-30 — Data cleaning and model retraining

### Added
- `backend/prepare_all.py`: one command that cleans all datasets (de-duplication,
  label-conflict removal, leak-free splits, source-tag stripping, Anger/Sadness fix) and
  writes `backend/data/clean/` plus `prepare_report.json`.
- `scripts/generate_reports.py`: confusion matrices, ROC/PR curves, threshold analysis,
  per-class metrics, accuracy by length, top features and `metrics.json` per model.
- `scripts/organize_figures.py`: builds the `Z_DOCS/figures/` folder structure and archives
  the old graphs.
- Docs: `DATA-PIPELINE.md`, `TRAINING-GUIDE.md`, `EVALUATION-REPORTS.md`, `CHANGELOG.md`,
  `Z_DOCS/README.md`.

### Fixed
- **Bangla tokenization:** the default scikit-learn word pattern cut Bangla words at vowel
  signs. Bangla word vectorizers now split on whitespace (`token_pattern=r"\S+"`).
- **`normalize_bn_text`:** zero-width characters are removed instead of becoming spaces;
  in-word junk characters (`জে’লা`, `কাঁ;টা`) are joined; "N hours ago" and timestamps are
  removed; `�` is deleted. It is now identical to the cleaner used in training.
- **English fake news:** WELFake's label 1 means _fake_ (the documentation says the
  opposite), so the model was learning the opposite meaning. Fixed; the "(Reuters)" shortcut
  and similar source tags are stripped.
- **Emotion (Bangla):** the label file listed names in a different order than the model's
  probability columns, so emotions were shown under the wrong names; and the dataset's
  `Anger`/`Sadness` columns are swapped. Both fixed (see `DATA-PIPELINE.md`).
- **Train/test leakage:** datasets are merged, de-duplicated and split once.
- **Bangla fake news inference:** `models/fake_news.py` now normalizes Bangla text before
  scoring, as the retrained model expects.

### Changed
- `train_clickbait.py`, `train_clickbait_bn.py`, `train_emotion_bn.py`,
  `train_fake_news_en.py`, `train_fake_news_bn.py`, `train_toxicity_bn.py` read
  `data/clean/*_train.csv` / `*_test.csv`.
- Model selection on imbalanced data uses **macro-F1** (clickbait BN, emotion BN) or
  **fake-class F1** (fake news BN) instead of accuracy.
- Bangla clickbait is split by website so the test set contains unseen sites.
- `.gitignore` now also lists `backend/backup_old/` and `.env`; `.env` files were removed
  from git tracking.
- `ML-MODELS.md` rewritten (three language paths, current scoring rules, honest results and
  limitations); `BACKEND-API.md`, `BACKEND-FILES-EXPLAINED.md`, `SETUP-GUIDE.md`,
  `TROUBLESHOOTING.md`, `PROJECT-OVERVIEW.md`, `DATABASE-SCHEMA.md` updated to match.

### Results (test sets, threshold 0.50)

| Model              | Before (approx.) | After                              |
| ------------------ | ---------------- | ---------------------------------- |
| English fake news  | 96% accuracy     | 93.3% accuracy                     |
| Bangla fake news   | 88.5% accuracy   | 96.0% accuracy, fake-class F1 0.86 |
| English clickbait  | 96% accuracy     | 95% accuracy                       |
| Bangla clickbait   | 79% accuracy     | 82.8% accuracy, macro-F1 0.79      |
| Bangla emotion     | wrong label names | correct names; macro-F1 0.52       |
| Bangla hate speech | —                | 90.4% accuracy                     |

> The "before" and "after" numbers are **not measured on the same test set**. The new test
> sets contain no duplicates and (clickbait) only unseen websites, so they are harder.
> The English drop is expected: the old score partly came from the "Reuters" shortcut.

### Known open issues
- Bangla hate speech over-scores the word `বাচ্চা`; some insults in that dataset are
  labelled "not hate".
- `BLEND_THRESHOLD = 0.45` can flag a harmless text from three mid-level scores; consider
  0.65 after checking real posts. (*Later raised to 0.65 in the code, see 2026-12-17.*)
- `fake_news_threshold_bn.pkl` (0.787) is saved but not used by `models/fake_news.py`.
- Posts whose text is only inside an image cannot be analyzed.
