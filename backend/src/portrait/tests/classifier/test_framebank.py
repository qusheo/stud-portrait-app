"""Воспроизводимость выборки и изоляция сравнения IsaNLP от приложения."""
from collections import Counter

import numpy as np
import pytest

from studportrait_classifier import core
from studportrait_classifier.validation.corpus import digest, records
from studportrait_classifier.validation.evaluation import grouped_intervals
from studportrait_classifier.validation.framebank import _parse_links, annotations, experiment, inputs, sample
from studportrait_classifier.validation.framebank_links import build_links, reference, resolve


def test_frozen_framebank_sample():
    rows, groups = sample()
    assert len(rows) == len({row["id"] for row in rows}) == 100
    assert len(set(groups)) == 76
    assert digest(rows) == "81685e50202b184ce2ccc139166c6eed33a7bd22e2639bbbdb09d2d3a9711504"
    assert digest(inputs(rows)) == "abd63c1f421b342b2879574cc9da7ec2abb2a6b22434246538d0770083f664c7"
    notes = list(annotations(rows))
    assert len({key for key, *_ in notes}) == 147
    assert Counter(role for *_, role in notes) == {"task": 87, "context": 50, None: 10}
    links = [reference(text, item)[0] for _, text, item, _ in notes]
    assert sum(len(preds) for x in links for preds in x.objects.values()) == 197


def test_remaining_cards_exclude_the_frozen_sample():
    from studportrait_classifier.validation.libraries import check_remaining

    sample_rows, _ = sample()
    remaining = {row["id"] for row in records()} - {row["id"] for row in sample_rows}
    report = check_remaining()
    assert report["cards"] == len(remaining) == 172
    assert report["ids_sha256"] == digest(sorted(remaining))
    assert (report["groups"], report["shared_groups"], report["unshared"]["cards"]) == (133, 15, 129)

    metrics = report["methods"]["production"]["activities"]
    for column, key in enumerate(("tp", "fp", "fn")):
        assert sum(counts[column] for counts in report["per_activity"].values()) == metrics[key]
    assert report["missing_candidate"] + sum(report["rejected_grades"].values()) == metrics["fn"]


def test_semantic_objects_and_actors_are_separate():
    text = "Фонд создал веб-сайт"
    record = {
        "text": text,
        "tokens": [[0, 4, 1, "nsubj", "NOUN", None, "Nom"], [5, 11, -1, "ROOT", "VERB", None, None],
                   [12, 20, 1, "dobj", "NOUN", None, "Acc"]],
        "edges": [[1, 0, "агенс"], [1, 2, "результат"]],
    }
    for method in ("syntax", "srl", "combined"):
        links = build_links(record, method)
        assert links.actors == {1: {0}}
        assert links.objects == {2: {1}, 3: {1}}
    record["edges"] = [[1, 2, "место"]]
    assert not build_links(record, "srl").objects


def test_nominal_predicate_requires_known_action():
    record = {
        "text": "Создание сайта",
        "tokens": [[0, 8, -1, "ROOT", "NOUN", None, "Nom"], [9, 14, 0, "nmod", "NOUN", None, "Gen"]],
        "edges": [],
    }
    assert not build_links(record, "srl").objects
    assert not build_links(record, "syntax").objects
    assert build_links(record, "combined").objects == {1: {0}}
    record["text"] = "Тематика сайта"
    assert not build_links(record, "combined").objects


def test_bad_row_falls_back_to_rules_and_patches_are_local():
    source = {"description": "Сайт требуется наполнить"}
    original = core.classify_project(source)
    before = core.nearest_action, core._sentences, core.assess
    with pytest.raises(RuntimeError):
        with experiment("srl", {source["description"]: None}):
            assert core.classify_project(source) == original
            raise RuntimeError
    assert (core.nearest_action, core._sentences, core.assess) == before


def test_one_predicate_can_cover_several_objects():
    text = "Создать сайт и приложение"
    record = {
        "text": text, "edges": [],
        "tokens": [[0, 7, -1, "ROOT", "VERB", None, None], [8, 12, 0, "dobj", "NOUN", None, "Acc"],
                   [13, 14, 1, "cc", "CCONJ", None, None], [15, 25, 1, "conj", "NOUN", None, "Acc"]],
    }
    links = build_links(record, "syntax")
    assert links.objects == {1: {0}, 3: {0}}
    words, starts = core._sentence_tokens(text, work=True)
    actions = core.sentence_actions(words, core.tokens(text), core.stem)
    assert resolve(links, "syntax", words, starts, actions, 3, 4) == actions[0]


def test_intervals_compare_predictions_by_whole_group():
    y = np.array([[True], [False]])
    predictions = {"rules": y, "other": ~y}
    assert grouped_intervals(y, predictions, [0, 0], "rules") == {"rules": [0., 0.], "other": [-1., -1.]}


def test_semantic_control_drops_roles_but_preserves_syntax():
    text = "Сайт нужно наполнить"
    raw = {text: {
        "text": text, "edges": [[2, 0, "пациенс"]],
        "tokens": [[0, 4, 1, "dobj", "NOUN", None, "Acc"], [5, 10, -1, "ROOT", "ADV", None, None],
                   [11, 20, 1, "nsubj", "VERB", None, None]],
    }}
    assert _parse_links(raw, "combined")[text].objects == {0: {2}}
    assert not _parse_links(raw, "combined_no_srl")[text].objects
    assert _parse_links(raw, "srl_fallback")[text].objects == {0: {2}}
    assert raw[text]["edges"] == [[2, 0, "пациенс"]]


def test_empty_framebank_answer_differs_from_technical_failure():
    text = "Создание сайта"
    words, starts = core._sentence_tokens(text, work=True)
    actions = core.sentence_actions(words, core.tokens(text), core.stem)
    raw = {text: {"text": text, "edges": [], "tokens": []}}
    empty = _parse_links(raw, "srl")[text]
    assert resolve(empty, "srl", words, starts, actions, 1, 2) is None
    assert resolve(empty, "combined", words, starts, actions, 1, 2) == actions[0]
    raw[text]["error"] = ["morphology", "ValueError", "empty"]
    failed = _parse_links(raw, "srl")[text]
    assert resolve(failed, "srl", words, starts, actions, 1, 2) == actions[0]
