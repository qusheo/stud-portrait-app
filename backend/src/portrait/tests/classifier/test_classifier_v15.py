"""Semantic contrasts for morphology, object context and incomplete product fields."""
import pytest

from studportrait_classifier import classify_project


@pytest.mark.parametrize("code,nominal,verbal", [
    ("software_development", "Разработка сайта", "Разработать сайт"),
    ("video_production", "Создание социального ролика", "Создать социальный ролик"),
    ("video_production", "Съемка видеороликов", "Снять видеоролик"),
    ("content_creation", "Написание статьи", "Написать статью"),
    ("research_methods", "Проведение анкетного опроса", "Провести анкетный опрос"),
    ("teaching", "Проведение онлайн-занятия", "Провести онлайн-занятие"),
    ("graphic_design", "Создание логотипа", "Создать логотип"),
])
def test_action_forms_have_same_activity(nominal, verbal, code):
    for text in (nominal, verbal):
        assert classify_project({"title": text})["activities"][code] >= .6


@pytest.mark.parametrize("text", [
    "Не создавать сайт", "Без проведения анкетного опроса",
    "Изучить разработку сайта", "Использовать готовый социальный ролик",
    "Навыки создания сайта", "У студента формируются компетенции в области разработки сайта",
])
def test_action_form_does_not_override_context(text):
    assert not classify_project({"title": text})["activities"]


def test_knowing_about_site_does_not_mean_building_one():
    result = classify_project({"desired_product": "PNG-вайрфрейм и концепция раздела сайта"})
    assert "graphic_design" in result["activities"]
    assert "software_development" not in result["activities"]


def test_reuse_of_knowledge_does_not_veto_new_material():
    result = classify_project({"description": "Применить знания для подготовки информационных материалов"})
    assert result["activities"]["content_creation"] >= .6
    result = classify_project({"description": "Применить готовые информационные материалы"})
    assert "content_creation" not in result["activities"]


def test_referenced_videos_are_assets_but_cited_original_video_is_a_product():
    reused = classify_project({"desired_product": "Короткие видеоматериалы со ссылками на источники"})
    original = classify_project({"desired_product": "Создать видеоролик со ссылками на источники"})
    assert "video_production" not in reused["activities"]
    assert "video_production" in original["activities"]


def test_ready_output_differs_from_existing_asset():
    assert "graphic_design" in classify_project({"desired_product": "Готовый брендбук"})["activities"]
    assert "graphic_design" not in classify_project({"desired_product": "Существующий брендбук"})["activities"]
    assert "graphic_design" in classify_project({"description": "Создать готовый к печати макет"})["activities"]


def test_explicit_creation_in_description_and_background_object():
    created = classify_project({"description": "Необходимо создать социальный ролик", "desired_product": "Файл MP4"})
    background = classify_project({"description": "Организация хранит социальный ролик"})
    assert "video_production" in created["activities"]
    assert "video_production" not in background["activities"]


def test_coordinated_adjectives_and_compound_words():
    profile = classify_project({"title": "Финансовая и функциональная грамотность"})
    assert profile["interests"]["economics_finance"] >= .5
    profile = classify_project({"desired_product": "Создать информационно-просветительские материалы"})
    assert "content_creation" in profile["activities"]


def test_cannot_join_phrase_across_unrelated_nouns():
    profile = classify_project({"title": "Создание клуба для школьников и обсуждение сайта партнёра"})
    assert "software_development" not in profile["activities"]


def test_stem_homonym_does_not_make_an_article():
    assert "content_creation" not in classify_project({"desired_product": "Стать волонтёром"})["activities"]
    assert "content_creation" in classify_project({"desired_product": "Статья о добровольчестве"})["activities"]


def test_lecture_is_teaching_and_site_logistics_is_event_work():
    lecture = classify_project({"desired_product": "Проведение просветительских мероприятий, лекций и встреч"})
    assert "teaching" in lecture["activities"]
    assert "event_organization" not in lecture["activities"]
    event = classify_project({"tasks": "Организовать площадку для проведения просветительских мероприятий"})
    assert "event_organization" in event["activities"]


def test_audio_adaptation_does_not_require_camera_work():
    audio = classify_project({"desired_product": "Создать аудиодескрипцию готового фильма"})
    assert "video_production" in audio["activities"]
    assert "photo_video" not in audio["task_interests"]
    video = classify_project({"desired_product": "Создать видеоролик. Создать аудиодескрипцию"})
    assert "photo_video" in video["task_interests"]


def test_future_use_does_not_assign_partners_work_to_team():
    result = classify_project({"desired_product": "Материалы позволят педагогам проводить профориентационные мероприятия"})
    assert "event_organization" not in result["activities"]
    result = classify_project({"tasks": "Организовать профориентационное мероприятие силами команды"})
    assert "event_organization" in result["activities"]


def test_report_recommendations_are_not_a_separate_publishing_task():
    result = classify_project({"desired_product": "Аналитический отчет с выводами и практическими рекомендациями"})
    assert "research_methods" in result["activities"]
    assert "content_creation" not in result["activities"]
    result = classify_project({"tasks": "Разработать практические рекомендации для сотрудников"})
    assert "content_creation" in result["activities"]
