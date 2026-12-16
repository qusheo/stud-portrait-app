"""Context regressions across source fields and downstream consumers."""
import pytest

from studportrait_classifier import classify_project, interest_match, specialty_match
from studportrait_classifier.mcv_presets import build_project_mcv_preset
from studportrait_classifier.django_adapter import project_cache_key
from studportrait_classifier.validation.corpus import DATA, read


@pytest.mark.parametrize("code,positive,negative", [
    ("graphic_design", "Разработка логотипа", "Размещение готового логотипа"),
    ("graphic_design", "Подготовка макетов информационных стендов", "Использование существующего брендбука"),
    ("video_production", "Создание видеоролика", "Использование готового видеоролика"),
    ("video_production", "Видеоролик разработать", "Видеоролик использовать"),
    ("environmental_work", "Организация акции по сбору отходов", "Обучающая игра о сборе отходов"),
    ("environmental_work", "Организация сбора и сортировки отходов на территории школы", "Игра о раздельном сборе отходов"),
    ("event_organization", "Организация фестиваля", "Разработка айдентики для фестиваля"),
    ("event_organization", "Организация мероприятия силами команды", "Организация мероприятия"),
    ("event_organization", "Организация киберспортивного мероприятия", "Проведение мероприятия"),
    ("event_organization", "Организация и проведение фестиваля силами команды", "Разработка материалов для проведения конференции"),
    ("project_management", "Координация участников нескольких мероприятий", "Составление плана собственного проекта"),
    ("software_development", "Разработка сайта", "Изучение разработки сайта"),
    ("graphic_design", "Разработка фирменного стиля и логотипа", "Демонстрация готового логотипа"),
])
@pytest.mark.parametrize("field", ["title", "desired_product", "tasks", "roadmap_activities"])
def test_context_pairs(code, positive, negative, field):
    assert code in classify_project({field: positive})["activities"]
    assert code not in classify_project({field: negative})["activities"]


def test_mixed_objects_and_independent_tasks():
    result = classify_project({"tasks": "Использовать существующий брендбук и разработать новый логотип. Создание видеоролика"})
    assert set(result["activities"]) == {"graphic_design", "video_production"}
    result = classify_project({"title": "Разработка настольной игры о раздельном сборе отходов и проведение акции по сбору отходов"})
    assert {"content_creation", "environmental_work"} <= result["activities"].keys()
    assert "teaching" in result["products"] and "teaching" not in result["activities"]


def test_negative_evidence_does_not_veto_other_field():
    result = classify_project({"title": "Использование готового видеоролика", "tasks": "Создание видеоролика"})
    assert result["activities"]["video_production"] == 1
    assert result["evidence"]["activity:video_production"][0]["signal_class"] == 3


@pytest.mark.parametrize("text", ["Не требуется разработка логотипа", "Без создания видеоролика"])
def test_negation_is_diagnostic(text):
    result = classify_project({"title": text}, diagnostics=True)
    assert not result["activities"]
    assert any(item["reason"] == "negated" for item in result["diagnostics"])


def test_negation_does_not_cross_contrast():
    result = classify_project({"title": "Не требуется разработка сайта, но создание видеоролика"})
    assert set(result["activities"]) == {"video_production"}
    result = classify_project({"title": "Не только разработка логотипа, но и создание видеоролика"})
    assert set(result["activities"]) == {"graphic_design", "video_production"}


def test_output_without_verb_and_missing_fields():
    assert "graphic_design" in classify_project({"desired_product": "Комплект авторских макетов"})["activities"]
    assert classify_project({})["activities"] == {}
    assert classify_project({"problem_statement": "Разработка логотипа"})["activities"] == {}


def test_rejected_activity_has_no_downstream_effect():
    project = {"desired_product": "Размещение готового логотипа партнёра"}
    profile = classify_project(project, diagnostics=True)
    assert not profile["activities"] and not profile["task_interests"]
    assert not profile["interests"]
    assert specialty_match(profile, "Дизайн")["score"] is None
    for mode in ("selection", "recommendation"):
        assert interest_match(profile, ["creative_design"], mode=mode)["score"] is None
    assert all(not values for values in build_project_mcv_preset(project, profile).values())
    assert any(item["evidence_type"] == "reused_asset" and not item["accepted"] for item in profile["diagnostics"])


def test_topic_survives_rejected_activity():
    result = classify_project({"title": "Настольная игра о раздельном сборе отходов"})
    assert "environmental_work" not in result["activities"]
    assert result["interests"]["recycling_greening"] > .5


def test_known_cards_and_disputed_gold():
    records = {row["id"]: row["project"] for row in read(DATA / "archive.json")["labels"]}
    assert "environmental_work" not in classify_project(records[711])["activities"]
    assert not {"event_organization", "project_management"} & classify_project(records[5141])["activities"].keys()
    assert "graphic_design" not in classify_project(records[5961])["activities"]
    assert "project_management" not in classify_project(records[5482])["activities"]
    assert "graphic_design" in classify_project(records[5482])["activities"]


def test_version_invalidates_cache_and_diagnostics_are_opt_in(monkeypatch):
    from studportrait_classifier import django_adapter
    project = {"title": "Разработка логотипа"}
    current_key = project_cache_key(project)
    monkeypatch.setattr(django_adapter, "CLASSIFIER_VERSION", "1.3.0")
    assert current_key != project_cache_key(project)
    assert "diagnostics" not in classify_project(project)
    assert classify_project(project, diagnostics=True) == classify_project(project, diagnostics=True)
