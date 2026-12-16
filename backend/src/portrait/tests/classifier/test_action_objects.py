"""Проверка действия, объекта и роли продукта на свободных формулировках."""
import pytest

from studportrait_classifier import classify_project
from studportrait_classifier.lexicon import ACTIVITY_PHRASES, PRODUCT_GROUPS, PRODUCT_PHRASES


@pytest.mark.parametrize("text,product", [
    ("Проект включает в себя разработку веб-приложения", "Веб-приложение"),
    ("В задачи входит создание цифровой платформы", "Веб-приложение"),
    ("Портал должен быть сделан студентами", "Веб-приложение"),
    ("Должно быть сделано: мобильная игра", "Цифровая игра"),
    ("Доработка существующего приложения", "Приложение"),
    ("Разработать и запустить сайт", "Веб-приложение"),
    ("Необходимо сделать прототип мобильного приложения", "Мобильное приложение"),
    ("Разработать ПО", "Программа"),
    ("Изготовить прототип сервиса", "Веб-приложение"),
    ("Разработка настольного приложения", "Программа"),
    ("Создать обучающую мобильную игру", "Цифровая игра"),
    ("Создать мобильную обучающую игру", "Цифровая игра"),
    ("Проект предусматривает создание видеоигры", "Цифровая игра"),
    ("Разработка компьютерной игры", "Цифровая игра"),
    ("Спроектировать браузерную игру", "Цифровая игра"),
    ("Студенты должны сделать игру для смартфона", "Цифровая игра"),
    ("Создать игру для ПК", "Цифровая игра"),
    ("Сделать электронную версию настольной игры", "Цифровая игра"),
    ("Разработать приложение для проведения очных квестов", "Приложение"),
])
def test_software_has_one_activity_and_a_specific_product(text, product):
    profile = classify_project({"description": text})
    assert profile["activity_labels"] == ["Разработка ПО"]
    assert set(profile["activities"]) == {"software_development"}
    assert profile["product_labels"] == [product]
    assert set(profile["products"]) == {"software_development"}


def test_web_aliases_share_a_class_but_keywords_stay_distinct():
    profile = classify_project({"desired_product": "Прототип приложения, сайт, веб-приложение, портал и платформа"})
    assert profile["activity_labels"] == ["Разработка ПО"]
    assert profile["product_labels"] == ["Веб-приложение"]
    assert {"прототип приложения", "сайт", "веб приложение", "портал", "платформа"} <= set(profile["matched_phrases"])


@pytest.mark.parametrize("conjunction", ["или", "либо", "и"])
def test_product_choices_keep_distinct_work_and_products(conjunction):
    text = f"В задачи входит разработка карточной игры {conjunction} мобильного приложения-викторины"
    profile = classify_project({"description": text})
    assert set(profile["activities"]) == {"content_creation", "software_development"}
    assert set(profile["activity_labels"]) == {"Создание настольных игр", "Разработка ПО"}
    assert set(profile["product_labels"]) == {"Настольная игра", "Цифровая игра"}


def test_alternatives_with_one_type_do_not_duplicate_the_class():
    profile = classify_project({"tasks": "Сделать сайт или веб-платформу"})
    assert profile["activity_labels"] == ["Разработка ПО"]
    assert profile["product_labels"] == ["Веб-приложение"]


@pytest.mark.parametrize("text,products", [
    ("Сделать настольную игру или сайт", {"Настольная игра", "Веб-приложение"}),
    ("Сделать карточную или мобильную игру", {"Настольная игра", "Цифровая игра"}),
    ("Разработать мобильную либо настольную игру", {"Настольная игра", "Цифровая игра"}),
    ("Сделать сайт или приложение", {"Веб-приложение", "Приложение"}),
    ("Сделать мобильное или веб-приложение", {"Веб-приложение", "Мобильное приложение"}),
    ("Создать игру для смартфона или настольную игру", {"Цифровая игра", "Настольная игра"}),
    ("Подготовить закрепленное сообщение или чат-бота", {"Публикации", "Чат-бот"}),
    ("Подготовить закрепленное сообщение или бота", {"Публикации", "Чат-бот"}),
    ("Подготовить сценарий экскурсии или квеста", {"Сценарий"}),
    ("Сделать презентацию либо курс", {"Презентация", "Курс"}),
    ("Сделать сайт или видеоигру", {"Веб-приложение", "Цифровая игра"}),
    ("Создать сайт для волонтеров либо разработать карточную игру", {"Веб-приложение", "Настольная игра"}),
    ("Разработать сайт или использовать готовое приложение", {"Веб-приложение"}),
    ("Разработать настольную игру или использовать готовое мобильное приложение", {"Настольная игра"}),
    ("Не создавать сайт или приложение", set()),
    ("Создание сайта или мобильного приложения не предусмотрено", set()),
])
def test_coordination_keeps_the_scope_of_each_action(text, products):
    profile = classify_project({"description": text})
    assert set(profile["product_labels"]) == products
    if not products:
        assert not profile["activity_labels"]


@pytest.mark.parametrize("text,activities", [
    ("Создать и наполнить сайт", {"software_development", "content_creation"}),
    ("Разработать и продвигать новую платформу", {"software_development", "marketing_pr"}),
    ("Разработать и протестировать приложение", {"software_development"}),
    ("Использовать и наполнить сайт", {"content_creation"}),
    ("Подготовить презентацию и наполнить сайт", {"content_creation"}),
    ("Не создавать и не наполнять сайт", set()),
])
def test_shared_object_for_two_verbs(text, activities):
    profile = classify_project({"tasks": text})
    assert set(profile["activities"]) == activities
    assert ("software_development" in profile["products"]) == ("software_development" in activities)


def test_study_and_development_are_independent_tasks():
    profile = classify_project({"description": "Студенты изучают запросы и разрабатывают сайт"})
    assert set(profile["activities"]) == {"research_methods", "software_development"}
    assert profile["product_labels"] == ["Веб-приложение"]


def test_separate_products_do_not_duplicate_development():
    profile = classify_project({"tasks": "Создать сайт. Сделать мобильное приложение и компьютерную игру."})
    assert profile["activity_labels"] == ["Разработка ПО"]
    assert sorted(profile["product_labels"]) == ["Веб-приложение", "Мобильное приложение", "Цифровая игра"]


@pytest.mark.parametrize("text,code,product", [
    ("Создать карточную игру", "content_creation", "Настольная игра"),
    ("Разработка настольной обучающей игры", "content_creation", "Настольная игра"),
    ("Сделать макет интерфейса приложения", "graphic_design", "Прототип интерфейса"),
    ("Разработать визуальный прототип приложения", "graphic_design", "Прототип интерфейса"),
    ("Сделать дизайн сайта", "graphic_design", "Дизайн интерфейса"),
    ("Разработать интерактивное мероприятие", "event_organization", "Интерактивное мероприятие"),
    ("Разработать живой интерактив", "event_organization", "Интерактивное мероприятие"),
    ("Подготовить игру по станциям", "event_organization", "Интерактивное мероприятие"),
    ("Подготовить сценарий компьютерной игры", "content_creation", "Сценарий"),
    ("Создать платформу бренда", "marketing_pr", "Платформа бренда"),
    ("Подготовить техническое задание на разработку сайта", "content_creation", "Техническая документация"),
    ("Разработать программу занятий", "teaching", "Программа занятий"),
    ("Сделать памятку для работы с готовым приложением", "content_creation", "Материалы"),
])
def test_object_determines_work(text, code, product):
    profile = classify_project({"description": text})
    assert set(profile["activities"]) == {code}
    assert profile["product_labels"] == [product]


@pytest.mark.parametrize("text,code", [
    ("Наполнить существующую платформу", "content_creation"),
    ("Продвигать готовое мобильное приложение", "marketing_pr"),
    ("Проанализировать существующий портал", "data_analysis"),
    ("Провести очную викторину", "event_organization"),
    ("Провести настольную игру", "event_organization"),
    ("Провести игру на готовой платформе", "event_organization"),
    ("Обучить работе с мобильным приложением", "teaching"),
])
def test_operation_does_not_create_the_object(text, code):
    profile = classify_project({"tasks": text})
    assert set(profile["activities"]) == {code}
    assert not profile["products"]


@pytest.mark.parametrize("text", [
    "Проект не предусматривает разработку сайта",
    "Сайт делать не нужно",
    "Веб-приложение не должно разрабатываться",
    "Приложение должно быть установлено на компьютере",
    "Подготовить инструкцию по использованию мобильной игры",
    "Обучить работе с готовым приложением",
    "Урок о том, как создать сайт",
    "Презентация о том, как разработать компьютерную игру",
    "Оформить приложение к договору",
    "Проведение турнира по компьютерной игре",
    "Загрузка ПО на компьютер",
    "Разработка по повышению грамотности",
    "Написать тексты к компьютерной игре",
    "Проверить работоспособность приложения",
    "Требуется кликабельный прототип приложения в Figma",
])
def test_software_references_do_not_leak_into_work_or_product(text):
    profile = classify_project({"desired_product": text})
    assert "software_development" not in profile["activities"]
    assert "software_development" not in profile["products"]
    assert "programming" not in profile["task_interests"]


@pytest.mark.parametrize("text,code", [
    ("Составить смету проекта", "finance_analysis"),
    ("Подготовить правовое заключение", "legal_work"),
    ("Сделать электронное устройство", "engineering"),
    ("Разработать модель машинного обучения", "ai_development"),
    ("Подготовить план продвижения", "marketing_pr"),
    ("Разработать политику информационной безопасности", "cybersecurity_work"),
    ("Создать программу психологической поддержки", "psychological_work"),
    ("Разработать комплекс упражнений", "sport_training"),
    ("Оформить грантовую заявку", "project_management"),
    ("Составить контент-план", "social_media_management"),
    ("Провести анкетирование", "research_methods"),
    ("Провести оценку социального воздействия", "data_analysis"),
    ("Снять серию видеороликов", "video_production"),
    ("Подготовить методическую брошюру", "content_creation"),
    ("Сделать логотип", "graphic_design"),
    ("Провести беседу о профилактике заболеваний", "health_education"),
    ("Организовать посадку деревьев", "environmental_work"),
])
def test_operation_depends_on_its_object_across_domains(text, code):
    assert code in classify_project({"tasks": text})["activities"]


def test_interactive_title_alone_does_not_assign_organization():
    profile = classify_project({"title": "Интерактивные мероприятия для школьников", "tasks": "Провести занятия"})
    assert "event_organization" not in profile["activities"]
    assert "Интерактивное мероприятие" not in profile["product_labels"]


def test_product_index_has_no_competing_owners_for_identical_phrases():
    owners = {}
    for code, groups in PRODUCT_GROUPS.items():
        assert code in ACTIVITY_PHRASES
        for label, phrases in groups.items():
            for phrase in phrases:
                assert phrase not in owners, (phrase, owners.get(phrase), code)
                owners[phrase] = code
                assert PRODUCT_PHRASES[code][phrase] == label
