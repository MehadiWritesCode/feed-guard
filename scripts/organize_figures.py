import argparse
import re
import shutil
from pathlib import Path

SRC = Path("backend/eval_outputs")
ROOT = Path("Z_DOCS/figures")
ARCHIVE = ROOT / "_archive_old" / "pre_cleaning_2026-11-30"

RETRAINED = {"fake_news_en", "fake_news_bn", "clickbait_en", "clickbait_bn", "emotion_bn"}
UNCHANGED = {"emotion_en"}

MODEL_DIRS = [
    "fake_news_en", "fake_news_bn", "clickbait_en", "clickbait_bn",
    "emotion_en", "emotion_bn", "emotion_banglish",
    "hate_bn", "toxicity_banglish",
]
SKELETON = (
    ["01_datasets/class_distribution", "01_datasets/data_cleaning"]
    + [f"02_models/{m}" for m in MODEL_DIRS]
    + ["03_comparison/algorithm_comparison", "03_comparison/summary"]
    + ["_archive_old/pre_cleaning_2026-11-30/models",
       "_archive_old/pre_cleaning_2026-11-30/comparison",
       "_archive_old/duplicates"]
)

KINDS = "confusion_matrix|roc_curve|pr_curve|class_distribution|class_metrics"
PAT = re.compile(rf"^(?P<model>[a-z_]+?)_(?P<kind>{KINDS})(?P<copy> - Copy)?\.png$")


def move(src: Path, dst: Path, dry: bool, log: list):
    log.append((src.name, str(dst)))
    if dry:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst = dst.with_name(dst.stem + "_dup" + dst.suffix)
    shutil.move(str(src), str(dst))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not SRC.exists():
        raise SystemExit(f"{SRC} পাওয়া যায়নি -- repo root (feedGuard/) থেকে চালাও।")

    for d in SKELETON:
        p = ROOT / d
        if not a.dry_run:
            p.mkdir(parents=True, exist_ok=True)
            (p / ".gitkeep").touch()

    log, other = [], []
    for f in sorted(SRC.iterdir()):
        if not f.is_file():
            continue
        m = PAT.match(f.name)
        if f.suffix == ".png" and " - Copy" in f.name:
            move(f, ROOT / "_archive_old/duplicates" / f.name, a.dry_run, log)
        elif m and m["model"] in UNCHANGED:
            move(f, ROOT / "02_models" / m["model"] / f"{m['kind']}.png", a.dry_run, log)
        elif m and m["model"] in RETRAINED:
            move(f, ARCHIVE / "models" / m["model"] / f"{m['kind']}.png", a.dry_run, log)
        elif f.name.startswith(("model_", "overall_")) or f.name == "model_performance_summary.csv":
            move(f, ARCHIVE / "comparison" / f.name, a.dry_run, log)
        else:
            other.append(f.name)

    tag = "[DRY-RUN] " if a.dry_run else ""
    print(f"{tag}{len(log)} টা ফাইল সরানো হলো/হবে:")
    for name, dst in log:
        print(f"  {name:55s} -> {dst}")
    if other:
        print(f"\nচিনতে পারিনি, যেমন আছে তেমন রাখলাম: {other}")
    if not a.dry_run:
        print(f"\n✅ কাঠামো তৈরি: {ROOT}/")


if __name__ == "__main__":
    main()
