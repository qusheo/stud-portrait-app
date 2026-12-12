"""Evaluate the current classifier on saved gold labels without overwriting history.

Run from backend/src:
python -m studportrait_classifier.validation.evaluate_current --output <report.json>
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from studportrait_classifier import classify_project
from studportrait_classifier.catalog import ALL_INTERESTS
from studportrait_classifier.core import CLASSIFIER_VERSION
from studportrait_classifier.lexicon import ACTIVITY_PHRASES


VALIDATION_DIRECTORY = Path(__file__).resolve().parent
THRESHOLDS = {"interests": 0.50, "activities": 0.60}
LABEL_CODES = {"interests": sorted(ALL_INTERESTS), "activities": sorted(ACTIVITY_PHRASES)}


def calculate_metrics(counts):
    tp, fp, fn = (counts.get(key, 0) for key in ("tp", "fp", "fn"))
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "support": tp + fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def evaluate_record(record):
    profile = classify_project(record["project"])
    comparisons = {}
    for kind, threshold in THRESHOLDS.items():
        expected = set(record["gold"][kind])
        predicted = {code for code, score in profile[kind].items() if score >= threshold}
        comparisons[kind] = {
            "expected": sorted(expected), "predicted": sorted(predicted),
            "tp": sorted(expected & predicted), "fp": sorted(predicted - expected),
            "fn": sorted(expected - predicted), "exact": expected == predicted,
        }
    return {
        "id": record["id"], "title": record["project"]["title"],
        "source": record["source"], "annotation_note": record.get("annotation_note"),
        "comparisons": comparisons, "profile": profile,
    }


def summarize(items):
    summary = {}
    for kind, codes in LABEL_CODES.items():
        counts = Counter()
        per_label = {code: Counter() for code in codes}
        for item in items:
            comparison = item["comparisons"][kind]
            for outcome in ("tp", "fp", "fn"):
                counts[outcome] += len(comparison[outcome])
                for code in comparison[outcome]:
                    per_label[code][outcome] += 1
        summary[kind] = {
            **calculate_metrics(counts),
            "exact_records": sum(item["comparisons"][kind]["exact"] for item in items),
            "with_any_signal": sum(bool(item["profile"][kind]) for item in items),
            "with_threshold_signal": sum(bool(item["comparisons"][kind]["predicted"]) for item in items),
            "per_label": {code: calculate_metrics(value) for code, value in per_label.items()},
        }
    return summary


def build_report():
    source_bytes = (VALIDATION_DIRECTORY / "gold_labels.json").read_bytes()
    records = json.loads(source_bytes)["labels"]
    items = [evaluate_record(record) for record in records]
    return {
        "classifier_version": CLASSIFIER_VERSION,
        "dataset": "gold_labels.json",
        "dataset_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "size": len(items), "thresholds": THRESHOLDS,
        "source_counts": dict(Counter(item["source"] for item in items)),
        "limitation": "Development/regression sample, not an independent holdout; no gold product labels.",
        "metrics": summarize(items),
        "exact_both": sum(all(c["exact"] for c in item["comparisons"].values()) for item in items),
        "items": items,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = build_report()
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "version": report["classifier_version"], "size": report["size"],
        "exact_both": report["exact_both"],
        "metrics": {kind: {k: v for k, v in values.items() if k != "per_label"}
                    for kind, values in report["metrics"].items()},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
