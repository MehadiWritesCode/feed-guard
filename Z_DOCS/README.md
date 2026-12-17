# FeedGuard Documentation

Start with `PROJECT-OVERVIEW.md`, then follow the path that fits what you want to do.
The honest picture (numbers and limits) is in the **`analysis/`** folder.

| Doc | What it covers |
| --- | -------------- |
| [PROJECT-OVERVIEW.md](PROJECT-OVERVIEW.md) | What FeedGuard is, its three parts, how data flows |
| [SETUP-GUIDE.md](SETUP-GUIDE.md) | **Run everything manually**: Supabase, backend, dashboard, extension, retraining, graphs |
| [analysis/limitation.md](analysis/limitation.md) | **Honest limitations**: what it cannot see, weak models, security gaps, unfinished features, known bugs |
| [analysis/output.md](analysis/output.md) | **Honest output**: real model numbers, deployed thresholds, API output, what the user sees |
| [backend/BACKEND-API.md](backend/BACKEND-API.md) | Every backend endpoint, request and response |
| [backend/BACKEND-FILES-EXPLAINED.md](backend/BACKEND-FILES-EXPLAINED.md) | Every file in `backend/` |
| [backend/ML-MODELS.md](backend/ML-MODELS.md) | The AI models, results, how signals become a flag |
| [backend/DATA-PIPELINE.md](backend/DATA-PIPELINE.md) | Dataset cleaning, problems found in the raw data, label conventions |
| [backend/TRAINING-GUIDE.md](backend/TRAINING-GUIDE.md) | Retrain the models step by step |
| [backend/CHANGELOG.md](backend/CHANGELOG.md) | What changed and when |
| [database/DATABASE-SCHEMA.md](database/DATABASE-SCHEMA.md) | Supabase tables and columns |
| [extensions/EXTENSION-EXPLAINED.md](extensions/EXTENSION-EXPLAINED.md) | The Chrome extension, file by file |
| [frontend/FRONTEND-EXPLAINED.md](frontend/FRONTEND-EXPLAINED.md) | The dashboard |
| [EVALUATION-REPORTS.md](EVALUATION-REPORTS.md) | The graphs in `figures/` and how to read them |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Common problems and fixes |

## Which doc do I need?

- **"I want to run the project."** `SETUP-GUIDE.md` (parts A and B) → `TROUBLESHOOTING.md`.
- **"Is it any good? What can it not do?"** `analysis/output.md` → `analysis/limitation.md`.
- **"I want to understand the AI."** `backend/ML-MODELS.md` → `backend/DATA-PIPELINE.md`.
- **"I want to improve or retrain a model."** `SETUP-GUIDE.md` (part C) →
  `backend/TRAINING-GUIDE.md` → `backend/DATA-PIPELINE.md` → `EVALUATION-REPORTS.md`.
- **"I want to change what gets flagged."** `backend/ML-MODELS.md` (section _How signals
  combine_) and `backend/scoring.py`.

## Layout of this folder

```
Z_DOCS/
├── README.md, PROJECT-OVERVIEW.md, SETUP-GUIDE.md, TROUBLESHOOTING.md, EVALUATION-REPORTS.md
├── analysis/      limitation.md, output.md
├── backend/       API, files, ML models, data pipeline, training, changelog
├── database/      schema
├── extensions/    Chrome extension
├── frontend/      dashboard
└── figures/       evaluation graphs (01_datasets, 02_models, 03_comparison, _archive_old)
```

## Graphs

`figures/` holds all evaluation graphs (confusion matrices, ROC and precision-recall
curves, threshold analysis, per-class metrics), organized by model. See
[EVALUATION-REPORTS.md](EVALUATION-REPORTS.md).
