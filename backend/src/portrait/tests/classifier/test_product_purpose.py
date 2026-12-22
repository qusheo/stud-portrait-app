"""Проверки разделения назначения продукта, задачи исполнителя и тематических подсказок."""
import pytest

from studportrait_classifier import classify_free_topic, classify_project, specialty_match
from studportrait_classifier.topic_model import TOPIC_THRESHOLD
from studportrait_classifier.validation.corpus import records


@pytest.mark.parametrize("text,action,topic,excluded", [
    ("Разработка сайта для размещения волонтёрских заказов", "software_development",
     "community_initiatives", "project_management"),
    ("Создание интернет-площадки для размещения волонтёрских заказов", "software_development",
     "community_initiatives", "project_management"),
    ("Создание сайта для приюта для собак", "software_development", "animal_welfare", "project_management"),
    ("Создать сервис для проведения опросов", "software_development", "research", "research_methods"),
    ("Создание приложения для организации мероприятий", "software_development", "event_organization", "event_organization"),
    ("Разработать веб-модуль для психологической поддержки", "software_development", "psychological_support", "psychological_work"),
    ("Разработка курса по созданию мобильного приложения", "teaching", "programming", "software_development"),
    ("Создание сценария видеоролика о добровольчестве", "content_creation", "community_initiatives", "video_production"),
    ("Создание презентации о раздельном сборе отходов", "content_creation", "recycling_greening", "environmental_work"),
    ("Разработка макета чат-бота для проведения уроков", "graphic_design", "teaching_mentoring", "software_development"),
])
def test_subject_of_output_is_not_a_task(text, action, topic, excluded):
    profile = classify_project({"title": text}, diagnostics=True)
    assert action in profile["activities"]
    assert excluded not in profile["activities"] and excluded not in profile["products"]
    assert topic in profile["product_topics"] and topic in profile["interests"]
    assert topic not in profile["task_interests"]
    assert any(hit["reason"] == "purpose_of_output" for hit in profile["diagnostics"])


def test_generic_project_does_not_imply_programming_or_charity():
    profile = classify_free_topic(title="Создание проекта для размещения волонтёрских заявок")["profile"]
    assert profile["product_topics"] == {"community_initiatives": .89}
    assert not profile["activities"] and not profile["task_interests"]
    assert "charity" not in profile["interests"]


@pytest.mark.parametrize("text", [
    "Разработать приложение к приказу",
    "Изучить разработку мобильного приложения",
    "Разработать дизайн сайта",
    "Выполнить аудит сайта",
    "Создать визуальный прототип чат-бота",
    "Создать платформу бренда",
    "Публикация на сайте организации",
    "Разместить заявку на интернет-площадке для волонтёров",
    "Организовать площадку для волонтёров",
    "Подготовить инструкцию по использованию веб-сервиса",
])
def test_references_to_software(text):
    p = classify_project({"desired_product": text})
    assert "software_development" not in p["activities"]
    assert "programming" not in p["task_interests"]
    assert not any(m["activity"] == "software_development" for m in specialty_match(p, "Программная инженерия")["matches"])


def test_distinct_tasks_in_the_same_sentence():
    p = classify_project({"tasks": "Создать сайт для проведения опросов и провести опрос"})
    assert set(p["activities"]) == {"software_development", "research_methods"}
    assert "research" in p["product_topics"] and "research" in p["task_interests"]
    p = classify_project({"tasks": "Подготовить сценарий и снять видеоролик"})
    assert set(p["activities"]) == {"content_creation", "video_production"}
    p = classify_project({"title": "Снять видеоролик о посадке деревьев, а затем провести субботник"})
    assert set(p["activities"]) == {"video_production", "environmental_work"}


def test_actor_of_task_can_be_partner_or_student():
    p = classify_project({"description": "Сотрудники фонда проводят опросы. Студентам предстоит создать сайт."})
    assert set(p["activities"]) == {"software_development"}
    p = classify_project({"description": "Студенты проводят опросы и создают сайт для фонда."})
    assert set(p["activities"]) == {"software_development", "research_methods"}


def test_volunteer_coordination_is_separate_from_building_the_tool():
    platform = classify_project({"title": "Сделать портал для координации волонтёров"})
    assert set(platform["activities"]) == {"software_development"}
    assert "community_initiatives" in platform["product_topics"]
    organizer = classify_project({"tasks": "Координировать волонтёров"})
    assert set(organizer["activities"]) == {"project_management"}


def test_preparing_materials_does_not_assign_the_recipient_lesson():
    project = {"desired_product": "Настольная игра. Руководство для педагогов по проведению занятий."}
    profile = classify_project(project)
    assert "teaching" in profile["products"]
    assert set(profile["activities"]) == {"content_creation"}
    assert "teaching_mentoring" not in profile["task_interests"]
    project["tasks"] = "Провести занятия со школьниками"
    assert "teaching" in classify_project(project)["activities"]


@pytest.mark.parametrize("usage", [
    "Это поможет центру информировать жителей, проводить опросы и выявлять потребности.",
    "Сайт позволит жителям подать заявку и провести опрос.",
    "Архив будет использоваться как методическая база для проведения уроков.",
    "Центр получит инструментарий для проведения занятий.",
    "Книга будет использоваться как источник для создания видеоролика.",
])
def test_subsequent_use_survives_enumeration(usage):
    profile = classify_project({"description": "Создать сайт. " + usage})
    assert set(profile["activities"]) == {"software_development"}


def test_embedded_sections_preserve_original_source():
    text = ("Проблема: проведение занятий недоступно. Целевая аудитория: специалисты по созданию сайтов. "
            "Задачи студентов: провести опрос. Итоговый продукт: логотип.")
    profile = classify_project({"description": text}, diagnostics=True)
    assert set(profile["activities"]) == {"research_methods", "graphic_design"}
    assert {d["source"] for d in profile["diagnostics"]} == {"description"}
    assert {"target_audience", "problem_statement", "tasks", "desired_product"} <= {
        d["section"] for d in profile["diagnostics"] if d["source"] == "description"
    }
    assert not classify_project({"target_audience": "Задачи: разработать сайт"})["activities"]


@pytest.fixture(scope="module")
def dobro_cards():
    return {r["id"]: r for r in records()}


def test_new_development_cards_and_downstream_effects(dobro_cards):
    development = {key: r for key, r in dobro_cards.items() if r["split"] == "development"}
    assert set(development) == {6306, 148, 6730, 6726}
    for record in development.values():
        profile = classify_project(record["project"])
        assert set(profile["activities"]) == set(record["gold"]["activities"])
        assert not set(profile["activities"]).intersection(record["excluded_activities"])
    prototype = classify_project(development[6306]["project"])
    assert "programming" not in prototype["task_interests"]
    assert "community_initiatives" in prototype["interests"]
    service = classify_project(development[6726]["project"])
    assert "psychological_support" in service["product_topics"]
    assert "psychological_support" not in service["task_interests"]


def test_model_can_strengthen_a_topic_without_assigning_professional_work(dobro_cards):
    posters = dobro_cards[5143]["project"]
    rules = classify_project(posters, use_topic_model=False)
    profile = classify_project(posters, diagnostics=True)
    assert rules["interests"]["law_safety"] < TOPIC_THRESHOLD <= profile["interests"]["law_safety"]
    assert any(e["source"] == "topic_model" for e in profile["evidence"]["interest:law_safety"])
    assert "legal_work" not in profile["activities"]
    assert "society" in profile["topic_classes"] and "society" not in rules["topic_classes"]
    for field in ("products", "product_topics", "activities", "task_interests", "activity_labels", "product_labels"):
        assert profile[field] == rules[field]


def test_preview_keeps_all_phrases_but_groups_classes(dobro_cards):
    profile = classify_project(dobro_cards[5721]["project"])
    assert profile["activity_labels"] == [
        "Подготовка материалов", "Анализ данных", "Графический дизайн", "Просвещение о здоровье",
        "Проведение опроса", "Ведение соцсетей", "Создание видео",
    ]
    assert profile["product_labels"] == [
        "Презентация", "Материалы", "Публикации", "Сценарий", "Инфографика",
        "Аналитический отчёт", "Результаты опроса", "Контент-план", "Видеоролик",
    ]
    keywords = profile["matched_phrases"]
    assert len(keywords) == len(set(keywords))
    assert {"комплект материалов", "памятка", "раздаточные материалы", "методические рекомендации",
            "опрос жителей", "результаты опроса", "серия видеороликов", "видеоролик", "короткий ролик"} <= set(keywords)
    assert not set(keywords).intersection(profile["activities"])
    assert "Здравоохранение и ЗОЖ" not in keywords
    assert "health_sport" in profile["topic_classes"]


def test_explicit_subject_keeps_video_production_out_of_the_topic():
    assert classify_project({"title": "Снять ролик"})["topic_classes"] == ["media"]
    profile = classify_project({"title": "Снять ролик о раздельном сборе отходов"})
    assert profile["topic_classes"] == ["ecology"]
    assert profile["activity_labels"] == ["Создание видео"]
    assert profile["product_labels"] == ["Видеоролик"]
    assert "photo_video" in profile["task_interests"]


def test_evidence_limit_does_not_truncate_classes_or_keywords():
    outputs = ("Памятка. Буклет. Брошюра. Раздаточные листы. Методические материалы. Рекомендации. "
               "Раздатка. Презентация. Регламент. Серия публикаций. Сценарий.")
    profile = classify_project({"desired_product": outputs})
    assert len(profile["evidence"]["product:content_creation"]) == 8
    assert "серия публикаций" in profile["matched_phrases"]
    assert profile["product_labels"] == ["Материалы", "Презентация", "Документы", "Публикации", "Сценарий"]
    assert profile["activity_labels"] == ["Подготовка документов", "Подготовка материалов"]


@pytest.mark.parametrize("text,work,output", [
    ("Ролик, серия роликов, короткий ролик и серия видеороликов", "Создание видео", "Видеоролик"),
    ("Опросить жителей. Итоги опроса и результаты анкетирования", "Проведение опроса", "Результаты опроса"),
    ("Опросить жителей. Результаты опроса и результаты исследования", "Проведение опроса", "Результаты опроса"),
    ("Провести опрос по готовой анкете", "Проведение опроса", None),
    ("Памятка о том, как подготовить документы", "Подготовка материалов", "Материалы"),
    ("Памятка с перечнем нормативных документов", "Подготовка материалов", "Материалы"),
    ("Инструкция по заполнению документов", "Подготовка материалов", "Материалы"),
    ("Оформить комплект документов", "Подготовка документов", "Документы"),
    ("Разработать техническую документацию к сайту", "Подготовка документов", "Техническая документация"),
    ("Регламент проведения занятий", "Подготовка документов", "Документы"),
    ("Подготовить комплект правовых документов", "Юридическая работа", "Правовые документы"),
    ("Составить договор", "Юридическая работа", "Правовые документы"),
    ("Проверить договор", "Юридическая работа", None),
    ("Анализ нормативных документов", "Юридическая работа", None),
    ("Прототип приложения", "Разработка ПО", "Приложение"),
    ("Прототип мобильного приложения для волонтёров", "Разработка ПО", "Мобильное приложение"),
    ("Провести занятие. Материалы", "Обучение", "Материалы"),
    ("Провести мастер-класс и подготовить к нему памятки и раздаточные материалы", "Обучение", "Материалы"),
    ("Использовать готовый ролик", None, None),
    ("Катание на роликах", None, None),
])
def test_work_and_output_have_independent_classes(text, work, output):
    profile = classify_project({"desired_product": text})
    assert profile["activity_labels"] == ([work] if work else [])
    assert profile["product_labels"] == ([output] if output else [])


@pytest.mark.parametrize("text", [
    "Памятка, рекомендации, документы",
    "Отчёт, раздаточные материалы и методические рекомендации",
    "Подготовить комплект документов и памятку",
])
def test_documents_and_materials_can_be_delivered_together(text):
    profile = classify_project({"desired_product": text})
    assert sorted(profile["product_labels"]) == ["Документы", "Материалы"]
    assert profile["activity_labels"] == ["Подготовка документов", "Подготовка материалов"]


def test_separate_materials_for_publication_are_an_independent_task():
    profile = classify_project({"tasks": "Провести курс", "desired_product": "Материалы для публикации"})
    assert profile["activity_labels"] == ["Подготовка материалов", "Обучение"]
    assert profile["product_labels"] == ["Материалы"]
