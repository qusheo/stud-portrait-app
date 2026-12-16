"""Один автономный прогон из backend/src. Результат и необязательные кеши хранятся вне дерева исходников."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np
from threadpoolctl import threadpool_limits

from studportrait_classifier import classify_project
from studportrait_classifier.core import CLASSIFIER_VERSION
from .corpus import CODES, DATA, FIELDS, GROUPS, THRESHOLDS, digest, fragments, groups_for, read, records, targets
from .evaluation import compare, counts, measure
from .scoring import fixed_scores, normalized, prepare
from .signals import ACTION, TOPIC


def explain(project):
    """Разбор без загрузки трансформеров и без выбора порога по входному тексту."""
    profile = classify_project(project, diagnostics=True)
    strongest = {}
    for hit in profile["diagnostics"]:
        if "activity" in hit:
            code = hit["activity"]
            grade = hit["signal_class"]
            if code not in strongest or grade > strongest[code]["class"]:
                strongest[code] = {"class": grade, "score": float(normalized(grade)), "accepted": hit["accepted"]}
    topics = {code: {"score": value} for code, value in profile[TOPIC].items()}
    return {"products": list(profile["products"]), "product_topics": list(profile["product_topics"]),
            "topic_classes": profile["topic_classes"], "matched_phrases": profile["matched_phrases"],
            "activity_labels": profile["activity_labels"], "product_labels": profile["product_labels"],
            "candidates": {ACTION: strongest, TOPIC: topics}, "evidence": profile["diagnostics"]}


def simplified(project, variant):
    fields = {k: project.get(k) or "" for k in FIELDS}
    if variant in ("title", "description"):
        return {variant: fields[variant]}
    if variant == "without_product":
        return {k: v for k, v in project.items() if k != "desired_product"}
    if variant == "unstructured":
        return {"description": "\n".join(fields.values())}
    if variant == "reordered":
        return dict(reversed(project.items()))
    if variant == "free_topic":
        return {"title": fields["title"], "goal": fields["description"], "tasks": fields["desired_product"]}
    raise ValueError(variant)


def robustness(rows):
    """Проверяем действующий профиль и фиксированные пороги на тех же текстах."""
    gold = targets(rows)
    threshold = np.array([THRESHOLDS[kind] for kind, _ in CODES])
    original = fixed_scores(rows, True) >= threshold
    result = {}
    for variant in ("title", "description", "without_product", "unstructured", "reordered", "free_topic"):
        changed = [{"project": simplified(r["project"], variant)} for r in rows]
        pred = fixed_scores(changed, True) >= threshold
        result[variant] = {k: dict(measure(gold[:, cols], pred[:, cols]),
                                   changed=int((pred[:, cols] != original[:, cols]).sum()))
                           for k, cols in GROUPS.items()}
    return result


def roles(rows, data):
    lookup = {(r["id"], i): (j, fragment)
              for j, (r, i, fragment) in enumerate(
                  (r, i, text) for r in rows for i, (_, text) in enumerate(fragments(r["project"])))}
    annotated = read(DATA / "roles.json")
    actual, evidence = [], []
    for item in annotated:
        j, text = lookup[item["id"], item["index"]]
        if text != item["text"]:
            raise ValueError("Исходные фрагменты изменились")
        actual.append(item["role"] == "task")
        evidence.append(data.parts[j, GROUPS[ACTION]].max())
    return {str(t): counts(np.array(actual), np.array(evidence) >= t) for t in (1, 2, 3)}


def run(models, cache):
    start = perf_counter()
    rows = records()
    print("Подготовка правил и локальных моделей", flush=True)
    inputs = prepare(rows, models, cache)
    ready = perf_counter()
    print("Сравнение на пяти разбиениях", flush=True)
    report, _ = compare(rows, inputs, models, cache)
    compared = perf_counter()
    report.update(classifier=CLASSIFIER_VERSION, size=len(rows), groups=len(set(groups_for(rows))),
                  inputs=digest([rows, read(DATA / "review.json"), read(DATA / "profiles.json")]),
                  roles=roles(rows, inputs), robustness=robustness(rows))
    report["timing"] = dict(prepare=ready-start, comparison=compared-ready, total=perf_counter()-start)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, help="Дополнительные эксперименты с моделями из encoders/ и mdeberta/")
    parser.add_argument("--cache", type=Path, help="Сохранить вычисленные векторы для повторного прогона")
    parser.add_argument("--out", type=Path, help="Необязательный JSON с метриками и ошибками")
    parser.add_argument("--explain", type=Path, help="Один проект в JSON, классы действий и оценки тем")
    args = parser.parse_args()
    if args.explain:
        print(json.dumps(explain(read(args.explain)), ensure_ascii=False, indent=2))
        return
    if args.out and args.out.exists():
        parser.error("Файл результата уже существует. Выберите новое имя.")
    directory = nullcontext(args.cache) if args.cache or not args.models else tempfile.TemporaryDirectory()
    with threadpool_limits(limits=1), directory as tmp:
        cache = Path(tmp) if tmp else None
        if cache:
            cache.mkdir(exist_ok=True, parents=True)
        result = run(args.models, cache)
    for name, groups in result["methods"].items():
        print(name, " ".join(f"{key} F1={metrics['f1']:.3f}" for key, metrics in groups.items()))
    if args.out:
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
