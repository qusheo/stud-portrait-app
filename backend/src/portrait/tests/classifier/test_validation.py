"""Проверка версий разметки, разбиения и воспроизводимости действующих весов."""
from collections import Counter

import numpy as np
import pytest

from studportrait_classifier.topic_model import WEIGHTS_FILE
from studportrait_classifier.validation.corpus import (
    ARCHIVE, DATA, GROUPS, LABEL_CODES, THRESHOLDS, apply_review, digest, fragments, groups_for, read, records, splits, targets,
)
from studportrait_classifier.validation.evaluation import exclusions
from studportrait_classifier.validation.scoring import fixed_scores
from studportrait_classifier.validation.statistical import COLUMNS, fit_heads, training_matrix


@pytest.fixture(scope="module")
def rows():
    return records()


def test_original_gold_can_be_reconstructed():
    dataset = read(DATA / "archive.json")
    by_id = {r["id"]: r for r in dataset["labels"]}
    for change in dataset["annotation_history"]["changes"]:
        row = by_id[change["project_id"]]
        for evidence in [change["evidence"], *change.get("additional_evidence", [])]:
            assert evidence["quote"] in row["project"][evidence["field"]]
        for kind in LABEL_CODES:
            assert set(row["gold"][kind]) == set(change["previous_gold"][kind]) | set(change[f"added_{kind}"])
        row["gold"] = change["previous_gold"]
        row["annotation_note"] = change["previous_annotation_note"]
    # Снимок исходных ответов и пояснений до пересмотра, сверенный с отчётом 1.4.
    restored = [(r["id"], sorted(r["gold"]["interests"]), sorted(r["gold"]["activities"]), r["annotation_note"])
                for r in dataset["labels"]]
    assert digest(restored) == "4c87970f523a14d659fcf48db951e6d5aba5df308a492215ebea93b91fd81d92"
    assert "content_creation" in next(r for r in read(DATA / "archive.json")["labels"]
                                      if r["id"] == 2517)["gold"]["activities"]


@pytest.mark.parametrize("name,size", [("moscow", 20), ("control", 6)])
def test_original_source_and_regions(name, size):
    source = {r["id"]: r for r in read(DATA / "sources.json")[name]["records"]}
    rows = read(DATA / f"{name}.json")["labels"]
    assert len(source) == len(rows) == size
    for row in rows:
        record = source[row["id"]]
        assert row["regions"] == record["regions"]
        assert row["url"] == record["url"] == f'https://sl.dobro.ru/catalog/{row["id"]}'
        assert row["provenance"]["scrape_id"] and row["annotation_note"]
        if name == "moscow":
            assert row["regions"] == [{"name": "Москва", "id": 77}]


def test_original_moscow_gold_can_be_reconstructed():
    dataset = read(DATA / "moscow.json")
    by_id = {r["id"]: r for r in dataset["labels"]}
    changes = dataset["annotation_history"]["changes"]
    assert len(changes) == 2
    for change in changes:
        row = by_id[change["project_id"]]
        previous = change["previous_gold"]
        assert set(row["gold"]["interests"]) == set(previous["interests"]) - set(change["removed_interests"])
        assert row["gold"]["activities"] == previous["activities"]
        row["gold"] = previous
        row["annotation_note"] = change["previous_annotation_note"]
    assert digest(dataset["labels"]) == "f8bd48ac6a58459e6f1cacfe0ef381f2fb24c3e5355bdd8ec6394179027ec847"


def test_frozen_corpus_and_separate_review(rows):
    raw = records(original=True)
    assert digest(raw) == "4cc0af3dd61d4da6a7b8cf28d7665704ee921762103b4299554b7f90ce31fbe4"
    assert len(rows) == len({row["id"] for row in rows}) == 272
    assert Counter(row["split"] for row in rows) == {
        "train": 131, "validation": 23, "test": 70, "development": 4, "control": 10, "holdout": 7, ARCHIVE: 27,
    }
    for row in rows:
        for kind, allowed in LABEL_CODES.items():
            assert set(row["gold"][kind]) <= set(allowed)
        assert not set(row.get("excluded_activities", [])) & set(row["gold"]["activities"])
    review = read(DATA / "review.json")
    assert len(review["labels"]) == 53 and len(review["corrections"]) == 36
    original = targets(raw)
    revised = targets(rows)
    assert np.array_equal(original[:, COLUMNS], revised[:, COLUMNS])
    assert np.array_equal(exclusions(raw), exclusions(rows))
    assert [r["project"] for r in raw] == [r["project"] for r in rows]
    assert (revised & ~original).sum() == 15
    assert (original & ~revised).sum() == 46
    assert revised[:, GROUPS["activities"]].sum() == 598
    changes = {r["id"] for r, changed in zip(rows, (original != revised).any(axis=1), strict=True) if changed}
    documented = {d["id"] for stage in ("labels", "corrections") for d in review[stage] if d.get("evidence") and d["reason"]}
    assert len(changes) == 50 and changes <= documented
    assert exclusions(rows).sum() == 73


def test_reject_invalid_annotation():
    row = records(original=True)[0]
    for patch in ({"teaching": 1}, {"unknown": True}, {"evidence": {"field": "title", "quote": "чужая цитата"}}):
        with pytest.raises(ValueError):
            apply_review([row], {"labels": [{"id": row["id"], "reason": "Проверка", **patch}], "corrections": []})


def test_annotations_are_bound_to_fragments(rows):
    roles = read(DATA / "roles.json")
    by_id = {r["id"]: list(fragments(r["project"])) for r in rows}
    assert len(roles) == len({label["text"] for label in roles}) == 379
    for label in roles:
        assert by_id[label["id"]][label["index"]][1] == label["text"]
        assert label["role"] in ("task", "context")


def test_all_groups_are_disjoint_and_each_card_scored_once(rows):
    grouping = groups_for(rows)
    assert len(set(grouping)) == 194
    seen = []
    for train, dev, test in splits(grouping):
        assert len(train) + len(dev) + len(test) == len(rows)
        assert set(grouping[train]).isdisjoint(grouping[dev])
        assert set(grouping[test]).isdisjoint(grouping[np.r_[train, dev]])
        seen.extend(test)
    assert sorted(seen) == list(range(len(rows)))


def test_templates_and_organizers_are_joined_transitively():
    def row(org, title, description="", product=""):
        return {"organization": org, "project": {"title": title, "description": description, "desired_product": product}}

    rows = [row("Центр", "А"), row("ЦЕНТР!", "Б"), row("Фонд", "Б.", "анализ открытых данных о воде"),
            row("Школа", "В", "анализ открытых данных о", "текст инструкции"),
            row("Вуз", "Г", product="текст инструкции"), row("Музей", "Д")]
    groups = groups_for(rows)
    assert len(set(groups[:5])) == 1
    assert groups[0] != groups[-1]


def test_reproduce_shipped_topic_model():
    training = [r for r in records(original=True) if r["split"] == "train"]
    model = read(WEIGHTS_FILE)
    assert digest(training) == model["training_sha256"]
    heads = fit_heads(*training_matrix(training), targets(training)[:, COLUMNS], model["C"])
    assert heads == model["heads"]


def test_topic_model_cannot_assign_work(rows):
    actions, topics = GROUPS["activities"], GROUPS["interests"]
    rules = fixed_scores(rows, False)
    active = fixed_scores(rows, True)
    assert np.array_equal(rules[:, actions], active[:, actions])
    assert np.any(rules[:, topics] != active[:, topics])
    assert not (exclusions(rows)[:, actions] & (active[:, actions] >= THRESHOLDS["activities"])).any()
