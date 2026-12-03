"""Официальные направления Обучения служением и экспертные тематические предположения.

Идентификаторы и названия направлений извлечены из sl.dobro.ru/catalog на 30.11.2026.
CATEGORY_PRIORS — экспертный маппинг StudPortrait, НЕ данные платформы Добро.рф.
"""

INTEREST_CATEGORIES = {
    "social": ("charity", "children_elderly", "disability_support", "animal_welfare", "humanitarian_aid"),
    "education": ("teaching_mentoring", "career_guidance", "research", "science_popularization"),
    "ecology": ("nature_protection", "recycling_greening", "sustainable_development"),
    "health_sport": ("health_medicine", "psychological_support", "sports", "tourism"),
    "culture": ("music_theatre_cinema", "literature_art", "cultural_heritage", "creative_design"),
    "media": ("photo_video", "journalism_content", "social_media", "advertising_pr"),
    "technology": ("programming", "ai_data", "robotics_engineering", "cybersecurity"),
    "business": ("business_startups", "social_entrepreneurship", "economics_finance", "marketing"),
    "society": ("urban_development", "community_initiatives", "law_safety", "international_cooperation"),
    "events": ("event_organization", "festivals_conferences", "project_management", "emergency_response"),
}
ALL_INTERESTS = frozenset(code for members in INTEREST_CATEGORIES.values() for code in members)

# Реальные ID из структурированного каталога на 30.11.2026
DOBRO_DIRECTIONS = {
    1: "Архитектура",
    2: "Искусство, дизайн",
    3: "Здравоохранение и ЗОЖ",
    4: "Инклюзия",
    5: "Ит-решения",
    6: "Культура",
    7: "Маркетинг и коммуникации",
    8: "Менеджмент и управление проектами",
    9: "Образование и просвещение",
    10: "Решения для развития региона",
    11: "Социальные исследования",
    12: "Технологические решения",
    13: "Урбанистика",
    14: "Экология",
    15: "Юриспруденция",
    16: "Другое",
    34: "СВО",
}

# Малые веса: направление описывает ОБЛАСТЬ проекта, но не конкретную роль студента.
# «Другое» и «СВО» не дают интересов без анализа текста конкретной задачи.
CATEGORY_PRIORS = {
    1: {"urban_development": .43, "creative_design": .28},
    2: {"creative_design": .43, "literature_art": .28},
    3: {"health_medicine": .45, "sports": .20},
    4: {"disability_support": .48},
    5: {"programming": .39, "ai_data": .18, "cybersecurity": .12},
    6: {"cultural_heritage": .35, "literature_art": .28, "music_theatre_cinema": .22},
    7: {"marketing": .41, "advertising_pr": .35, "social_media": .16},
    8: {"project_management": .48},
    9: {"teaching_mentoring": .40, "science_popularization": .22},
    10: {"community_initiatives": .31, "urban_development": .25},
    11: {"research": .44},
    12: {"robotics_engineering": .27, "programming": .12},
    13: {"urban_development": .48},
    14: {"nature_protection": .43, "sustainable_development": .29, "recycling_greening": .16},
    15: {"law_safety": .50},
    16: {},
    34: {},
}

NAME_TO_ID = {name.casefold(): id_ for id_, name in DOBRO_DIRECTIONS.items()}
NAME_TO_ID.update({"ит-решения": 5, "it-решения": 5, "it решения": 5, "ит решения": 5})


def direction_id(value: str | int) -> int | None:
    """Определяет официальный ID по названию или идентификатору, если он известен."""
    if isinstance(value, int):
        return value if value in DOBRO_DIRECTIONS else None
    if not isinstance(value, str):
        return None
    key = " ".join(value.strip().casefold().split())
    if key.isdigit():
        return direction_id(int(key))
    return NAME_TO_ID.get(key)


def validate_catalog() -> None:
    assert len(INTEREST_CATEGORIES) == 10
    assert len(ALL_INTERESTS) == 40
    assert len(DOBRO_DIRECTIONS) == 17
    assert set(CATEGORY_PRIORS) == set(DOBRO_DIRECTIONS)
    assert all(0 <= weight <= 1 for mapping in CATEGORY_PRIORS.values() for weight in mapping.values())
    assert all(code in ALL_INTERESTS for mapping in CATEGORY_PRIORS.values() for code in mapping)
