"""Повторяемое сравнение библиотек на тех же карточках без сети, Docker и кеша SRL."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter

from studportrait_classifier import core
from studportrait_classifier.language_index import default_analyzer
from studportrait_classifier.russian import RussianAnalyzer, RussianResources
from studportrait_classifier.senses import neighbors
from .corpus import DATA, GROUPS, THRESHOLDS, fragments, read, records, targets
from .evaluation import exclusions, measure
from .framebank import annotations, compare, fragment_metrics, link_metrics, sample
from .scoring import fixed_scores
from .signals import ACTION, TOPIC


LONG_FRAGMENT_TOKENS = 25


class Audit:
    def __init__(self):
        self.hits = Counter()
        self.cards = defaultdict(set)

    def __call__(self, card, decisions):
        for hit in decisions:
            keys = []
            if outcome := hit.get("outcome_rule"):
                keys.append(f"outcome:{outcome}:" + ("accepted" if hit["accepted"] else "rejected"))
            if binding := hit.get("binding"):
                keys.append(f"binding:{binding}")
            if role := hit.get("clause_role"):
                keys.append(f"clause:{role}")
            if source := hit.get("action_source"):
                keys.append(source)
            if frame := hit.get("construction"):
                keys.append(f"{frame[0]}:{frame[1]}")
            if hit.get("quantity"):
                keys.append("yargy:quantity")
            if hit["reason"] == "incompatible_sense":
                keys.append("sense_rejected")
            if group := hit.get("object_group"):
                keys.append(f"object:{group}:" + ("accepted" if hit["accepted"] else "rejected"))
            if hit.get("senses"):
                keys.append("identified_sense")
            for key in keys:
                self.hits[key] += 1
                self.cards[key].add(card)

    def report(self):
        return {key: dict(hits=n, cards=len(self.cards[key])) for key, n in sorted(self.hits.items())}


def examples(rows, resources):
    texts = {r["id"]: list(fragments(r["project"])) for r in rows}
    seen = set()
    for lemma, classes in read(DATA / "senses.json").items():
        for label, marks in classes.items():
            for card, index, pos in marks:
                key = card, index, pos
                text = texts[card][index][1]
                words, _ = core._sentence_tokens(text, work=True)
                tokens = list(map(resources.read, words))
                if key in seen or tokens[pos].lemma != lemma:
                    raise ValueError(f"Проверьте позицию {key} для {lemma}")
                seen.add(key)
                yield key, tokens[pos].key, neighbors(tokens, pos), label


def sense_metrics(items, senses, mode, *, reference_model=None):
    grouped = defaultdict(Counter)
    methods, errors = Counter(), []
    answered, reference = Counter(), Counter()
    for key, term, context, label in items:
        selected, source = senses.select(term, context, mode)
        methods[source] += 1
        if selected is not None:
            common, _ = (reference_model or senses).select(term, context, "frequent")
            answered["total"] += 1
            answered["correct"] += int(selected in label.split("|"))
            reference["correct"] += int(common in label.split("|"))
        counts = grouped[term[0], label]
        counts["total"] += 1
        counts["correct"] += int(selected in label.split("|"))
        if selected is not None and selected not in label.split("|"):
            errors.append([key, term[0], label, selected])
    total = sum(grouped.values(), Counter())
    varied = Counter(lemma for lemma, _ in grouped)
    contrast = [c for (lemma, _), c in grouped.items() if varied[lemma] > 1]
    return dict(correct=total["correct"], total=total["total"], sources=methods, answered=answered,
                frequent_on_answered=reference["correct"],
                varied=sum(contrast, Counter()),
                macro_recall=sum(c["correct"] / c["total"] for c in contrast) / len(contrast),
                classes={f"{word}:{label}": c for (word, label), c in grouped.items()}, errors=errors)


def bundled_analyzers():
    language = default_analyzer()
    return {
        "index_only": replace(language, patterns=False, clauses=False, outcomes=False),
        "local": replace(language, clauses=False, outcomes=False),
        "clauses": replace(language, outcomes=False),
        "without_senses": replace(language, sense=None),
        "production": language,
    }


def analyzers(resources):
    def build(expansion="wordnet", grammar="all", sense=None, cautious=False):
        return RussianAnalyzer(resources, expansion, grammar, sense, cautious)

    return {
        "rules": None,
        "morphology": build("morphology", "off"),
        "broad": build("broad", "off"),
        "wordnet": build(grammar="off"),
        "similar": build("similar", "off"),
        "constructicon": build("none", "constructicon"),
        "project": build("none", "project"),
        "grammar": build("none"),
        "combined": build(),
        "frequent": build(sense="frequent"),
        "tfidf": build(sense="tfidf"),
        "vectors": build(sense="vectors"),
        "cautious": build(cautious=True),
        "agreement": build(sense="consensus", cautious=True),
        **bundled_analyzers(),
    }


def _regression_metrics(truth, forbidden, predictions, indices):
    """Для сравнения с остатком берём те же прогнозы, без повторного разбора карточек."""
    result = {}
    for mode, scores in predictions.items():
        metrics = {}
        for field in (ACTION, TOPIC):
            columns = GROUPS[field]
            actual = scores[indices][:, columns] >= THRESHOLDS[field]
            expected = truth[indices][:, columns]
            metrics[field] = measure(expected, actual)
            if field == ACTION:
                metrics.update(exact=int((actual == expected).all(axis=1).sum()),
                               excluded=int((actual & forbidden[indices][:, columns]).sum()))
        result[mode] = metrics
    return dict(cards=len(indices), forbidden=int(forbidden[indices][:, GROUPS[ACTION]].sum()), methods=result)


def regression(rows, sample_ids, languages):
    truth, forbidden = targets(rows), exclusions(rows)
    modes = ("rules", "local", "clauses", "production")
    predictions = {name: fixed_scores(rows, True, language=languages[name]) for name in modes}
    remaining = [i for i, row in enumerate(rows) if row["id"] not in sample_ids]
    return dict(remaining=_regression_metrics(truth, forbidden, predictions, remaining),
                corpus=_regression_metrics(truth, forbidden, predictions, list(range(len(rows)))))


def check_bundled():
    rows, groups = sample()
    notes = list(annotations(rows))
    languages = {"rules": None, **bundled_analyzers()}
    methods = compare(rows, notes, {}, groups, languages=languages, audit_factory=Audit)
    long_notes = [note for note in notes if len(core.TOKEN.findall(note[1])) >= LONG_FRAGMENT_TOKENS]
    for name in ("local", "clauses", "production"):
        language = languages[name]
        methods[name]["long"] = dict(
            min_tokens=LONG_FRAGMENT_TOKENS, fragments=len(long_notes),
            links=link_metrics(long_notes, "rules", {}, language=language),
            roles=fragment_metrics(rows, long_notes, by_scope=True, language=language),
        )
    ids = {row["id"] for row in rows}
    return dict(classifier=core.CLASSIFIER_VERSION, cards=len(rows), groups=len(set(groups)), methods=methods,
                **regression(records(), ids, languages))


def run(directory):
    start = perf_counter()
    resources = RussianResources(directory, with_vectors=True)
    prepare = perf_counter() - start
    rows, groups = sample()
    notes = list(annotations(rows))
    probes = list(examples(rows, resources))
    model = resources.senses
    grammar = resources.grammar
    data = dict(
        versions={lib: version(lib) for lib in ("ruwordnet", "pymorphy3", "pymorphy3-dicts-ru", "yargy", "scikit-learn")},
        seeds=len(resources.seeds), synonyms=len(resources.synonyms), neighbors=len(resources.similar),
        grammar=len(grammar.rules), constructions=len({n for rules in grammar.rules.values() for _, n in rules}),
        contexts=sum(sum(c.values()) for c in model.counts.values()), ambiguous=len(model.indices),
        vectors=model.vectors.shape, load_seconds=prepare,
    )
    senses = {mode: sense_metrics(probes, model, mode) for mode in ("frequent", "tfidf", "vectors", "consensus")}
    senses["production"] = sense_metrics(probes, default_analyzer().resources.senses, "consensus", reference_model=model)
    core.classify_project(rows[0]["project"])
    methods = compare(rows, notes, {}, groups, languages=analyzers(resources), audit_factory=Audit)
    return dict(resources=data, cards=len(rows), groups=len(set(groups)), annotations=len(notes),
                sense_cards=len({item[0][0] for item in probes}), senses=senses, methods=methods)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resources", type=Path, help="Для сравнения с полными моделями укажите каталог исходных ресурсов")
    resources = parser.parse_args().resources
    report = run(resources) if resources else check_bundled()
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
