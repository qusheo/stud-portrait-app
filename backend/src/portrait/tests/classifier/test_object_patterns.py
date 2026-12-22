"""Проверка рабочего разбора через публичные точки входа без исходных словарей и корпусов."""
import json

import pytest
from django.core.cache import cache
from django.test import override_settings

from studportrait_classifier import classify_project
from studportrait_classifier.core import CLASSIFIER_VERSION
from studportrait_classifier.django_adapter import classify_project_cached, project_cache_key
from studportrait_classifier.language_index import default_analyzer
from studportrait_classifier.lexicon import ACTION_WORDS, ACTIVITY_NAMES, OBJECT_PATTERNS, PRODUCT_PHRASES
from studportrait_classifier.unified import classify_free_topic, classify_passport_upload

SOFTWARE = "software_development"
ALGORITHM = "Создание особенного алгоритма для машин на базе самоуправления"


def test_public_api_uses_context_and_preserves_input_phrase():
    project = {"description": ALGORITHM}
    result = classify_project(project, diagnostics=True)
    assert SOFTWARE not in classify_project(project, language=None)["activities"]
    assert result["activities"] == {SOFTWARE: 0.667}
    assert result["product_labels"] == ["Программа"]
    assert result["activity_labels"] == ["Разработка ПО"]
    assert ALGORITHM.lower() in result["matched_phrases"]
    assert "компьютерная программа" not in result["matched_phrases"]
    assert result["evidence"]["product:software_development"][0]["phrase"] == ALGORITHM.lower()
    hit = next(d for d in result["diagnostics"] if d.get("object_group") == "software_object")
    assert hit["action_word"] == "создание" and hit["signal_class"] == 2
    assert ("машин", "device", "154-N") in hit["concepts"]
    assert json.dumps(result, ensure_ascii=False)
    assert CLASSIFIER_VERSION in project_cache_key(project)
    assert classify_free_topic(title=ALGORITHM)["profile"]["activities"] == result["activities"]


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
def test_passport_and_cached_card_use_the_same_analyzer():
    project = {"id": 1, "title": "Автономное движение", "goal": ALGORITHM}
    profile = classify_project_cached(project)
    assert cache.get(project_cache_key(project)) == profile
    content = f"Название проекта: {project['title']}\nЦель проекта: {ALGORITHM}\n"
    passport = classify_passport_upload(content.encode(), "passport.txt")["profile"]
    assert profile["activities"] == passport["activities"] == {SOFTWARE: 0.667}
    assert profile["product_labels"] == passport["product_labels"] == ["Программа"]


@pytest.mark.parametrize("text", [
    "Разработать алгоритм автономного управления автомобилем",
    "Алгоритм управления дроном предстоит разработать",
    "Алгоритм для самоуправляемых автомобилей должен быть реализован",
    "Для управления дроном нужно разработать алгоритм",
    "Планируется создание алгоритма управления беспилотным транспортом",
    "Создать алгоритм сортировки числовых данных",
    "Реализовать алгоритм распознавания изображений",
    "Спроектировать систему управления дронами",
    "Разработать алгоритм для мобильного приложения",
    "Доработка существующего алгоритма управления беспилотником",
    "Команда проекта разработает вычислительный алгоритм",
    "Алгоритм для машин на базе самоуправления необходимо разработать",
])
def test_implicit_software(text):
    result = classify_project({"description": text})
    assert set(result["activities"]) == {SOFTWARE}
    assert result["product_labels"] == ["Программа"]


@pytest.mark.parametrize("text", [
    "Создать алгоритм действий сотрудников",
    "Составить алгоритм поведения водителя беспилотного автомобиля",
    "Составить памятку по работе с программным алгоритмом",
    "Разработать алгоритм действий сотрудников при управлении машиной",
    "Разработать алгоритм сбора заявок в орган местного самоуправления",
    "Разработать программу школы компьютерной грамотности для пожилых людей",
    "Разработать алгоритм сортировки отходов",
    "Разработать новый алгоритм",
    "Создать алгоритм для машины",
    "Использовать готовый алгоритм управления беспилотником",
    "Изучить алгоритм распознавания изображений",
    "Разработка алгоритма управления дроном не предусматривается",
    "Проект не предусматривает разработки алгоритма управления автомобилем",
    "Без разработки алгоритма управления автомобилем",
    "Создать алгоритм управления беспилотником нельзя",
    "Фонд намерен разработать алгоритм управления автомобилем",
    "Алгоритм управления автомобилем уже разработан",
    "Провести урок по разработке алгоритма управления дроном",
    "Создать алгоритм расчета выплат и показать возможности беспилотного транспорта",
    "Создать алгоритм, оценить систему управления автомобилем",
    "Создать памятку о том, как разработать алгоритм управления дроном",
])
def test_context_does_not_invent_programming(text):
    result = classify_project({"description": text})
    assert SOFTWARE not in result["activities"]
    assert SOFTWARE not in result["products"]


def test_scope_and_explicit_product_field():
    text = "Алгоритм управления дроном"
    assert SOFTWARE in classify_project({"desired_product": text})["activities"]
    for field in ("description", "problem_statement", "target_audience"):
        assert not classify_project({field: text})["activities"]
    assert not classify_project({"problem_statement": ALGORITHM})["activities"]
    profile = classify_project({"tasks": "Разработать алгоритм", "goal": "Управление дроном"}, diagnostics=True)
    assert not profile["activities"]
    assert any(hit["reason"] == "unspecified_object_context" and hit["signal_class"] == 1
               for hit in profile["diagnostics"])


def test_function_of_software_and_independent_activity():
    text = "Разработать алгоритм обработки данных"
    assert set(classify_project({"tasks": text})["activities"]) == {SOFTWARE}
    result = classify_project({"tasks": text + " и провести сравнительный анализ"})
    assert set(result["activities"]) == {SOFTWARE, "data_analysis"}


@pytest.mark.parametrize(("text", "activities", "products"), [
    ("Доработать модуль управления роботом", {SOFTWARE}, ["Модуль"]),
    ("Реализовать учебный модуль по программированию", {"teaching"}, ["Программа занятий"]),
    ("Подготовить программу практикума", {"teaching"}, ["Программа занятий"]),
    ("Разработать программный модуль", {SOFTWARE}, ["Модуль"]),
    ("Разработать модель машинного обучения", {"ai_development"}, ["Модель машинного обучения"]),
    ("Устроить соцопрос", {"research_methods"}, []),
    ("Провести соцопрос жителей", {"research_methods"}, []),
    ("Использовать данные соцопроса", set(), []),
    ("Инструкция о том, как организовать занятие", set(), []),
    ("Провести анализ текста", set(), []),
])
def test_distinct_uses(text, activities, products):
    result = classify_project({"description": text})
    assert set(result["activities"]) == activities
    assert result["product_labels"] == products


def test_compiled_vocabulary_and_dictionary_are_consistent():
    assert default_analyzer() is default_analyzer()
    resources = default_analyzer().resources
    families = {family[0] for group in ACTION_WORDS.values() for family in group}
    assert resources.synonyms and resources.grammar.rules and resources.senses.rows
    for pattern in OBJECT_PATTERNS:
        assert set(pattern.actions) <= families and pattern.code in ACTIVITY_NAMES
        if pattern.kind == "product":
            assert pattern.phrase in PRODUCT_PHRASES[pattern.code]


@pytest.mark.parametrize(("text", "activity", "product"), [
    ("Написать софт для волонтеров", "Разработка ПО", "Программа"),
    ("Софт предстоит доработать", "Разработка ПО", "Программа"),
    ("Разработать программные средства", "Разработка ПО", "Программа"),
    ("Доработать прикладной пакет", "Разработка ПО", "Программа"),
    ("Создать алгоритм работы программы", "Разработка ПО", "Программа"),
    ("Разработать лого", "Графический дизайн", "Логотип"),
    ("Нарисовать яркий транспарант", "Графический дизайн", "Плакат"),
    ("Записать фонограмму", "Работа со звуком", "Аудиозапись"),
    ("Смонтировать короткий телеклип", "Создание видео", "Видеоролик"),
])
def test_output_synonyms_have_dictionary_classes(text, activity, product):
    profile = classify_project({"tasks": text}, diagnostics=True)
    assert profile["activity_labels"] == [activity]
    assert profile["product_labels"] == [product]
    assert any(d["accepted"] and d.get("concepts") for d in profile["diagnostics"])


@pytest.mark.parametrize("text", [
    "Сделать программку для спектакля", "Применить готовый софт", "Посмотреть клип",
    "Передать фонограмму ведущему", "Разместить готовый телеклип", "Скачать прикладной пакет",
])
def test_object_synonym_alone_cannot_bypass_action(text):
    result = classify_project({"tasks": text})
    assert not result["activities"] and not result["products"]


def test_ambiguous_synonym_and_explicit_reuse_have_different_signal_classes():
    item = classify_project({"desired_product": "Софт"}, diagnostics=True)
    reused = classify_project({"tasks": "Использовать готовый софт"}, diagnostics=True)
    for profile, grade in ((item, 1), (reused, -2)):
        assert not profile["products"]
        assert any(d.get("object_group") == "software" and d["signal_class"] == grade
                   for d in profile["diagnostics"])
