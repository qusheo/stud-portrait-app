"""Вид работы, состав результата и назначение продукта в свободной формулировке."""
from dataclasses import replace

import pytest

from studportrait_classifier import classify_free_topic, classify_project
from studportrait_classifier.language_index import default_analyzer


def test_inflected_names_share_an_action_and_keep_matched_words():
    text = "Подготовить несколько карточек для соцсетей и набор иллюстраций."
    profile = classify_project({"description": text}, diagnostics=True)
    assert profile["activity_labels"] == ["Графический дизайн"]
    assert set(profile["product_labels"]) == {"Карточки для соцсетей", "Иллюстрации"}
    assert {"карточек для соцсетей", "набор иллюстраций"} <= set(profile["matched_phrases"])
    names = [h for h in profile["diagnostics"] if h.get("outcome_rule") == "output_name" and h["accepted"]]
    assert len(names) == 2
    assert all(h["signal_class"] == 2 for h in names)


@pytest.mark.parametrize("text,product", [
    ("Разработать набор раскрасок для дошкольников.", "Иллюстрации"),
    ("Подготовить эскизный проект экспозиции.", "Эскиз"),
])
def test_named_outputs_map_to_existing_classes(text, product):
    profile = classify_free_topic(title=text)["profile"]
    assert profile["activity_labels"] == ["Графический дизайн"]
    assert profile["product_labels"] == [product]


@pytest.mark.parametrize("text", [
    "Студентам предстоит протестировать прототип на целевой аудитории.",
    "Провести тестирование макета на фокус-группе.",
    "Протестировать мобильное приложение с группой потенциальных пользователей и собрать замечания.",
])
def test_testing_with_participants_is_a_study(text):
    profile = classify_project({"description": text})
    assert profile["activity_labels"] == ["Исследование"]
    assert not profile["product_labels"]


@pytest.mark.parametrize("text", [
    "Тестирование материалов на фокус-группе не предусмотрено. Подготовить видеоролик.",
    "Партнёр протестирует материалы на фокус-группе, а студенты разработают сайт.",
    "Подготовить план тестирования приложения с участием группы потенциальных пользователей.",
    "Создать программу тренинга по тому, как тестировать макеты на фокус-группе.",
    "Разработать и протестировать веб-приложение на устройствах для целевой аудитории.",
    "В этом году партнёр уже протестировал макет на фокус-группе.",
])
def test_testing_requires_an_assignment_and_people_taking_part(text):
    assert "research_methods" not in classify_project({"description": text})["activities"]


def test_analysis_uses_the_next_sentence_and_keeps_evidence():
    project = {"description": "Подготовить аналитический отчёт. В нём будет не менее двух диаграмм."}
    profile = classify_project(project, diagnostics=True)
    assert set(profile["activity_labels"]) == {"Исследование", "Анализ данных"}
    assert profile["product_labels"] == ["Аналитический отчёт"]
    assert "диаграмм" in profile["matched_phrases"]
    evidence = next(h for h in profile["diagnostics"] if h.get("outcome_rule") == "report_data")
    assert evidence["signal_class"] == 2 and evidence["supporting_text"] == "диаграмм"
    previous = classify_project(project, language=replace(default_analyzer(), outcomes=False))
    assert "data_analysis" not in previous["activities"]


@pytest.mark.parametrize("project", [
    {"description": "Подготовить аналитический отчёт без статистики."},
    {"description": "Подготовить аналитический отчёт. В нём не должно быть статистики."},
    {"description": "Подготовить аналитический отчёт. В нём будут рекомендации по сбору статистики."},
    {"description": "Подготовить аналитический отчёт, для которого фонд предоставит статистику."},
    {"description": "Подготовить аналитический отчёт. Встреча состоится в мае. В нём будут графики."},
    {"description": "Подготовить аналитический отчёт или памятку со статистикой."},
    {"description": "Подготовить аналитический отчёт.", "desired_product": "Статистика посещений."},
])
def test_report_needs_affirmative_details_in_the_same_task(project):
    profile = classify_project(project)
    assert "Аналитический отчёт" in profile["product_labels"]
    assert "data_analysis" not in profile["activities"]


def test_secondary_analysis_keeps_the_output_without_inventing_a_study():
    project = {"description": "Составить аналитическую записку на основе анализа данных партнёра и открытых источников."}
    profile = classify_project(project)
    assert profile["activity_labels"] == ["Анализ данных"]
    assert profile["product_labels"] == ["Аналитическая записка"]


@pytest.mark.parametrize("text,activity,product", [
    ("Подготовить памятку на основе аналитического отчёта и результатов опроса.", "Подготовка материалов", "Материалы"),
    ("Использовать готовый аналитический отчёт о работе фонда, чтобы разработать сайт.", "Разработка ПО", "Веб-приложение"),
    ("Разработать сайт, чтобы проводить опросы жителей.", "Разработка ПО", "Веб-приложение"),
    ("Создать модуль, который сравнивает результаты и автоматически рассчитывает показатели.", "Разработка ПО", "Модуль"),
    ("Не нужно разрабатывать серию раскрасок. Создать веб-приложение.", "Разработка ПО", "Веб-приложение"),
])
def test_source_purpose_and_automated_function_are_not_separate_tasks(text, activity, product):
    profile = classify_project({"description": text})
    assert profile["activity_labels"] == [activity]
    assert profile["product_labels"] == [product]


def test_comparison_takes_the_direct_object():
    assert "data_analysis" in classify_project({"description": "Сравнить полученные ответы двух групп."})["activities"]
    assert "data_analysis" not in classify_project({"description": "Сопоставить воспоминания и архивные данные."})["activities"]


@pytest.mark.parametrize("text,expected", [
    ("Подготовить памятку о профилактике заболеваний для родителей.", True),
    ("Выступить перед школьниками с лекцией о профилактике курения.", True),
    ("Создать календарь профилактических прививок для родителей.", True),
    ("Использовать готовую памятку о профилактике заболеваний во время опроса родителей.", False),
    ("Подготовить презентацию для больницы и разработать сайт о профилактике заболеваний.", False),
    ("Врач проведёт лекцию о профилактике инфекций, а студентам поручено снять интервью.", False),
    ("Разработать приложение для анализа данных по профилактике заболеваний.", False),
])
def test_health_education_requires_the_teams_own_message(text, expected):
    profile = classify_project({"description": text})
    assert ("health_education" in profile["activities"]) is expected


def test_materials_can_be_a_lesson_component_or_a_separate_assignment():
    kit = classify_project({"description": "Разработать комплект методических материалов для курса и провести занятие."})
    assert kit["activity_labels"] == ["Обучение"]
    assert kit["product_labels"] == ["Материалы"]
    separate = classify_project({"description": "Провести занятие и отдельно подготовить комплект методических материалов для партнёров."})
    assert set(separate["activity_labels"]) == {"Обучение", "Подготовка материалов"}
    assert separate["product_labels"] == kit["product_labels"]


@pytest.mark.parametrize("description,study", [
    ("Подготовить аналитическую записку для заказчика.", False),
    ("Провести исследование. Подготовить аналитическую записку для заказчика.", True),
    ("Подготовить вторую аналитическую записку для заказчика.", True),
])
def test_specific_result_resolves_a_repeated_name_but_keeps_separate_work(description, study):
    profile = classify_project({
        "description": description,
        "desired_product": "Аналитическая записка на основе анализа данных партнёра.",
    })
    assert "data_analysis" in profile["activities"]
    assert ("research_methods" in profile["activities"]) is study
    assert profile["product_labels"] == ["Аналитическая записка"]


def test_labeled_application_features_end_at_a_new_assignment():
    profile = classify_project({"desired_product": (
        "Веб-приложение. Что позволяет приложение\n"
        "Связь: отправка сообщений; доступна и без сети.\n"
        "Помощь: справочник по стипендиям.\n"
        "Студентам поручено снять видеоролик."
    )}, diagnostics=True)
    assert set(profile["activity_labels"]) == {"Разработка ПО", "Создание видео"}
    assert set(profile["product_labels"]) == {"Веб-приложение", "Видеоролик"}
    assert any(h["phrase"] == "справочник" and h["reason"] == "automated_function" for h in profile["diagnostics"])


@pytest.mark.parametrize("field,text,video", [
    ("desired_product", "Контент для занятия: карточки, короткие видео и плакаты.", True),
    ("desired_product", "Примеры готового контента: карточки, короткие видео и плакаты.", False),
    ("desired_product", "Контент по выбору: ссылки на готовые видео и статьи.", False),
    ("description", "Контент для занятия: карточки, короткие видео и плакаты.", False),
])
def test_ordered_media_list_is_distinct_from_examples_and_sources(field, text, video):
    profile = classify_project({field: text})
    assert ("video_production" in profile["activities"]) is video
    assert ("Видеоролик" in profile["product_labels"]) is video


@pytest.mark.parametrize("text", [
    "На основе данных заказчика команда подготовит несколько публикаций для социальных сетей.",
    "На основе полученных данных будут подготовлены публикации для социальных сетей.",
    "На основе этого команда подготовит комплект материалов: несколько публикаций для социальных сетей и афишу.",
])
def test_new_predicate_ends_the_source_before_the_deliverable(text):
    profile = classify_project({"description": text})
    assert "Публикации" in profile["product_labels"]
    assert "content_creation" in profile["activities"]
