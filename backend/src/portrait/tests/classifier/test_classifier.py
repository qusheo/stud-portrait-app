from types import SimpleNamespace
from studportrait_classifier import classify_project, interest_match, specialty_match, ALL_INTERESTS
from studportrait_classifier.catalog import DOBRO_DIRECTIONS, direction_id, validate_catalog
from studportrait_classifier.specialties import normalize_specialty


def project(title="", description="", desired_product="", categories=(), target_audience=""):
    return {"id": 99, "title": title, "description": description, "desired_product": desired_product,
            "categories": list(categories), "target_audience": target_audience}


def test_catalog_exact():
    validate_catalog()
    assert len(ALL_INTERESTS) == 40
    assert len(DOBRO_DIRECTIONS) == 17
    assert direction_id("Ит-решения") == 5
    assert direction_id("ИТ-решения") == 5
    assert direction_id("Другое") == 16
    assert direction_id("СВО") == 34


def test_dobro_technart_is_design_not_ai_work():
    result = classify_project(project(
        title='Разработка новой айдентики фестиваля науки и искусства «ТехноАрт»',
        description="Фестиваль объединяет науку и искусство, проходят события с использованием искусственного интеллекта.",
        desired_product="Брендбук, логотип, фирменный стиль, шаблоны для соцсетей",
        categories=["Искусство, дизайн", "Культура"],
    ))
    assert result["activities"]["graphic_design"] >= .89
    assert result["interests"]["creative_design"] > .85
    assert "ai_development" not in result["activities"]
    assert result["interests"].get("ai_data", 0) < .3
    assert "event_organization" not in result["activities"]


def test_video_for_animal_shelter_thematic_vs_skill():
    result = classify_project(project(
        title="Создание видеоролика о жизни бездомных животных",
        description="Информационное продвижение приюта для животных.",
        desired_product="Серия видеороликов для приюта бездомных животных",
        categories=["Маркетинг и коммуникации"],
    ))
    assert result["interests"]["animal_welfare"] > 0
    assert result["activities"]["video_production"] >= .85
    assert result["task_interests"]["photo_video"] > .8
    assert "environmental_work" not in result["activities"]
    assert specialty_match(result, "Журналистика")["score"] > specialty_match(result, "Юриспруденция")["score"]


def test_health_app_two_dimensions():
    result = classify_project(project(title="Разработка мобильного приложения для мониторинга здоровья",
                                      categories=["Здравоохранение и ЗОЖ", "Ит-решения"]))
    assert result["activities"]["software_development"] > .8
    assert result["interests"]["health_medicine"] > .3
    assert result["task_interests"]["programming"] > .8


def test_eco_boardgame_education_not_software():
    result = classify_project(project(title="Обучение школьников экологичному образу жизни путем создания обучающей настольной игры",
                                      desired_product="Обучающая игра про раздельный сбор отходов",
                                      categories=["Образование и просвещение", "Экология"]))
    assert result["interests"]["recycling_greening"] > .3
    assert "software_development" not in result["activities"]
    assert "teaching" in result["products"] and "teaching" not in result["activities"]
    assert "content_creation" in result["activities"]


def test_morphology_inflected_phrase():
    result = classify_project(project(title="Организация благотворительных фестивалей для пожилых людей",
                                      description="Помогаем пожилым людям."))
    assert result["interests"]["children_elderly"] > 0
    assert result["activities"]["event_organization"] > 0


def test_no_substring_match():
    result = classify_project(project(title="Сайт организации", description="Сайт существует много лет"))
    assert "software_development" not in result["activities"]


def test_negation():
    result = classify_project(project(description="Не требуется разработка сайта. Создание видеоролика обязательно."))
    assert "software_development" not in result["activities"]
    assert "video_production" in result["activities"]


def test_ambiguous_categories_do_not_force_social_interests():
    for category in ("СВО", "Другое"):
        result = classify_project(project(categories=[category]))
        assert result["interests"] == {}


def test_unknown_categories_are_reported():
    result = classify_project(project(categories=["Неизвестное новое направление"]))
    assert result["unknown_categories"] == ["Неизвестное новое направление"]


def test_unknown_fields_do_not_crash():
    result = classify_project({"id": 11, "title": None, "description": None, "categories": None})
    assert result["project_id"] == 11


def test_django_like_instance_supported():
    src = SimpleNamespace(id=42, title="Создание видеоролика", description="", target_audience=None,
                          desired_product=None, categories=["Культура"])
    assert classify_project(src)["project_id"] == 42
    assert "video_production" in classify_project(src)["activities"]


def test_specialty_normalization():
    assert normalize_specialty("09.03.03 Прикладная информатика") == "прикладная информатика"
    assert normalize_specialty("Программная инженерия") == "программная инженерия"


def test_interests_two_modes_are_different():
    p = classify_project(project(title="Создание видеоролика для приюта для животных", categories=["Маркетинг и коммуникации"]))
    thematic = interest_match(p, ["animal_welfare"], mode="recommendation")
    thematic_selection = interest_match(p, ["animal_welfare"], mode="selection")
    assert thematic["score"] > thematic_selection["score"]
    video_selection = interest_match(p, ["photo_video"], mode="selection")
    assert video_selection["score"] > thematic_selection["score"]


def test_missing_student_data_unknown_not_zero():
    p = classify_project(project(title="Создание видеоролика"))
    assert interest_match(p, None)["score"] is None
    assert specialty_match(p, "Несуществующая специальность")["score"] is None


def test_real_dobro_card_mixed():
    p = classify_project(project(title="Социально-эмоциональное развитие младших подростков",
                                 description="Студенты проводят интервью с педагогами и разрабатывают занятия",
                                 desired_product="Комплект методических материалов и сценарии занятий",
                                 categories=["Образование и просвещение", "Социальные исследования"]))
    assert p["interests"]["teaching_mentoring"] > .3
    assert p["interests"]["research"] > .2
    assert p["activities"]["teaching"] > .7


def test_activity_only_from_description_with_intent():
    p = classify_project(project(description="Проект предполагает разработку чат-бота для записи на мероприятия"))
    assert p["activities"]["software_development"] > 0


def test_result_is_json_serializable():
    import json
    p = classify_project(project(title="Создание видеоролика", categories=["Культура"]))
    assert json.loads(json.dumps(p, ensure_ascii=False))["project_id"] == 99


def test_categories_are_used_even_without_text():
    p = classify_project(project(categories=["Экология", "Юриспруденция"]))
    assert p["interests"]["nature_protection"] > 0
    assert p["interests"]["law_safety"] > 0
    # Категория сама по себе не доказывает конкретные обязанности участника.
    assert p["activities"] == {}


def test_target_audience_does_not_create_activity():
    p = classify_project(project(title="Поддержка семей", target_audience="Разработчики сайта, дизайнеры и программисты"))
    assert p["activities"] == {}


def test_cache_key_invalidation_on_project_edit():
    from studportrait_classifier.django_adapter import project_cache_key
    a = project(title="Создание видеоролика", categories=["Культура"])
    b = dict(a, description="Дополнительная деятельность: разработка сайта")
    assert project_cache_key(a) != project_cache_key(b)
    assert project_cache_key(a) == project_cache_key(dict(a))
