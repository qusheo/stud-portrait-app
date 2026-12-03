"""Пресеты К–М–Ц: словари mcv_presets и сборка пресета проекта."""
from copy import deepcopy

from studportrait_classifier.catalog import DOBRO_DIRECTIONS
from studportrait_classifier.lexicon import ACTIVITY_PHRASES
from studportrait_classifier.mcv_presets import (
    COMPETENCY_CODES, MOTIVATOR_CODES, VALUE_CODES,
    CATEGORY_MCV_PRESETS, ACTIVITY_MCV_PRESETS,
    build_project_mcv_preset, validate_mcv_presets,
)


def project(categories=None, **extra):
    return {"id": 5812, "title": "", "description": "", "desired_product": "",
            "target_audience": "", "categories": categories or [], **extra}


def test_catalog_and_activities_covered():
    assert len(DOBRO_DIRECTIONS) == len(CATEGORY_MCV_PRESETS) == 17
    assert len(ACTIVITY_PHRASES) == len(ACTIVITY_MCV_PRESETS) == 20
    validate_mcv_presets()


def test_full_rsv_vocab():
    assert (len(COMPETENCY_CODES), len(MOTIVATOR_CODES), len(VALUE_CODES)) == (12, 16, 6)


def test_all_keys_and_thresholds_valid():
    for preset in [*CATEGORY_MCV_PRESETS.values(), *ACTIVITY_MCV_PRESETS.values()]:
        for part, codes in (("competencies", COMPETENCY_CODES),
                            ("motivators", MOTIVATOR_CODES), ("values", VALUE_CODES)):
            assert set(preset[part]).issubset(codes)
            assert set(preset[part].values()).issubset({400, 600})


def test_other_and_svo_without_text_have_no_requirements():
    assert build_project_mcv_preset(project(["Другое"])) == {
        "competencies": {}, "motivators": {}, "values": {}}
    assert build_project_mcv_preset(project(["СВО"])) == {
        "competencies": {}, "motivators": {}, "values": {}}


def test_no_automatic_patriotism():
    p = project(["СВО"], title="Сбор гуманитарной помощи")
    assert "res_val_patriotism" not in build_project_mcv_preset(p)["values"]


def test_category_only_uses_ids_from_name():
    p = build_project_mcv_preset(project(["Экология"]))
    assert p["values"] == {"res_val_environment": 400}


def test_unknown_categories_are_ignored():
    assert build_project_mcv_preset(project(["Новая категория"])) == {
        "competencies": {}, "motivators": {}, "values": {}}


def test_activity_overrides_category_with_high_level():
    p = project(["Искусство, дизайн"], title="Создание логотипа и фирменного стиля")
    r = build_project_mcv_preset(p)
    assert r["motivators"]["res_mot_creativity"] == 600


def test_weak_activity_description_does_not_set_high_requirement():
    p = project(["Образование и просвещение"], description="Организация конференции")
    r = build_project_mcv_preset(p)
    assert r["competencies"]["res_comp_planning"] == 400


def test_ecology_description_in_educational_game_does_not_raise_to_600():
    p = project(["Образование и просвещение", "Экология"],
                title="Обучение школьников экологичному образу жизни",
                description="Просвещение о раздельном сборе отходов",
                desired_product="Настольная обучающая игра об экологии")
    r = build_project_mcv_preset(p)
    assert r["values"]["res_val_environment"] == 400


def test_video_for_animal_shelter_not_altruism_by_default():
    p = project(["Маркетинг и коммуникации"],
                title="Создание видеоролика для приюта бездомных животных",
                desired_product="Видеоролик о животных")
    r = build_project_mcv_preset(p)
    assert r["competencies"]["res_comp_communication"] == 400
    assert "res_mot_altruism" not in r["motivators"]


def test_topic_rules_opt_in_requires_evidence():
    p = project(["Другое"], title="Сбор гуманитарной помощи")
    assert "res_mot_altruism" not in build_project_mcv_preset(p)["motivators"]
    r = build_project_mcv_preset(p, include_topic_rules=True)
    assert r["motivators"]["res_mot_altruism"] == 400


def test_one_weak_category_prior_does_not_fire_topic_rule():
    p = project(["Инклюзия"])
    r = build_project_mcv_preset(p, include_topic_rules=True)
    assert "res_mot_purpose" not in r["motivators"]


def test_reuse_provided_profile_without_modifying_it():
    p = project(["Культура"])
    signals = {"interests": {}, "activities": {"research_methods": .94}, "evidence": {}}
    before = deepcopy(signals)
    r = build_project_mcv_preset(p, profile=signals)
    assert r["competencies"]["res_comp_info_analysis"] == 600
    assert signals == before


def test_category_merge_highest_wins():
    p = project(["Маркетинг и коммуникации", "Экология"])
    r = build_project_mcv_preset(p, profile={"activities": {}, "interests": {}})
    assert r["competencies"]["res_comp_communication"] == 400
    assert r["values"]["res_val_environment"] == 400


def test_strict_codes_not_legacy_aliases():
    p = project(["Здравоохранение и ЗОЖ"])
    r = build_project_mcv_preset(p)
    for part in r.values():
        assert all(code.startswith(("res_comp_", "res_mot_", "res_val_")) for code in part)
    assert "health" not in r["values"]


def test_no_mandatory_flags_or_unset_zeros():
    r = build_project_mcv_preset(project(["Архитектура"]))
    assert set(r) == {"competencies", "motivators", "values"}
    assert all(v in (400, 600) for values in r.values() for v in values.values())
    assert not any(key in r for key in ("required", "hard_filter", "mandatory"))
