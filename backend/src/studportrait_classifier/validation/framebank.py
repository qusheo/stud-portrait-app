"""Изолированное сравнение IsaNLP с рабочими правилами. Запускать отдельным процессом."""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import random
from time import perf_counter
from unittest.mock import patch

import numpy as np

from studportrait_classifier import core
from studportrait_classifier.activity import Grade, MIN_ACTION_GRADE, set_grade
from studportrait_classifier.lexicon import EXTERNAL_AGENTS, EXTERNAL_SUBJECTS
from . import constructions
from .corpus import DATA, GROUPS, LABEL_CODES, THRESHOLDS, digest, fragments, groups_for, read, records, targets
from .evaluation import exclusions, grouped_intervals, measure
from .framebank_links import build_links, reference, resolve
from .scoring import fixed_scores
from .signals import ACTION, ordinal

METHODS = ("rules", "syntax", "srl", "combined", "combined_no_srl", "srl_fallback")


def sample():
    notes = read(DATA / "relations.json")
    rows = records()
    ids = random.Random(notes["seed"]).sample(sorted(r["id"] for r in rows), notes["sample_size"])
    if digest(sorted(ids)) != notes["ids_sha256"]:
        raise ValueError("Изменился состав выборки")
    selected = set(ids)
    # Сохраняем связи через организаторов и дубли вне подвыборки.
    groups = [g for r, g in zip(rows, groups_for(rows)) if r["id"] in selected]
    return [r for r in rows if r["id"] in selected], np.array(groups)


def annotations(rows):
    texts = {(r["id"], i): t for r in rows for i, (_, t) in enumerate(fragments(r["project"]))}
    roles = {(r["id"], r["index"]): r for r in read(DATA / "roles.json") if (r["id"], r["index"]) in texts}
    for item in read(DATA / "relations.json")["fragments"]:
        key = item["id"], item["index"]
        text = texts[key]
        old = roles.pop(key, None)
        if old is not None and text != old["text"]:
            raise ValueError(f"Изменён фрагмент {key}")
        if (old is None) != item["scope"].startswith("intent_"):
            raise ValueError(f"Неверная подвыборка {key}")
        yield key, text, item, old and old["role"]
    if roles:
        raise ValueError("Не все фрагменты получили разметку связей")


def inputs(rows):
    texts = {}
    for row in rows:
        project = row["project"]
        for parts in (None, list(fragments(project))):
            for _, _, _, sentence, *_ in core._sentences(project, parts):
                texts[sentence] = None
    for _, text, _, _ in annotations(rows):
        texts[text] = None
    return list(texts)


@contextmanager
def experiment(method, parsed, counts=None):
    """Только для однопоточного CLI. Подмена функций завершается даже при ошибке."""
    if method == "rules":
        yield
        return

    if counts is None:
        counts = Counter()
    local = method in constructions.LOCAL
    original_sentences, original_assess = core._sentences, core.assess
    current = None

    def sentences(*args, **kwargs):
        nonlocal current
        for row in original_sentences(*args, **kwargs):
            current = parsed[row[3]]
            yield row

    def bind(words, starts, actions, start, end):
        if local:
            return constructions.bind(current, method, words, starts, actions, start, end)
        return resolve(current, method, words, starts, actions, start, end)

    def assess(words, *args, **kwargs):
        if local:
            return constructions.assess(original_assess, current, method, counts, words, *args, **kwargs)
        result = original_assess(words, *args, **kwargs)
        action = kwargs.get("action")
        if current and action and result["accepted"]:
            actors = current.actors.get(action.position, ())
            if any(words[i] in EXTERNAL_SUBJECTS or words[i] in EXTERNAL_AGENTS for i in actors):
                set_grade(result, Grade.OTHER_ROLE, "external_actor")
        return result

    with (patch.object(core, "_sentences", sentences), patch.object(core, "nearest_action", bind),
          patch.object(core, "assess", assess)):
        yield


def _metrics(expected, actual):
    tp, fp, fn = len(actual & expected), len(actual - expected), len(expected - actual)
    return dict(tp=tp, fp=fp, fn=fn, precision=tp / max(1, tp + fp), recall=tp / max(1, tp + fn),
                f1=2 * tp / max(1, 2 * tp + fp + fn))


def _predicates(text, obj, method, links, *, bound=False, language=None):
    # В опыте с SRL измерялся весь ответ парсера. Для конструкций сравниваем ровно
    # то действие, которое может выбрать классификатор с его словарём и приоритетами.
    if not bound and links is not None and obj in links.objects:
        return links.objects[obj]
    words, starts = core._sentence_tokens(text, work=True)
    actions = core.sentence_actions(words, core.tokens(text), core.stem)
    select = constructions.bind if method in constructions.LOCAL else resolve
    if language is not None:
        sentence = language.analyze(words, starts, actions, core.tokens(text), text=text)
        return {action.position for action in sentence.bindings(obj, obj + 1)}
    else:
        action = select(links, method, words, starts, actions, obj, obj + 1)
    return {action.position} if action else set()


def dictionary_coverage(notes, language=None):
    """Единица счёта — эталонная пара. Наличие действия не гарантирует выбор нужного объекта."""
    counts = {"total": Counter()}
    index = core.action_index(core.stem)
    for _, text, item, role in notes:
        group = counts.setdefault(role or "intent", Counter())
        expected, _ = reference(text, item)
        words, _ = core._sentence_tokens(text, work=True)
        stems = core.tokens(text)
        actions = core.sentence_actions(words, stems, core.stem)
        for preds in expected.objects.values():
            for pos in preds:
                if actions[pos]:
                    status = "eligible"
                elif language and language.candidates(language.resources.read(words[pos]))[1]:
                    status = "additional"
                elif stems[pos] not in index:
                    status = "unknown"
                else:
                    status = "filtered"
                group[status] += 1
                counts["total"][status] += 1
    return counts


def link_metrics(notes, method, parsed, *, bound=False, language=None):
    """Проверяем управление для заданных объектов. Все их альтернативные связи считаются один раз."""
    gold, predicted, nouns, examples = set(), set(), set(), []
    actors, assigned, correct = 0, 0, 0
    for key, text, item, _ in notes:
        expected, nominal = reference(text, item)
        links = parsed.get(text)
        words = core.TOKEN.findall(text)
        for obj, preds in expected.objects.items():
            found = _predicates(text, obj, method, links, bound=bound, language=language)
            gold.update((key, obj, p) for p in preds)
            predicted.update((key, obj, p) for p in found)
            nouns.update((key, obj, p) for p in preds & nominal)
            if found != preds:
                examples.append([key, words[obj], [words[p] for p in sorted(preds)], [words[p] for p in sorted(found)]])
        for pred, expected_actors in expected.actors.items():
            if expected_actors:
                actors += 1
                found = links.actors.get(pred, set()) if links else set()
                assigned += bool(found)
                correct += bool(expected_actors & found)
    actor_stats = None
    if method != "rules" and method not in constructions.LEXICAL:
        actor_stats = dict(correct=correct, assigned=assigned, total=actors)
    return dict(pairs=_metrics(gold, predicted), nouns=[len(nouns & predicted), len(nouns)],
                verbs=[len((gold - nouns) & predicted), len(gold - nouns)],
                actors=actor_stats, disagreements=examples)


def fragment_metrics(rows, notes, *, by_scope=False, language=None):
    scores = {r["id"]: ordinal(r["project"], language=language)[2][:, GROUPS[ACTION]].max(axis=1) for r in rows}
    expected, predicted, intent, errors = set(), set(), {}, []
    scopes = {}
    for key, _, item, role in notes:
        active = bool(scores[key[0]][key[1]] >= MIN_ACTION_GRADE)
        if by_scope:
            scope = scopes.setdefault(role or "intent", {}).setdefault(item["scope"], Counter())
            scope["total"] += 1
            scope["active"] += int(active)
        if role is None:
            intent[str(key)] = [item["scope"], active]
            continue
        if role == "task":
            expected.add(key)
        if active:
            predicted.add(key)
        if (role == "task") != active:
            errors.append([key, role])
    report = dict(task=_metrics(expected, predicted), intent=intent, errors=errors)
    if by_scope:
        report["scopes"] = scopes
    return report


def differences(rows, gold, before, after):
    return [dict(id=rows[i]["id"], code=LABEL_CODES[ACTION][j], added=bool(after[i, j]),
                 correct=bool(gold[i, j] == after[i, j]))
            for i, j in zip(*np.where(before != after))]


def _parse_links(raw, method):
    """Каждый вариант использует только свои источники связей."""
    if method == "rules":
        return {}
    if method in constructions.LEXICAL:
        return dict.fromkeys(raw)
    parsed = {}
    parser = "srl" if method == "srl_fallback" else method
    for text, record in raw.items():
        if "error" in record and (method not in constructions.SYNTAX | {"syntax"} or not record["tokens"]):
            parsed[text] = None
        elif method == "combined_no_srl" or method in constructions.SYNTAX:
            parsed[text] = build_links(dict(record, edges=[]), "combined")
        else:
            parsed[text] = build_links(record, parser)
    return parsed


def compare(rows, notes, raw, groups, *, test_patterns=False, languages=None, audit_factory=None):
    gold = targets(rows)
    columns = GROUPS[ACTION]
    expected, forbidden = gold[:, columns], exclusions(rows)[:, columns]
    variants, predictions = {}, {}
    methods = constructions.VARIANTS if test_patterns else METHODS
    for method in languages or methods:
        language = languages[method] if languages else None
        audit = audit_factory() if audit_factory and language is not None else None
        start = perf_counter()
        parsed = {} if languages else _parse_links(raw, method)
        prepare = perf_counter() - start
        strategy = "combined" if method in {"combined_no_srl", "srl_fallback"} else method
        if languages:
            strategy = "rules"  # Анализатор передаётся явно. Никаких подмен или кеша IsaNLP.
        direct = link_metrics(notes, strategy, parsed, bound=test_patterns, language=language)
        counts = Counter()
        with experiment(strategy, parsed, counts):
            start = perf_counter()
            scores = fixed_scores(rows, True, language=language, audit=audit)
            elapsed = perf_counter() - start
            first_pass = counts.copy()
            fragments_report = fragment_metrics(rows, notes, by_scope=test_patterns or bool(languages), language=language)
        pred = scores[:, columns] >= THRESHOLDS[ACTION]
        predictions[method] = pred
        topics = GROUPS["interests"]
        variants[method] = dict(
            activities=measure(expected, pred),
            interests=measure(gold[:, topics], scores[:, topics] >= THRESHOLDS["interests"]),
            exact=int(np.all(expected == pred, axis=1).sum()), excluded=int((forbidden & pred).sum()),
            changes=differences(rows, expected, predictions["rules"], pred),
            links=direct, fragments=fragments_report, seconds=dict(links=prepare, profiles=elapsed),
        )
        if test_patterns:
            variants[method]["cues"] = first_pass
        if languages:
            variants[method]["coverage"] = dictionary_coverage(notes, language)
            if audit:
                variants[method]["audit"] = audit.report()
    for method, interval in grouped_intervals(expected, predictions, groups, "rules").items():
        variants[method]["delta_f1_ci"] = interval
    for baseline in ("local", "clauses"):
        if baseline not in predictions or "production" not in predictions:
            continue
        paired = {name: predictions[name] for name in (baseline, "production")}
        current = variants["production"]
        current[f"changes_vs_{baseline}"] = differences(rows, expected, paired[baseline], paired["production"])
        current[f"delta_vs_{baseline}_ci"] = grouped_intervals(expected, paired, groups, baseline)["production"]
    return variants


def run(path, *, test_patterns=False):
    rows, groups = sample()
    notes = list(annotations(rows))
    records_by_text = {}
    with path.open(encoding="utf-8") as source:
        for line in source:
            record = json.loads(line)
            if record["text"] in records_by_text:
                raise ValueError("Повтор результата")
            records_by_text[record["text"]] = record
    if list(records_by_text) != inputs(rows):
        raise ValueError("Разбор не соответствует исходным фрагментам")
    errors, timing = Counter(), Counter()
    for data in records_by_text.values():
        if "error" in data:
            errors[data["error"][0]] += 1
        timing.update(data["seconds"])
    # Прогрев индексов словаря и модели не входит во время профилирования.
    core.classify_project(rows[0]["project"])
    report = dict(cards=len(rows), groups=len(set(groups)), annotations=len(notes),
                  inputs=digest(list(records_by_text)), texts=len(records_by_text), errors=errors, seconds=timing)
    if test_patterns:
        report["dictionary"] = dictionary_coverage(notes)
    report["methods"] = compare(rows, notes, records_by_text, groups, test_patterns=test_patterns)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--export", type=Path, help="Сохранить только уникальные тексты для локального клиента")
    mode.add_argument("--parsed", type=Path, help="Прочитать JSONL, полученный в framebank_client.py")
    parser.add_argument("--constructions", action="store_true", help="Сравнить конструкции и локальный синтаксис без SRL")
    args = parser.parse_args()
    if args.export and args.constructions:
        parser.error("--constructions применяется только с --parsed")
    if args.export:
        rows, _ = sample()
        with args.export.open("x", encoding="utf-8") as stream:
            json.dump(inputs(rows), stream, ensure_ascii=False)
    else:
        print(json.dumps(run(args.parsed, test_patterns=args.constructions), ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
