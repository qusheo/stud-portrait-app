"""Регрессионные тесты v1.2: дополнения словарей по выборочной проверке реальных карточек."""
from studportrait_classifier import classify_project


def project(title="", description="", desired_product="", categories=(), target_audience=""):
    return {"id": 1, "title": title, "description": description, "desired_product": desired_product,
            "categories": list(categories), "target_audience": target_audience}


def test_video_instructions_are_video_production():
    # Карточка 5957: «адаптированные видео-инструкции», «серия обучающих роликов»
    result = classify_project(project(
        title="Путь к самостоятельности: создаём адаптированные видео-инструкции по базовым бытовым навыкам",
        desired_product="Серия из 6-8 обучающих роликов по 1-2 минуты с крупными титрами",
    ))
    assert "video_production" in result["activities"]


def test_online_game_is_software_development():
    # Карточка 6295: «Разработка онлайн игры», продукт «Онлайн-игра (браузерная или мобильная)»
    result = classify_project(project(
        title="Разработка онлайн игры для вовлечения молодежи в добровольчество",
        desired_product="Онлайн-игра (браузерная или мобильная) с геймифицированной механикой",
    ))
    assert "software_development" in result["activities"]


def test_board_game_is_teaching_product_not_software():
    # Карточка 5807: настольная игра не является разработкой ПО
    result = classify_project(project(
        title="Разработка для школьников настольной игры по истории родного края",
        desired_product="Настольная игра с краеведческим материалом",
    ))
    assert "software_development" not in result["activities"]
    assert "teaching" in result["products"] and "teaching" not in result["activities"]
    assert "content_creation" in result["activities"]


def test_banner_and_cover_are_graphic_design():
    # Карточки 6353 («Разработка баннера») и 5539 («Обложка группы»)
    banner = classify_project(project(
        title="Разработка баннера по молодёжной политике",
        desired_product="Готовый баннер, финальный макет для печати",
    ))
    assert "graphic_design" in banner["activities"]

    cover = classify_project(project(
        title="Редизайн группы федерации самбо",
        desired_product="Обложка группы, комплект шаблонов для фото-постов",
    ))
    assert "graphic_design" in cover["activities"]


def test_digital_services_adoption_is_not_software_development():
    # Карточка 4817: «освоение цифровых сервисов» — использование, а не разработка
    result = classify_project(project(
        title="Разработка информационной поддержки ко дню добровольчества с освоением цифровых сервисов",
    ))
    assert "software_development" not in result["activities"]


def test_site_on_platform_is_software_development():
    # Карточка 6264: «Сайт на бесплатной, открытой платформе»
    result = classify_project(project(
        title="Математический справочник-тренажёр",
        desired_product="Сайт на бесплатной, открытой платформе. Удобный для быстрого поиска.",
    ))
    assert "software_development" in result["activities"]


def test_travel_guide_is_tourism():
    # Карточка 5011: цифровой путеводитель для самостоятельных путешествий
    result = classify_project(project(
        title="Создание цифрового путеводителя для самостоятельных путешествий",
        desired_product="Путеводитель с базой туристических объектов и достопримечательностей",
    ))
    assert result["interests"].get("tourism", 0) > 0


def test_legal_guide_does_not_become_tourism():
    # «Правовой путеводитель» не должен давать tourism
    result = classify_project(project(
        title="Правовой путеводитель по льготам для семей",
        desired_product="Правовой путеводитель, печатная брошюра",
    ))
    assert "tourism" not in result["interests"]


def test_tax_literacy_is_law_safety():
    # Карточка 6101: налоговая грамотность и налоговое законодательство
    result = classify_project(project(
        title="Налоговая вахта: помощь гражданам по вопросам налогообложения",
        description="Повышение налоговой грамотности. Ориентация в вопросах налогового законодательства.",
    ))
    assert result["interests"].get("law_safety", 0) > 0


def test_social_media_publication_content():
    # Карточка 6035: контент для публикации в социальных сетях
    result = classify_project(project(
        desired_product="Информационный и просветительский контент для публикации в социальных сетях",
    ))
    assert "content_creation" in result["activities"]
    assert result["interests"].get("social_media", 0) > 0


def test_design_project_product():
    # Карточка 6416: «Комплексный дизайн-проект образовательной среды»
    result = classify_project(project(
        title="Дизайн-проект образовательной среды",
        desired_product="Комплексный дизайн-проект: концептуальное и планировочные решения",
    ))
    assert "graphic_design" in result["activities"]
