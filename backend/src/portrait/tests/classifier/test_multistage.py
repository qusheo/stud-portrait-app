"""Эксперименты с классами свидетельств и порогами, без скачивания моделей."""
import numpy as np
import pytest

from studportrait_classifier.activity import CONTENT, SOFTWARE, TEACHING
from studportrait_classifier.validation.__main__ import explain, simplified
from studportrait_classifier.validation.corpus import CODES, GROUPS
from studportrait_classifier.validation.evaluation import (
    REFIT, calibration, choose_threshold, counts, fold_thresholds, measure, paired_intervals,
)
from studportrait_classifier.validation.scoring import empirical, fused, normalized, ranks
from studportrait_classifier.validation.signals import ABSENT, ACTION, INDEX, ordinal


def actions(text):
    return {k: v["class"] for k, v in explain({"title": text})["candidates"][ACTION].items()}


@pytest.mark.parametrize("text,grade", [
    ("Разработка веб-приложения", 3),
    ("Программный модуль", 3),
    ("Реализация функционала", 2),
    ("Цифровая платформа", 1),
    ("Информация на сайте", 0),
    ("Платформа", 0),
    ("При возможности разработать сайт", -1),
    ("Использование готового приложения", -2),
    ("Разработка сайта не предусматривается", -3),
    ("Проект не предполагает разработку сайта", -3),
    ("Проект не предсматривает разработку сайта", -3),
    ("Проект обойдётся без разработки сайта", -3),
    ("Разработка сайта без программирования", -3),
    ("Не разрабатывать сайт", -3),
    ("Не надо создавать сайт", -3),
    ("Не требуется разрабатывать сайт", -3),
    ("Обучить работе с готовой программой", -2),
    ("Без наставника разработать сайт", 3),
    ("Доработать существующий сайт", 3),
    ("Изменить существующее приложение", 3),
    ("Сдать готовый сайт", 3),
    ("Провести занятие по разработке сайтов", -2),
    ("Разработать приложение к приказу", -2),
    ("Создать макет чат-бота", -2),
    ("Использовать готовое приложение. Доработать сайт", 3),
])
def test_local_role_and_polarity(text, grade):
    assert actions(text)[SOFTWARE] == grade


@pytest.mark.parametrize("verb,expected", [
    ("Разработать", SOFTWARE), ("Наполнить", CONTENT), ("Продвигать", "marketing_pr"),
    ("Проанализировать", "data_analysis"), ("Использовать", None),
])
def test_same_object_different_task(verb, expected):
    grades = actions(verb + " сайт")
    assert {k for k, v in grades.items() if v > 0} == ({expected} if expected else set())
    if expected != SOFTWARE:
        assert grades[SOFTWARE] < 0


def test_separate_subject_and_action():
    response = explain({"title": "Разработать сайт для размещения волонтёрских заказов"})
    assert SOFTWARE in response["products"]
    assert "community_initiatives" in response["product_topics"]
    assert response["candidates"][ACTION] == {SOFTWARE: {"class": 3, "score": 1.0, "accepted": True}}
    assert response["candidates"]["interests"]["community_initiatives"]["score"] >= .5
    assert actions("Создать сайт для проведения опросов").get("research_methods", 0) <= 0
    assert actions("Создать сайт для проведения опросов и провести опрос")["research_methods"] == 3


def test_negation_does_not_cross_a_task_boundary():
    negative = actions("Проект не предусматривает разработку сайта, студенты должны наполнить сайт текстами")
    assert negative[SOFTWARE] < 0 and negative[CONTENT] == 3
    positive = actions("Не только разработать сайт, но и наполнить его материалами")
    assert positive[SOFTWARE] == positive[CONTENT] == 3


@pytest.mark.parametrize("text", ["Подготовить мастер-класс", "Подготовить курс", "Подготовка занятия",
                                   "Подготовить урок и презентацию к нему", "Подготовить слайды и провести занятие"])
def test_course_materials_are_a_component(text):
    grades = actions(text)
    assert grades[TEACHING] >= 2
    assert grades.get(CONTENT, 0) <= 0


def test_distinct_outputs_and_actor():
    handed = actions("Передать слайды учителю для проведения занятий")
    assert handed[CONTENT] >= 2 and handed[TEACHING] < 0
    separate = actions("Провести занятие и отдельно опубликовать пособие")
    assert separate[CONTENT] == separate[TEACHING] == 3
    production = actions("Составить сценарий фильма и снять фильм")
    assert production[CONTENT] < 0 and production["video_production"] == 3


@pytest.mark.parametrize("text,expected", [
    ("Обучить студентов работе с готовым приложением", {TEACHING}),
    ("Написать инструкцию по работе с готовой программой", {CONTENT}),
    ("Провести занятия. Подготовить раздаточные материалы к ним", {TEACHING}),
    ("Разработать программу занятий. Подготовить презентацию для другого заказчика", {TEACHING, CONTENT}),
    ("Подготовить памятку о кибербезопасности", {CONTENT}),
    ("Провести занятие по разработке сайтов и создать сайт", {TEACHING, SOFTWARE}),
    ("Подготовить тексты для публикации на сайте", {CONTENT}),
    ("Создать контент-план для сообщества", {"social_media_management"}),
])
def test_actual_work_with_free_text(text, expected):
    result = explain({"title": text})["candidates"][ACTION]
    assert {k for k, item in result.items() if item["accepted"]} == expected


def test_lesson_handouts_in_the_product_field():
    project = {"tasks": "Подготовить мастер-класс", "desired_product": "Презентация и раздаточные материалы"}
    actions = explain(project)["candidates"][ACTION]
    assert actions[TEACHING]["accepted"] and actions[CONTENT]["class"] == -1
    project["desired_product"] = "Отдельная презентация для родителей"
    assert explain(project)["candidates"][ACTION][CONTENT]["accepted"]


def test_local_grouping_only_uses_the_current_fragment():
    related = {"tasks": "Подготовить слайды и провести занятие"}
    independent = {"tasks": "Провести занятие. Подготовить презентацию"}
    col = INDEX[ACTION, CONTENT]
    assert ordinal(related, linked=True)[0][col] == -1
    assert ordinal(related, merge=False)[0][col] == 3
    assert ordinal(independent, linked=True)[0][col] == 3
    assert ordinal(independent, linked=False)[0][col] == -1


def test_reordering_preserves_all_project_fields():
    project = {"title": "Проект", "categories": ["Экология"], "desired_product": "Плакат", "goal": "Просвещение"}
    assert simplified(project, "reordered") == project
    assert simplified(project, "without_product") == {
        "title": project["title"], "categories": project["categories"], "goal": project["goal"],
    }


def test_repeated_text_and_roles_in_free_topic():
    project = {"title": "Проект", "description": "Реализация функционала", "desired_product": "Разработать сайт"}
    assert explain(simplified(project, "free_topic"))["candidates"][ACTION][SOFTWARE]["class"] == 3
    assert explain({"goal": "Разработать сайт"})["candidates"][ACTION][SOFTWARE]["class"] == 3
    assert explain({"tasks": "Наполнить сайт"})["candidates"][ACTION][CONTENT]["class"] == 3
    assert explain({"target_audience": "Разработать сайт"})["candidates"][ACTION][SOFTWARE]["class"] < 0
    i = INDEX[ACTION, SOFTWARE]
    primary, repeated, _ = ordinal({"description": "Программный модуль. Программный модуль."})
    assert primary[i] == repeated[i] == 3


def test_normalization_and_missing_evidence_are_distinct():
    assert np.all(ordinal({})[0] == ABSENT)
    np.testing.assert_allclose(normalized(np.array([ABSENT, -3, 0, 1, 2, 3])), [0, 0, 0, 1/3, 2/3, 1])
    assert explain({})["candidates"] == {"activities": {}, "interests": {}}
    assert fused(np.array([ABSENT, -2, 2, 3]), np.array([3, 3, 2, 3])).tolist() == [2, -2, 3, 3]


@pytest.mark.parametrize("text,grade,accepted", [
    ("Цифровая платформа", 1, False), ("Реализация функционала", 2, True), ("Программный модуль", 3, True),
])
def test_fraction_and_cutoff(text, grade, accepted):
    decision = explain({"title": text})["candidates"][ACTION][SOFTWARE]
    assert decision == {"class": grade, "score": grade / 3, "accepted": accepted}


def test_train_only_calibration_and_quantiles():
    matrix = np.full((6, len(CODES)), ABSENT, dtype=np.int8)
    col = GROUPS[ACTION][0]
    matrix[:, col] = [-3, 1, 2, 3, 1, ABSENT]
    gold = np.zeros_like(matrix, dtype=bool)
    gold[[1, 3], col] = True
    train = np.arange(4)
    calibrated = empirical(matrix, gold, train)
    assert np.all(np.diff(calibrated[:4, col]) >= 0)
    assert calibrated[1, col] == calibrated[2, col] == .5
    assert calibrated[5, col] == 0
    gold[4:] = True
    assert np.array_equal(empirical(matrix, gold, train), calibrated)
    changed = matrix.copy()
    changed[:, col] = 2
    assert np.all(empirical(matrix, gold, train, apply_to=changed)[:, col] == calibrated[2, col])
    orig = ranks(matrix, train)
    matrix[-1] = 100
    assert np.array_equal(ranks(matrix, train)[:-1], orig[:-1])


def test_threshold_objective_and_metrics():
    gold = np.array([[True, True], [False, False]])
    scores = np.array([[.9, .3], [.35, .4]])
    _, conservative = choose_threshold(gold, scores, .5)
    _, broad = choose_threshold(gold, scores, 2)
    assert conservative == .9 and broad == .3
    assert counts(gold, scores >= conservative) == (1, 0, 1)
    assert measure(gold, scores >= broad)["f1"] == pytest.approx(2 / 3)
    assert calibration(gold, gold.astype(float)) == {"brier": 0, "ece": 0}


def test_threshold_and_model_choice_are_blind_to_outer_answers():
    dev = np.arange(10)
    gold = np.zeros((12, len(CODES)), dtype=bool)
    gold[:8, 0] = True
    scores = np.where(gold, .8, .2)

    def choose():
        best = {k: (-1, "") for k in GROUPS}
        return dict(fold_thresholds("ordinal/frequency", scores, gold, dev, best)), best

    original, choice = choose()
    gold[10:] = True
    scores[10:] = 1
    repeated, new_choice = choose()
    assert choice == new_choice
    assert all(np.array_equal(original[k], repeated[k]) for k in original)
    rare = GROUPS[ACTION][0]
    assert original["ordinal/frequency/per-label"][rare] == original["ordinal/frequency"][rare]


def test_paired_bootstrap_keeps_identical_predictions_together():
    rows = [{"organization": str(i), "project": {"title": str(i)}} for i in range(3)]
    gold = np.ones((len(rows), len(CODES)), dtype=bool)
    predictions = {REFIT: gold, "same": gold.copy(), "none": ~gold}
    for result in paired_intervals(rows, gold, predictions).values():
        assert result["same"] == [0, 0]
        assert result["none"] == [-1, -1]
