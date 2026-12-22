"""Экспертная карта специальность → предположительные виды деятельности.

Эти соответствия НЕ доказывают владение навыком; они только добавляют слабый
сигнал профильной подготовки. Заполнить/уточнить реальными кодами ОКСО/ФГОС.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable

from .lexicon import ACTIVITY_NAMES

# «Другое» используется только для фильтра специальностей в свободном поиске.
OTHER_SPECIALTY = "other"
SPECIALTY_ACTIVITY_NAMES = {**ACTIVITY_NAMES, OTHER_SPECIALTY: "Другое"}

# Нормализованные имена, не произвольное частичное совпадение.
SPECIALTY_ACTIVITIES = {
    "прикладная информатика": {"software_development": .85, "data_analysis": .60},
    "программная инженерия": {"software_development": .95, "cybersecurity_work": .35},
    "информатика и вычислительная техника": {"software_development": .75, "engineering": .65},
    "информационная безопасность": {"cybersecurity_work": .95, "software_development": .40},
    "бизнес информатика": {"software_development": .65, "data_analysis": .65, "project_management": .45},
    "педагогическое образование": {"teaching": .95, "research_methods": .35},
    "психология": {"psychological_work": .90, "research_methods": .65},
    "социология": {"research_methods": .95, "data_analysis": .65},
    "дизайн": {"graphic_design": .95, "video_production": .45},
    "графический дизайн": {"graphic_design": .98, "content_creation": .50},
    "журналистика": {"content_creation": .95, "video_production": .70, "social_media_management": .65},
    "реклама и связи с общественностью": {"marketing_pr": .95, "social_media_management": .80, "content_creation": .65},
    "маркетинг": {"marketing_pr": .95, "research_methods": .45},
    "менеджмент": {"project_management": .90, "event_organization": .55},
    "государственное и муниципальное управление": {"project_management": .70, "research_methods": .45},
    "экология и природопользование": {"environmental_work": .95, "research_methods": .55},
    "биология": {"environmental_work": .60, "research_methods": .70},
    "юриспруденция": {"legal_work": .98, "research_methods": .35},
    "лечебное дело": {"health_education": .85, "research_methods": .50},
    "сестринское дело": {"health_education": .80, "research_methods": .30},
    "физическая культура": {"sport_training": .95, "teaching": .35},
    "социальная работа": {"psychological_work": .45, "research_methods": .50, "event_organization": .25},
    "экономика": {"finance_analysis": .90, "data_analysis": .65, "research_methods": .50},
    "финансы и кредит": {"finance_analysis": .95, "data_analysis": .50},
    "архитектура": {"graphic_design": .65, "engineering": .65},
    "строительство": {"engineering": .90, "project_management": .55},
    "робототехника": {"engineering": .98, "software_development": .50},

    # Реальные специальности из БД StudPortrait (таблица specialties, по убыванию покрытия)
    "нефтегазовое дело": {"engineering": .85, "research_methods": .35},
    "экономическая безопасность": {"finance_analysis": .80, "data_analysis": .55, "legal_work": .35},
    "педиатрия": {"health_education": .85, "research_methods": .50},
    "информационные системы и технологии": {"software_development": .75, "data_analysis": .60},
    "стоматология": {"health_education": .85, "research_methods": .40},
    "техносферная безопасность": {"engineering": .60, "legal_work": .30},
    "лингвистика": {"content_creation": .60, "teaching": .50},
    "химия": {"research_methods": .70},
    "математическое обеспечение и администрирование информационных систем": {"software_development": .85, "data_analysis": .55},
    "агроинженерия": {"engineering": .85, "environmental_work": .40},
    "химическая технология": {"research_methods": .55, "engineering": .40},
    "филология": {"content_creation": .65, "teaching": .45},
    "землеустройство и кадастры": {"engineering": .50, "research_methods": .40},
    "специальное образование": {"teaching": .90, "psychological_work": .50},
    "информационные системы и программирование": {"software_development": .90},
    "туризм": {"event_organization": .50, "marketing_pr": .35},
    "судебная и прокурорская деятельность": {"legal_work": .95},
    "правовое обеспечение национальной безопасности": {"legal_work": .90},
    "строительство и эксплуатация зданий и сооружений": {"engineering": .85, "project_management": .40},
    "ветеринария": {"health_education": .50, "environmental_work": .45, "research_methods": .40},
    "история": {"research_methods": .70, "teaching": .35},
    "электроэнергетика и электротехника": {"engineering": .85},
    "нефтегазовые техника и технологии": {"engineering": .85},
    "фармация": {"health_education": .60, "research_methods": .40},
    "международные отношения": {"research_methods": .40, "content_creation": .30},
    "таможенное дело": {"legal_work": .60, "finance_analysis": .40},
    "картография и геоинформатика": {"data_analysis": .60, "engineering": .40},
    "автоматизация технологических процессов и производств": {"engineering": .80, "software_development": .40},
    "преподавание в начальных классах": {"teaching": .95},
    "география": {"research_methods": .50, "environmental_work": .35},
    "биоинженерия и биоинформатика": {"data_analysis": .60, "research_methods": .60},
    "системный анализ и управление": {"data_analysis": .60, "project_management": .50},
    "экономика и бухгалтерский учет": {"finance_analysis": .85},
    "зарубежное регионоведение": {"research_methods": .40},
    "мехатроника и робототехника": {"engineering": .95, "software_development": .45},
    "прикладная геология": {"research_methods": .50, "engineering": .40},
    "прикладная математика и информатика": {"software_development": .70, "data_analysis": .70},
    "машиностроение": {"engineering": .90},
    "информационная безопасность автоматизированных систем": {"cybersecurity_work": .90, "software_development": .35},
    "торговое дело": {"marketing_pr": .60, "finance_analysis": .40},
    "общая врачебная практика": {"health_education": .85},
    "физическая культура и спорт": {"sport_training": .95},
    "физика": {"research_methods": .65},
    "техническая физика": {"research_methods": .55, "engineering": .45},
    "инноватика": {"project_management": .55, "marketing_pr": .40},
    "дошкольное образование": {"teaching": .90},
    "компьютерная безопасность": {"cybersecurity_work": .95},
    "медиакоммуникации": {"content_creation": .80, "social_media_management": .70},
    "ландшафтная архитектура": {"graphic_design": .55, "environmental_work": .45},
    "учитель иностранного языка": {"teaching": .95},
    "экономика и управление": {"finance_analysis": .70, "project_management": .50},
    "терапия": {"health_education": .85},
    "психолого педагогическое образование": {"teaching": .70, "psychological_work": .60},
    "клиническая психология": {"psychological_work": .90, "research_methods": .55},
    "дизайн архитектурной среды": {"graphic_design": .80, "engineering": .40},
    "управление персоналом": {"project_management": .60, "psychological_work": .35},
    "педагогика дополнительного образования": {"teaching": .85},
    "бухгалтерский учет анализ и аудит": {"finance_analysis": .90},
    "финансы": {"finance_analysis": .90},
    "программирование в компьютерных системах": {"software_development": .90},
    "социология и социальная работа": {"research_methods": .60, "psychological_work": .40},
    "графика": {"graphic_design": .80, "content_creation": .40},
    "техника и искусство фотографии": {"video_production": .60, "content_creation": .50},
    "реклама": {"marketing_pr": .90},
    "история и археология": {"research_methods": .60},
    "мехатроника и мобильная робототехника": {"engineering": .95, "software_development": .40},
    "геология": {"research_methods": .55, "engineering": .35},
    "маркшейдерское дело": {"engineering": .60, "research_methods": .40},
    "горное дело": {"engineering": .80, "research_methods": .35},
    "агрономия": {"environmental_work": .60, "research_methods": .45},
    "садоводство": {"environmental_work": .60},
    "лесное дело": {"environmental_work": .65},
    "зоотехния": {"environmental_work": .45, "research_methods": .40},
    "гостиничное дело": {"event_organization": .45, "marketing_pr": .35},
    "сервис": {"event_organization": .40, "marketing_pr": .30},
    "сервис и туризм": {"event_organization": .50, "marketing_pr": .35},
    "банковское дело": {"finance_analysis": .90},
    "право и судебное администрирование": {"legal_work": .85},
    "право и организация социального обеспечения": {"legal_work": .70, "psychological_work": .30},
    "правоохранительная деятельность": {"legal_work": .80},
    "организация работы с молодежью": {"event_organization": .55, "teaching": .40},
    "социально культурная деятельность": {"event_organization": .60, "content_creation": .35},
    "педагогика и психология": {"teaching": .70, "psychological_work": .55},
    "коррекционная педагогика в начальном образовании": {"teaching": .90, "psychological_work": .50},
    "образование и педагогические науки": {"teaching": .85, "research_methods": .40},
    "социальная педагогика": {"teaching": .65, "psychological_work": .45},
    "профессиональное обучение": {"teaching": .85},
    "педагогика и психология девиантного поведения": {"psychological_work": .70, "teaching": .50},
    "акушерское дело": {"health_education": .80},
    "младшая медицинская сестра по уходу за больными": {"health_education": .75},
    "лечебная физкультура и спортивная медицина": {"sport_training": .70, "health_education": .55},
    "агрохимия и агропочвоведение": {"environmental_work": .55, "research_methods": .45},
    "математика": {"research_methods": .60, "data_analysis": .40},
    "наземные транспортно технологические средства": {"engineering": .70},
    "разработка и эксплуатация нефтяных и газовых месторождений": {"engineering": .85},
    "теплоэнергетика и теплотехника": {"engineering": .80},
    "технология геологической разведки": {"research_methods": .50, "engineering": .40},
    "стандартизация и метрология": {"research_methods": .45, "engineering": .35},
    "монтаж наладка и эксплуатация электрооборудования промышленных и гражданских зданий": {"engineering": .80},
    "прикладная геодезия": {"engineering": .50, "data_analysis": .35},
    "ветеринарно-санитарная экспертиза": {"research_methods": .45, "health_education": .40},
    "приборостроение": {"engineering": .80},
    "энерго и ресурсосберегающие процессы в химической технологии нефтехимии и биотехнологии": {"engineering": .60, "environmental_work": .40},
    "технология лесозаготовительных и деревоперерабатывающих производств": {"engineering": .60, "environmental_work": .35},
    "строительство уникальных зданий и сооружений": {"engineering": .85},
    "материаловедение и технологии материалов": {"engineering": .50, "research_methods": .50},
    "механика и математическое моделирование": {"research_methods": .55, "engineering": .45, "data_analysis": .35},
    "строительство и эксплуатация инженерных сооружений": {"engineering": .85},
    "строительство и эксплуатация автомобильных дорог и аэродромов": {"engineering": .85},
    "стоматология общей практики": {"health_education": .80},
}

# Для неоднозначных локальных названий специальностей сознательно нет fuzzy-поиска.
# Коды ОКСО из реальных значений specialties.spec_name в БД StudPortrait.
SPECIALTY_ALIASES = {
    "09.03.03": "прикладная информатика",
    "09.03.04": "программная инженерия",
    "09.03.01": "информатика и вычислительная техника",
    "10.03.01": "информационная безопасность",
    "38.03.05": "бизнес информатика",
    "44.03.01": "педагогическое образование",
    "44.03.05": "педагогическое образование",
    "37.03.01": "психология",
    "39.03.01": "социология",
    "54.03.01": "дизайн",
    "42.03.02": "журналистика",
    "42.03.01": "реклама и связи с общественностью",
    "38.03.02": "менеджмент",
    "38.03.04": "государственное и муниципальное управление",
    "05.03.06": "экология и природопользование",
    "40.03.01": "юриспруденция",
    "49.03.01": "физическая культура",
    "31.05.01": "лечебное дело",
    "38.03.01": "экономика",

    # Реальные коды из БД StudPortrait
    "09.03.02": "информационные системы и технологии",
    "09.02.07": "информационные системы и программирование",
    "02.03.03": "математическое обеспечение и администрирование информационных систем",
    "15.03.06": "мехатроника и робототехника",
    "45.03.02": "лингвистика",
    "45.04.02": "лингвистика",
    "45.03.01": "филология",
    "45.03.04": "лингвистика",
    "46.03.01": "история",
    "41.03.01": "зарубежное регионоведение",
    "41.03.05": "международные отношения",
    "37.05.01": "клиническая психология",
    "37.04.01": "психология",
    "44.03.02": "психолого педагогическое образование",
    "44.03.03": "специальное образование",
    "44.03.04": "профессиональное обучение",
    "44.04.01": "педагогическое образование",
    "44.02.01": "дошкольное образование",
    "43.03.02": "туризм",
    "40.05.04": "судебная и прокурорская деятельность",
    "36.05.01": "ветеринария",
    "38.05.02": "таможенное дело",
    "05.04.06": "экология и природопользование",
    "05.03.02": "география",
    "05.03.03": "картография и геоинформатика",
    "06.03.01": "биология",
    "21.03.02": "землеустройство и кадастры",
    "27.03.05": "инноватика",
    "35.03.03": "агрохимия и агропочвоведение",
    "35.03.04": "агрономия",
    "35.03.06": "агроинженерия",
    "35.03.07": "агроинженерия",
    "35.03.08": "биология",
    "35.03.10": "ландшафтная архитектура",
    "36.03.02": "зоотехния",
    "10.05.01": "компьютерная безопасность",
    "10.05.03": "информационная безопасность автоматизированных систем",
    "16.03.01": "техническая физика",
    "20.02.01": "экология и природопользование",
    "01.03.01": "математика",
    "03.03.02": "физика",
    "04.03.01": "химия",
}


def normalize_specialty(value: str | None) -> str:
    if not value:
        return ""
    source = str(value).casefold().replace("ё", "е").strip()
    match = re.match(r"^(\d{2}\.\d{2}\.\d{2})\b", source)
    if match and match.group(1) in SPECIALTY_ALIASES:
        return SPECIALTY_ALIASES[match.group(1)]
    # Не удаляем квалификаторы вроде «инженерия»: они содержательно различают специальности.
    source = re.sub(r"\s*\([^)]*\)\s*", " ", source)
    source = re.sub(r"[^\w\s-]", " ", source).replace("-", " ")
    return " ".join(source.split())


def specialty_activities(specialty: str | None) -> dict[str, float] | None:
    """None означает неизвестную специальность, а не нулевые способности студента."""
    entry = SPECIALTY_ACTIVITIES.get(normalize_specialty(specialty))
    return dict(entry) if entry is not None else None


def specialty_ids_by_activity(specialties: Iterable[tuple[int | None, str | None]]) -> dict[str, set[int]]:
    """Группирует указанные специальности, включая отсутствующие в карте подготовки."""
    groups = defaultdict(set)
    for specialty_id, name in specialties:
        if specialty_id is None or not name or not name.strip():
            continue
        for activity in specialty_activities(name) or (OTHER_SPECIALTY,):
            groups[activity].add(specialty_id)
    return dict(groups)
