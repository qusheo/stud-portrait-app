"""Семантические профили, отдельные гипотезы и изоляция обучающих пар."""
import numpy as np

from studportrait_classifier.validation.corpus import CODES, GROUPS, LABEL_CODES
from studportrait_classifier.validation.neural import (
    PROFILES, VERIFY_COUNT, contrastive_pairs, hypotheses, profile_phrases, similarities,
)
from studportrait_classifier.activity import SOFTWARE
from studportrait_classifier.validation.signals import ACTION, INDEX


def test_each_code_has_a_distinct_profile_and_counterexamples():
    for kind, codes in LABEL_CODES.items():
        assert sorted(PROFILES[kind]) == codes
        for profile in PROFILES[kind].values():
            assert profile["description"]
            positives = set(profile["positive_examples"])
            negatives = set(profile["negative_examples"])
            assert positives and negatives and not positives & negatives


def test_profile_margin_respects_negative_examples():
    phrases = profile_phrases()
    column = INDEX[ACTION, SOFTWARE]
    affirmative, counterexample = phrases[column][1], phrases[column][-1]
    vectors = {text: np.array([0., 0.]) for row in phrases for text in row}
    vectors[affirmative] = np.array([1., 0.])
    vectors[counterexample] = np.array([0., 1.])
    sims = similarities([affirmative, counterexample], vectors)
    np.testing.assert_array_equal(sims["margin"][:, column], [1., -1.])


def test_hypotheses_use_each_candidates_best_fragment():
    rows = [{"project": {"title": "Проект", "description": "Сделать сайт."}},
            {"project": {"title": "Другой проект"}}]
    scores = np.zeros((3, len(CODES)))
    col = INDEX[ACTION, SOFTWARE]
    scores[1, col] = 1
    pairs = list(hypotheses(rows, scores))
    assert len(pairs) == len(rows) * len(GROUPS) * VERIFY_COUNT
    assert len(set((i, j) for i, j, _, _ in pairs)) == len(pairs)
    assert any(i == 0 and j == col and text == "Сделать сайт." for i, j, text, _ in pairs)
    for i, j, text, claim in pairs:
        assert claim.startswith("Задача студента" if CODES[j][0] == ACTION else "Тема проекта")
        assert (i == 1) == (text == "Другой проект")


def test_contrastive_sampling_uses_only_training_labels():
    labels = np.array([[1, 0], [1, 0], [0, 1], [1, 1], [0, 1]], dtype=bool)
    train = np.array([0, 1, 2])
    pairs = contrastive_pairs(train, labels)
    assert sorted(pairs) == [(0, 1, 1), (0, 2, 0), (1, 2, 0)]
    labels[3:] = False
    assert pairs == contrastive_pairs(train, labels)
