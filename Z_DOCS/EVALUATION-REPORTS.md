# Evaluation Reports (graphs and metrics)

All graphs live in `Z_DOCS/figures/`. They are produced by `scripts/generate_reports.py` (run from `backend/`)
from the **saved models** and the **same test files the models were evaluated on**, so
the pictures always match the numbers in `ML-MODELS.md`.

## Folder layout

```
Z_DOCS/figures/
├── 01_datasets/                 dataset-level graphs (class balance, what cleaning removed)
│   ├── class_distribution/
│   └── data_cleaning/
├── 02_models/                   one folder per model  ← generate_reports.py writes here
│   ├── fake_news_en/    fake_news_bn/
│   ├── clickbait_en/    clickbait_bn/
│   ├── emotion_en/      emotion_bn/      emotion_banglish/
│   ├── hate_bn/         toxicity_banglish/
│   └── _summary.csv             one line per model (accuracy, F1, AUC ...)
├── 03_comparison/               cross-model comparison graphs
│   ├── algorithm_comparison/
│   └── summary/
└── _archive_old/                graphs from before the data cleaning (kept for "before/after")
```

> `01_datasets/` and `03_comparison/` are created empty (`.gitkeep`) and are filled by the
> dataset and comparison report step. `emotion_en/` still holds its three original graphs
> (that model was not retrained).

`python scripts/organize_figures.py` (run once from the repo root) created this structure
and moved the old `backend/eval_outputs/` graphs: the unchanged English-emotion graphs into
`02_models/emotion_en/`, the graphs of the retrained models into `_archive_old/`, and the
`- Copy` duplicates into `_archive_old/duplicates/`.

## Running it

From `backend/` (needs `matplotlib`, and the models + `data/clean/` in place):

```bash
python ../scripts/generate_reports.py                                   # all 8 models
python ../scripts/generate_reports.py --only emotion_bn,hate_bn         # some of them
python ../scripts/generate_reports.py --only toxicity_banglish,emotion_banglish
python ../scripts/generate_reports.py --out ../Z_DOCS/figures           # output root (this is the default)
```

A model whose `.pkl` or test data is missing prints `SKIP` and the rest continue.

> **Known mismatch:** the script's "deployed threshold" for Banglish toxicity is 0.70, but
> `backend/scoring.py` uses 0.80 (`BANGLISH_TOXICITY_THRESHOLD`). Change `deployed=` for
> `toxicity_banglish` in `CONFIGS` and re-run to make the report match the app.

`--banglish-normalizer legacy|current` (default `legacy`): the two Banglish models read
`.xlsx` files and rebuild their own test split. They were trained with the **old**
`normalize_bn_text`; the current one changes the row count slightly, which reshuffles the
split and would put ~26% of training rows into the test set. `legacy` reproduces the real
test set. Use `current` only after retraining the Banglish models with the current code.

## What is in each model folder

| File | What it shows | When to look at it |
| ---- | ------------- | ------------------ |
| `confusion_matrix.png`, `confusion_matrix_normalized.png` | counts / row-percentages of predicted vs actual class | which classes get confused |
| `roc_curve.png` | true-positive vs false-positive rate for every threshold (emotion: one-vs-rest per class). Two dots mark threshold 0.50 and the **deployed** threshold | overall separation power (AUC) |
| `pr_curve.png` | precision vs recall; the dashed line is the "always say yes" baseline | the right view when the positive class is rare |
| `score_distribution.png` | model score histogram for real positives vs real negatives, with threshold lines | how well-separated the two groups are |
| `threshold_analysis.png` | precision, recall, F1 as the flag threshold moves | **choosing a flag threshold**; shows the deployed one and the tuned one if it exists |
| `class_metrics.png` | precision / recall / F1 per class with the number of test samples | weak classes (e.g. emotion `fear`) |
| `accuracy_by_length.png` | accuracy by number of words (grey bars have < 30 samples) | whether short or long text behaves differently |
| `confidence_distribution.png` | (multi-class) confidence of correct vs wrong answers | whether low confidence can be used as a "not sure" signal |
| `types_class_metrics.png`, `types_confusion_matrices.png` | (Banglish toxicity) per toxic-type results and one 2×2 matrix per type | which toxic types are well recognised |
| `top_features.csv` | words with the largest weight per class (linear models only) | spotting bias such as the word `বাচ্চা` |
| `metrics.json` | every number above in machine-readable form, including `at_deployed_threshold` | quoting numbers in reports |

`top_features` is a CSV and not a picture on purpose: matplotlib cannot draw Bangla
conjunct letters correctly, so Bangla words in a chart would look broken.

### `metrics.json` fields

- Binary models: `at_threshold_0_5` (accuracy, precision, recall, f1, macro_f1),
  `at_deployed_threshold` (the threshold from `scoring.py`, the share of items it would
  flag, and the precision and recall you actually get in the app), `roc_auc`, `pr_auc`,
  `prevalence`, `tuned_threshold` (fake news BN only), `accuracy_by_length`.
- Multi-class models: `at_threshold_0_5` (accuracy, macro_f1, weighted_f1), `per_class`
  (precision, recall, f1, support), `roc_auc_ovr`, `label_map`, `accuracy_by_length`.
- Banglish toxicity also has `toxic_types` (macro-F1 and per-type results).

## Built-in safety checks

- If a binary model's ROC-AUC is **below 0.5**, the script prints a warning: the labels are
  almost certainly inverted. (This is how the reversed English fake-news labels would have
  been caught.)
- For `emotion_bn` the script prints the `class → label` mapping it used. It must match the
  deployed `emotion_labels_bn.pkl` (see `DATA-PIPELINE.md`).

## Reading the graphs honestly

- The test sets come from **public datasets**, not real feeds. Treat the numbers as the
  best case.
- Bangla clickbait is evaluated on websites the model never saw, which is deliberately
  harder.
- Compare a model's `at_deployed_threshold` precision/recall with its 0.50 numbers: the app
  flags only at the stricter threshold, so recall is lower than the headline accuracy
  suggests.
- `_archive_old/` graphs were made on different splits and different data; they are for
  the story, not for a like-for-like comparison.

## Legacy script

`backend/evaluate.py` is the original evaluator. It re-splits the raw data itself, so its
numbers do **not** match the clean test sets. Use `scripts/generate_reports.py` for anything new.
