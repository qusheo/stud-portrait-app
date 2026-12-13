"""Auditability of reviewed labels and reproducibility of the original evaluation."""
import json

from studportrait_classifier.validation.evaluate_current import (
    VALIDATION_DIRECTORY, evaluate_record, load_records,
)


def test_original_labels_reproduce_saved_comparisons():
    dataset, _ = load_records(original_labels=True)
    saved = json.loads((VALIDATION_DIRECTORY / "benchmark_results_v1_4.json").read_text(encoding="utf-8"))
    for record, item in zip(dataset["labels"], saved["items"], strict=True):
        assert record["id"] == item["id"]
        assert evaluate_record(record)["comparisons"] == item["comparisons"]
        assert record["annotation_note"] == item["annotation_note"]


def test_review_preserves_sources_and_has_verbatim_evidence():
    original, _ = load_records(original_labels=True)
    reviewed, _ = load_records()
    assert [r["project"] for r in original["labels"]] == [r["project"] for r in reviewed["labels"]]
    records = {r["id"]: r for r in reviewed["labels"]}
    for change in reviewed["annotation_history"]["changes"]:
        record = records[change["project_id"]]
        for evidence in [change["evidence"], *change.get("additional_evidence", [])]:
            assert evidence["quote"] in record["project"][evidence["field"]]
        for kind in ("interests", "activities"):
            assert set(record["gold"][kind]) == set(change["previous_gold"][kind]) | set(change[f"added_{kind}"])


def test_review_adds_missed_label_without_changing_prediction():
    dataset, _ = load_records()
    record = next(r for r in dataset["labels"] if r["id"] == 2517)
    # The correction must reveal this classifier miss, not silently follow its predictions.
    assert "content_creation" in evaluate_record(record)["comparisons"]["activities"]["fn"]
