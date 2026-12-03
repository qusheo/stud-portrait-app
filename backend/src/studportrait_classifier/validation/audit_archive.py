"""Проверка покрытия словаря старым JSON. Не оценивает precision/recall.

Usage: python audit_archive.py /path/to/projects_keywords_final.json
Старые categories/tags игнорируются: они могли быть автоматически сгенерированы.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import time

from studportrait_classifier import classify_project


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--json-output", type=Path)
    args = parser.parse_args()

    raw = json.loads(args.archive.read_text(encoding="utf-8"))
    projects = raw["projects"] if isinstance(raw, dict) else raw
    counts = Counter()
    activities = Counter()
    without_any = []
    only_low = []
    samples = {}
    start = time.perf_counter()
    for project in projects:
        # В старой выгрузке «categories» генерировались разными способами.
        copy = dict(project, categories=[])
        profile = classify_project(copy)
        counts.update(profile["interests"].keys())
        activities.update(profile["activities"].keys())
        if not profile["interests"]:
            without_any.append({"id": project.get("id"), "title": project.get("title")})
        elif max(profile["interests"].values()) < .5:
            only_low.append({"id": project.get("id"), "title": project.get("title")})
        for code in profile["interests"]:
            if code not in samples:
                samples[code] = {"id": project.get("id"), "title": project.get("title")}

    report = {
        "note": "Предварительное покрытие словаря без официальных направлений. НЕ точность и НЕ полнота правильной классификации.",
        "source": str(args.archive),
        "projects": len(projects),
        "with_any_interest": len(projects) - len(without_any),
        "without_interests": len(without_any),
        "with_weak_interests_only": len(only_low),
        "interest_frequency": dict(counts.most_common()),
        "activity_frequency": dict(activities.most_common()),
        "interests_never_detected": sorted(set(__import__("studportrait_classifier").ALL_INTERESTS) - set(samples)),
        "missing_samples": without_any[:25],
        "weak_samples": only_low[:25],
        "example_per_interest": samples,
        "elapsed_seconds": round(time.perf_counter() - start, 2),
    }
    if args.json_output:
        args.json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("example_per_interest", "missing_samples", "weak_samples")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
