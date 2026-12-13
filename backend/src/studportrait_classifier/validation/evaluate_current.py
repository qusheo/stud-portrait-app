"""Evaluate the current classifier on saved gold labels without overwriting history.

Run from backend/src:
python -m studportrait_classifier.validation.evaluate_current --output <report.json>
"""

import argparse
from collections import Counter
import hashlib
import json
import statistics
import time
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
        "false_prediction_rate": fp / (tp + fp) if tp + fp else None,
        "miss_rate": fn / (tp + fn) if tp + fn else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def evaluate_record(record):
    profile = classify_project(record["project"], diagnostics=True)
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
            "top_false_positives": sorted(
                [code for code in codes if per_label[code]["fp"]],
                key=lambda code: (-per_label[code]["fp"], code),
            )[:5],
            "top_misses": sorted(
                [code for code in codes if per_label[code]["fn"]],
                key=lambda code: (-per_label[code]["fn"], code),
            )[:5],
            "per_label": {code: calculate_metrics(value) for code, value in per_label.items()},
        }
    return summary


def load_records(*, original_labels=False):
    """Restore historical labels from the audit trail without duplicating project texts."""
    source_bytes = (VALIDATION_DIRECTORY / "gold_labels.json").read_bytes()
    dataset = json.loads(source_bytes)
    if original_labels:
        records_by_id = {record["id"]: record for record in dataset["labels"]}
        for change in dataset.get("annotation_history", {}).get("changes", []):
            record = records_by_id[change["project_id"]]
            record["gold"] = change["previous_gold"]
            record["annotation_note"] = change["previous_annotation_note"]
    return dataset, hashlib.sha256(source_bytes).hexdigest()


def build_report(*, original_labels=False):
    dataset, source_hash = load_records(original_labels=original_labels)
    records = dataset["labels"]
    items = [evaluate_record(record) for record in records]
    timings = []
    for _ in range(20):
        start = time.perf_counter()
        for record in records:
            classify_project(record["project"])
        timings.append(time.perf_counter() - start)
    return {
        "classifier_version": CLASSIFIER_VERSION,
        "timing": {"warm_runs": 20, "median_seconds": statistics.median(timings), "diagnostics": False},
        "dataset": "gold_labels.json",
        "dataset_sha256": source_hash,
        "annotation_revision": "original" if original_labels else dataset.get("annotation_revision", "original"),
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
    parser.add_argument("--original-labels", action="store_true", help="Restore labels preceding the documented review")
    args = parser.parse_args()
    report = build_report(original_labels=args.original_labels)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "version": report["classifier_version"], "size": report["size"],
        "exact_both": report["exact_both"],
        "metrics": {kind: {k: v for k, v in values.items() if k != "per_label"}
                    for kind, values in report["metrics"].items()},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
