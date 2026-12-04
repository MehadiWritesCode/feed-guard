# FeedGuard Documentation

Start with `PROJECT-OVERVIEW.md`, then follow the path that fits what you want to do.

| Doc | What it covers |
| --- | -------------- |
| [PROJECT-OVERVIEW.md](PROJECT-OVERVIEW.md) | What FeedGuard is, its three parts, how data flows |
| [SETUP-GUIDE.md](SETUP-GUIDE.md) | Run everything locally (Supabase, backend, frontend, extension) |
| [BACKEND-API.md](BACKEND-API.md) | Every backend endpoint, request and response |
| [BACKEND-FILES-EXPLAINED.md](BACKEND-FILES-EXPLAINED.md) | Every file in `backend/` |
| [DATABASE-SCHEMA.md](DATABASE-SCHEMA.md) | Supabase tables and columns |
| [EXTENSION-EXPLAINED.md](EXTENSION-EXPLAINED.md) | The Chrome extension, file by file |
| [FRONTEND-EXPLAINED.md](FRONTEND-EXPLAINED.md) | The dashboard |
| [ML-MODELS.md](ML-MODELS.md) | The AI models, results, how signals become a flag, limitations |
| [DATA-PIPELINE.md](DATA-PIPELINE.md) | Dataset cleaning, the problems found in the raw data, label conventions |
| [TRAINING-GUIDE.md](TRAINING-GUIDE.md) | Retrain the models step by step |
| [EVALUATION-REPORTS.md](EVALUATION-REPORTS.md) | The graphs in `figures/` and how to read them |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Common problems and fixes |
| [CHANGELOG.md](CHANGELOG.md) | What changed and when |

## Which doc do I need?

- **"I want to run the project."** `SETUP-GUIDE.md` → `TROUBLESHOOTING.md`.
- **"I want to understand the AI."** `ML-MODELS.md` → `DATA-PIPELINE.md`.
- **"I want to improve or retrain a model."** `TRAINING-GUIDE.md` → `DATA-PIPELINE.md` →
  `EVALUATION-REPORTS.md`.
- **"I want to change what gets flagged."** `ML-MODELS.md` (section _How signals combine_)
  and `backend/scoring.py`.

## Graphs

`figures/` holds all evaluation graphs (confusion matrices, ROC and precision-recall
curves, threshold analysis, per-class metrics), organized by model. See
[EVALUATION-REPORTS.md](EVALUATION-REPORTS.md).
