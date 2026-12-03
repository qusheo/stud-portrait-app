"""Компонентные оценки соответствия студента проекту Добро.рф.

Интересы и специальность считаются классификатором studportrait_classifier,
М-Ц-К — существующими правилами пресета/карты типов проектов. None-компоненты
не считаются нулём: веса нормализуются среди доступных оценок.
"""
from django.db import connection

from studportrait_classifier import interest_match, specialty_match
from studportrait_classifier.catalog import INTEREST_CATEGORIES

from ...models import Specialties

# Код интереса -> группа интересов (ключи PROJECT_TYPE_RSV)
_INTEREST_TO_CATEGORY = {
    code: category
    for category, codes in INTEREST_CATEGORIES.items()
    for code in codes
}


def combine_scores(
    components: dict[str, float | None],
    weights: dict[str, float],
) -> tuple[float | None, float]:
    """Сводит известные компоненты 0..1 с нормализацией весов.

    Возвращает (score или None, coverage) — доля весов доступных компонент.
    """
    available = [
        (score, weights[name])
        for name, score in components.items()
        if score is not None and name in weights
    ]
    coverage = sum(weight for _, weight in available)
    if not available or coverage <= 0:
        return None, 0.0

    total = sum(score * weight for score, weight in available) / coverage
    return round(total, 4), round(coverage, 4)


def fetch_interest_codes_map(participant_ids) -> dict[int, list[str]]:
    """Коды интересов студентов одним запросом: participant_id -> [interest_code]."""
    ids = list(participant_ids)
    if not ids:
        return {}

    result = {}
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT participant_id, interest_code
            FROM participant_interests
            WHERE participant_id = ANY(%s)
            """,
            [ids],
        )
        for participant_id, code in cursor.fetchall():
            result.setdefault(participant_id, []).append(code)
    return result


def fetch_specialty_names_map(specialty_ids) -> dict[int, str]:
    """Названия специальностей одним запросом: spec_id -> spec_name."""
    ids = [spec_id for spec_id in set(specialty_ids) if spec_id]
    if not ids:
        return {}

    return dict(
        Specialties.objects
        .filter(spec_id__in=ids)
        .values_list("spec_id", "spec_name")
    )


def project_component_scores(
    profile: dict,
    interest_codes: list[str] | None,
    specialty_name: str | None,
    *,
    mode: str,
) -> dict:
    """Независимые оценки по интересам и специальности для профиля проекта."""
    return {
        "interests": interest_match(profile, interest_codes, mode=mode),
        "specialty": specialty_match(profile, specialty_name),
    }


def project_type_from_profile(profile: dict) -> str | None:
    """Доминирующая группа интересов проекта — ключ PROJECT_TYPE_RSV.

    Берётся сильнейший тематический интерес профиля; без интересов — None.
    """
    interests = profile.get("interests") or {}
    if not interests:
        return None

    top_code = max(interests, key=interests.get)
    return _INTEREST_TO_CATEGORY.get(top_code)
