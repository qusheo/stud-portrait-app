"""Ближайшее действие над объектом, его исполнитель и область отрицания."""
import pytest

from studportrait_classifier import classify_project
from studportrait_classifier.core import stem
from studportrait_classifier.lexicon import ACTION_WORDS, DIGITAL_ACTIONS
from studportrait_classifier.operations import action_index


@pytest.mark.parametrize("before,after,code,products", [
    ("Разработать новый сайт", "Новый сайт студенты должны разработать",
     "software_development", ["Веб-приложение"]),
    ("Доработка существующего приложения", "Приложение требуется доработать",
     "software_development", ["Приложение"]),
    ("Создать мобильную игру", "Мобильная игра должна быть создана",
     "software_development", ["Цифровая игра"]),
    ("Наполнить существующий информационный сайт", "Сайт необходимо наполнить материалами",
     "content_creation", []),
    ("Продвижение нового веб-сайта", "Новый сайт нужно активно продвигать",
     "marketing_pr", []),
    ("Анализ действующего портала", "Существующий портал требуется проанализировать",
     "data_analysis", []),
    ("Оформить сайт", "Сайт оформить", "graphic_design", []),
    ("Проверить существующий договор", "Существующий договор нужно проверить", "legal_work", []),
    ("Проверить договор", "Договор необходимо проверить", "legal_work", []),
    ("Составить договор", "Договор надо составить", "legal_work", ["Правовые документы"]),
    ("Провести занятие", "Готовое занятие необходимо провести", "teaching", []),
    ("Провести опрос", "Опрос необходимо провести", "research_methods", []),
    ("Анализ результатов опроса", "Результаты опроса требуется проанализировать", "data_analysis", []),
    ("Обработать собранные данные", "Собранные данные нужно обработать", "data_analysis", []),
    ("Снять видеоролик", "Видеоролик необходимо снять", "video_production", ["Видеоролик"]),
    ("Организация фестиваля", "Фестиваль предстоит организовать", "event_organization", []),
    ("Написать сценарий", "Сценарий нужно написать", "content_creation", ["Сценарий"]),
    ("Составление сметы проекта", "Смету проекта нужно составить", "finance_analysis", ["Смета"]),
])
def test_action_has_the_same_meaning_on_either_side(before, after, code, products):
    for text in (before, after):
        profile = classify_project({"tasks": text})
        assert set(profile["activities"]) == {code}, text
        assert profile["product_labels"] == products, text


@pytest.mark.parametrize("text", [
    "Партнёр создаёт сайт",
    "Сайт создаёт партнёр",
    "Приложение должно быть разработано партнёром",
    "Сайт уже создан",
    "Сайт разработан ранее",
    "Пользователи наполняют сайт",
    "Существующее приложение необходимо изучить",
    "Готовый сайт будут использовать",
    "Сайт не нужно продвигать",
    "Мобильное приложение нельзя разрабатывать",
    "Веб-приложение без разработки ПО",
    "Подготовленную памятку нужно раздать",
    "Видеоролик нужно показать",
    "Готовый макет передан заказчиком",
    "Материалы должны охватывать: разработку приложений; обновление ПО.",
    "Функции приложения: сбор данных; анализ результатов.",
    "По итогам работы обучающегося (или команды) должен быть сформирован результат",
])
def test_mention_does_not_assign_the_work(text):
    profile = classify_project({"description": text})
    assert not profile["activities"]
    assert not profile["products"]


@pytest.mark.parametrize("text,activities,products", [
    ("Сайт, созданный ранее, потребуется наполнить", {"content_creation"}, []),
    ("Сайт нужно наполнить материалами, приложение планируется создать",
     {"content_creation", "software_development"}, ["Приложение"]),
    ("Создать инструкцию по использованию готовой программы", {"content_creation"}, ["Материалы"]),
    ("Наполнить сайт вместо разработки приложения", {"content_creation"}, []),
    ("Сайт: наполнить актуальными новостями", {"content_creation"}, []),
    ("Сайт не создаём, а наполняем", {"content_creation"}, []),
    ("Сайт необходимо создать и наполнить", {"software_development", "content_creation"}, ["Веб-приложение"]),
    ("Сайт нужно наполнить и продвигать", {"content_creation", "marketing_pr"}, []),
    ("Сайт нужно наполнить, а приложение разработать", {"content_creation", "software_development"}, ["Приложение"]),
    ("Разработка сайта для размещения волонтёрских заказов", {"software_development"}, ["Веб-приложение"]),
    ("Создать памятку о разработке сайта", {"content_creation"}, ["Материалы"]),
    ("Научить школьников создавать мобильные приложения", {"teaching"}, []),
    ("Создать и наполнить платформу", {"software_development", "content_creation"}, ["Веб-приложение"]),
])
def test_boundaries_and_shared_objects(text, activities, products):
    profile = classify_project({"description": text})
    assert set(profile["activities"]) == activities
    assert profile["product_labels"] == products


@pytest.mark.parametrize("text", [
    "Обучить работе с готовым курсом",
    "Обучить работе с готовым учебным пособием",
    "Обучить работе с готовым цифровым справочником",
])
def test_ready_adjective_does_not_mean_prepare(text):
    profile = classify_project({"description": text})
    assert set(profile["activities"]) == {"teaching"}
    assert not profile["products"]


@pytest.mark.parametrize("subject", ["занятия", "урока", "видеоролика"])
def test_action_refers_to_script_not_subject(subject):
    profile = classify_project({"description": f"Сценарий {subject} должен быть разработан"})
    assert set(profile["activities"]) == {"content_creation"}
    assert profile["product_labels"] == ["Сценарий"]


def test_postposed_action_applies_to_both_alternatives():
    profile = classify_project({"description": "Карточную игру или приложение-викторину надо разработать"})
    assert set(profile["activity_labels"]) == {"Создание настольных игр", "Разработка ПО"}
    assert set(profile["product_labels"]) == {"Настольная игра", "Цифровая игра"}


def test_explanation_includes_governing_action():
    profile = classify_project({"tasks": "Официальный портал нужно продвигать"}, diagnostics=True)
    evidence = next(hit for hit in profile["diagnostics"] if hit["feature"] == "activity:marketing_pr")
    assert evidence["action_word"] == "продвигать"
    assert evidence["action_role"] == "promotion"
    assert evidence["accepted"]


def test_action_dictionary_has_one_role_per_stem():
    index = action_index(stem)
    assert set(DIGITAL_ACTIONS) <= ACTION_WORDS.keys()
    for role, families in ACTION_WORDS.items():
        for family in families:
            assert all(index[stem(word)] == (role, stem(family[0])) for word in family)
