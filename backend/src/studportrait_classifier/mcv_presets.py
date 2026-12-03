"""Экспертные редактируемые пресеты К–М–Ц для проектов Добро.рф.

Пресет заполняет форму подбора и не является измеренной характеристикой проекта.
Он НЕ делает требования обязательными и НЕ заменяет отредактированный payload.

Источники:
1) официальные категории ServiceLearningProject.categories;
2) признаки деятельности/тематики из studportrait_classifier v1.1.

Пороги: 400 = не ниже среднего (не демотиватор / не низкая значимость);
         600 = высокая выраженность.
Неуказанные показатели НЕ фильтруются и НЕ считаются равными нулю.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .catalog import ALL_INTERESTS, DOBRO_DIRECTIONS, direction_id
from .lexicon import ACTIVITY_PHRASES


# Полный закрытый перечень кодов РСВ из фронтенда StudPortrait.
COMPETENCY_CODES = frozenset({
    "res_comp_info_analysis", "res_comp_planning", "res_comp_result_orientation",
    "res_comp_stress_resistance", "res_comp_partnership", "res_comp_rules_compliance",
    "res_comp_self_development", "res_comp_leadership", "res_comp_emotional_intel",
    "res_comp_client_focus", "res_comp_communication", "res_comp_passive_vocab",
})

MOTIVATOR_CODES = frozenset({
    "res_mot_autonomy", "res_mot_altruism", "res_mot_challenge", "res_mot_salary",
    "res_mot_career", "res_mot_creativity", "res_mot_relationships",
    "res_mot_recognition", "res_mot_affiliation", "res_mot_self_development",
    "res_mot_purpose", "res_mot_cooperation", "res_mot_stability",
    "res_mot_tradition", "res_mot_management", "res_mot_work_conditions",
})

VALUE_CODES = frozenset({
    "res_val_honesty_justice", "res_val_humanism", "res_val_patriotism",
    "res_val_family", "res_val_health", "res_val_environment",
})

THRESHOLDS = frozenset({400, 600})
PRESET_VERSION = "1.0.0"
# У classifier v1.1 признаки активности из описания получают 0.61,
# из названия 0.94, желаемого продукта 0.89/0.92.
MIN_ACTIVITY_SIGNAL = 0.60
# Тематические нормы используем лишь при заметном текстовом подтверждении,
# а НЕ по одной широкой категории (CATEGORY_PRIORS обычно <= 0.50).
MIN_TOPIC_SIGNAL = 0.72
# Сильный сигнал из названия или желаемого результата; для слабого сигнала
# высокие пороги понижаются до 400, чтобы не отсеять кандидатов по контексту.
STRONG_ACTIVITY_SIGNAL = 0.85


def _preset(*, c: dict[str, int] | None = None,
            m: dict[str, int] | None = None,
            v: dict[str, int] | None = None) -> dict[str, dict[str, int]]:
    """Создаёт пресет с полными кодами РСВ, проверяя входные суффиксы."""
    result = {}
    for key, prefix, source, allowed in (
        ("competencies", "res_comp_", c, COMPETENCY_CODES),
        ("motivators", "res_mot_", m, MOTIVATOR_CODES),
        ("values", "res_val_", v, VALUE_CODES),
    ):
        full = {prefix + code: level for code, level in (source or {}).items()}
        unknown = set(full).difference(allowed)
        if unknown:
            raise ValueError(f"Недопустимые коды в {key}: {sorted(unknown)}")
        bad = {code: level for code, level in full.items() if level not in THRESHOLDS}
        if bad:
            raise ValueError(f"Недопустимые уровни в {key}: {bad}")
        result[key] = full
    return result


# 17 реальных категорий Добро.рф. ID соответствуют DOBRO_DIRECTIONS.
# Это только начальные, преимущественно мягкие (400) требования.
# «Другое» и «СВО» не предполагают универсального психометрического профиля.
CATEGORY_MCV_PRESETS = {
    1: _preset(  # Архитектура
        c={"info_analysis": 400, "planning": 400, "result_orientation": 400},
        m={"creativity": 400, "challenge": 400}),
    2: _preset(  # Искусство, дизайн
        c={"result_orientation": 400},
        m={"creativity": 400, "autonomy": 400}),
    3: _preset(  # Здравоохранение и ЗОЖ
        c={"info_analysis": 400, "rules_compliance": 400},
        m={"purpose": 400}, v={"health": 400}),
    4: _preset(  # Инклюзия
        c={"emotional_intel": 400, "client_focus": 400, "communication": 400},
        m={"cooperation": 400, "altruism": 400}, v={"humanism": 400}),
    5: _preset(  # Ит-решения
        c={"info_analysis": 400, "planning": 400, "result_orientation": 400},
        m={"challenge": 400, "self_development": 400}),
    6: _preset(  # Культура
        c={"communication": 400, "result_orientation": 400},
        m={"creativity": 400}),
    7: _preset(  # Маркетинг и коммуникации
        c={"communication": 400, "client_focus": 400, "info_analysis": 400},
        m={"creativity": 400, "cooperation": 400}),
    8: _preset(  # Менеджмент и управление проектами
        c={"planning": 400, "result_orientation": 400, "communication": 400},
        m={"management": 400, "cooperation": 400}),
    9: _preset(  # Образование и просвещение
        c={"communication": 400, "info_analysis": 400, "emotional_intel": 400},
        m={"purpose": 400, "self_development": 400}),
    10: _preset(  # Решения для развития региона
        c={"planning": 400, "communication": 400, "info_analysis": 400},
        m={"purpose": 400, "cooperation": 400}),
    11: _preset(  # Социальные исследования
        c={"info_analysis": 400, "planning": 400, "communication": 400},
        m={"challenge": 400, "self_development": 400}),
    12: _preset(  # Технологические решения
        c={"info_analysis": 400, "planning": 400, "result_orientation": 400},
        m={"challenge": 400, "creativity": 400}),
    13: _preset(  # Урбанистика
        c={"planning": 400, "info_analysis": 400, "communication": 400},
        m={"creativity": 400, "purpose": 400}),
    14: _preset(  # Экология
        c={"info_analysis": 400, "result_orientation": 400},
        m={"purpose": 400}, v={"environment": 400}),
    15: _preset(  # Юриспруденция
        c={"info_analysis": 400, "rules_compliance": 400, "communication": 400},
        v={"honesty_justice": 400}),
    16: _preset(),  # Другое
    34: _preset(),  # СВО: тематика без автоматического вывода патриотизма/мотиваторов
}


# 19 реальных кодов ACTIVITIES из классификатора v1.1.
# Признаки действий обычно информативнее широкой официальной категории.
ACTIVITY_MCV_PRESETS = {
    "software_development": _preset(
        c={"info_analysis": 400, "planning": 400, "result_orientation": 400},
        m={"challenge": 400, "self_development": 400}),
    "graphic_design": _preset(
        c={"result_orientation": 400}, m={"creativity": 600, "autonomy": 400}),
    "video_production": _preset(
        c={"result_orientation": 400, "communication": 400},
        m={"creativity": 400, "cooperation": 400}),
    "content_creation": _preset(
        c={"communication": 400, "passive_vocab": 400, "result_orientation": 400},
        m={"creativity": 400}),
    "social_media_management": _preset(
        c={"communication": 400, "client_focus": 400, "planning": 400},
        m={"creativity": 400, "cooperation": 400}),
    "research_methods": _preset(
        c={"info_analysis": 600, "planning": 400, "communication": 400, "self_development": 400},
        m={"challenge": 400, "self_development": 400}),
    "data_analysis": _preset(
        c={"info_analysis": 600, "planning": 400}, m={"challenge": 400}),
    "ai_development": _preset(
        c={"info_analysis": 600, "result_orientation": 400, "self_development": 400},
        m={"challenge": 600, "creativity": 400}),
    "teaching": _preset(
        c={"communication": 600, "emotional_intel": 400, "planning": 400,
           "client_focus": 400},
        m={"purpose": 400, "self_development": 400}),
    "event_organization": _preset(
        c={"planning": 600, "communication": 400,
           "stress_resistance": 400, "result_orientation": 400},
        m={"cooperation": 400, "challenge": 400}),
    "legal_work": _preset(
        c={"info_analysis": 600, "rules_compliance": 400, "communication": 400},
        v={"honesty_justice": 400}),
    "engineering": _preset(
        c={"info_analysis": 400, "planning": 400,
           "result_orientation": 400, "rules_compliance": 400},
        m={"challenge": 400}),
    "psychological_work": _preset(
        c={"emotional_intel": 600, "client_focus": 400, "communication": 400},
        m={"altruism": 400, "purpose": 400}, v={"humanism": 400}),
    "environmental_work": _preset(
        c={"info_analysis": 400, "result_orientation": 400},
        m={"purpose": 400}, v={"environment": 600}),
    "marketing_pr": _preset(
        c={"communication": 600, "client_focus": 400, "info_analysis": 400},
        m={"creativity": 400, "cooperation": 400}),
    "project_management": _preset(
        c={"planning": 600, "leadership": 400, "communication": 400,
           "stress_resistance": 400, "result_orientation": 400},
        m={"management": 400, "cooperation": 400}),
    "finance_analysis": _preset(
        c={"info_analysis": 600, "rules_compliance": 400}, m={"challenge": 400}),
    "health_education": _preset(
        c={"communication": 400, "info_analysis": 400, "client_focus": 400},
        m={"purpose": 400}, v={"health": 400}),
    "sport_training": _preset(
        c={"result_orientation": 400, "partnership": 400,
           "stress_resistance": 400},
        m={"challenge": 400}, v={"health": 400}),
    "cybersecurity_work": _preset(
        c={"info_analysis": 600, "rules_compliance": 400,
           "stress_resistance": 400},
        m={"challenge": 400}),
}


# Небольшие тематические уточнения. Категории недостаточно: нужен сильный
# текстовый сигнал из title/desired_product/description (см. _topic_evidence).
TOPIC_MCV_PRESETS = {
    "charity": _preset(m={"altruism": 400, "purpose": 400}),
    "children_elderly": _preset(m={"altruism": 400, "purpose": 400}, v={"humanism": 400}),
    "disability_support": _preset(m={"altruism": 400}, v={"humanism": 400}),
    "animal_welfare": _preset(m={"altruism": 400, "purpose": 400}),
    "humanitarian_aid": _preset(m={"altruism": 400, "purpose": 400}, v={"humanism": 400}),
    "nature_protection": _preset(v={"environment": 400}),
    "recycling_greening": _preset(v={"environment": 400}),
    "sustainable_development": _preset(v={"environment": 400}),
    "health_medicine": _preset(v={"health": 400}),
    "psychological_support": _preset(v={"humanism": 400}),
    "law_safety": _preset(v={"honesty_justice": 400}),
    "community_initiatives": _preset(m={"purpose": 400, "cooperation": 400}),
    "science_popularization": _preset(m={"purpose": 400, "self_development": 400}),
    "emergency_response": _preset(
        c={"stress_resistance": 400, "rules_compliance": 400},
        m={"altruism": 400}),
}


def _project_categories(project: Any) -> list[str | int]:
    categories = project.get("categories") if isinstance(project, Mapping) else getattr(project, "categories", None)
    if not isinstance(categories, (list, tuple, set)):
        return []
    return list(categories)


def _merge(result: dict[str, dict[str, int]], part: dict[str, dict[str, int]],
           *, strong_allowed: bool = True) -> None:
    for dimension, values in part.items():
        for code, threshold in values.items():
            # Описание даёт лишь предварительный сигнал. Высокое требование
            # выставляем, только когда деятельность подтверждена достаточно сильно.
            level = threshold if strong_allowed else min(threshold, 400)
            result[dimension][code] = max(result[dimension].get(code, 0), level)


def _topic_evidence(profile: dict, interest_code: str) -> bool:
    """Не применять тематические правила по одной категории или action->interest."""
    entries = profile.get("evidence", {}).get(f"interest:{interest_code}", [])
    return any(
        item.get("source") in ("title", "desired_product", "description", "goal", "tasks")
        and isinstance(item.get("strength"), (int, float))
        and item["strength"] >= MIN_TOPIC_SIGNAL
        for item in entries
    )


def build_project_mcv_preset(
    project: Any, profile: dict | None = None, *, include_topic_rules: bool = False
) -> dict[str, dict[str, int]]:
    """Предлагает значения для редактируемой формы отбора студентов.

    Передайте `profile=classify_project_cached(project)` из Django.
    Без профиля классификация выполняется синхронно один раз.
    Функция НЕ записывает данные в БД, НЕ меняет project/profile.
    Тематические мотиваторы и ценности по умолчанию отключены: упоминание
    приюта не означает, что для создания видеоролика нужен альтруизм.
    """
    if profile is None:
        from .core import classify_project
        profile = classify_project(project)

    result = _preset()

    for category in _project_categories(project):
        code = direction_id(category)
        if code is not None:
            _merge(result, CATEGORY_MCV_PRESETS[code])

    for activity, score in (profile.get("activities") or {}).items():
        if score >= MIN_ACTIVITY_SIGNAL and activity in ACTIVITY_MCV_PRESETS:
            _merge(result, ACTIVITY_MCV_PRESETS[activity],
                   strong_allowed=score >= STRONG_ACTIVITY_SIGNAL)

    if include_topic_rules:
        for topic, score in (profile.get("interests") or {}).items():
            if (score >= MIN_TOPIC_SIGNAL and topic in TOPIC_MCV_PRESETS
                    and _topic_evidence(profile, topic)):
                _merge(result, TOPIC_MCV_PRESETS[topic], strong_allowed=False)

    # Порядок стабилен для тестов/JSON и пригоден для diff фронтенда.
    return {dimension: dict(sorted(values.items())) for dimension, values in result.items()}


def validate_mcv_presets() -> None:
    """Проверяет все соответствия текущей версии словарей."""
    if set(CATEGORY_MCV_PRESETS) != set(DOBRO_DIRECTIONS):
        raise ValueError("Не все категории Добро.рф включены в пресеты")
    if set(ACTIVITY_MCV_PRESETS) != set(ACTIVITY_PHRASES):
        raise ValueError("Пресеты видов деятельности расходятся с lexicon.py")
    if not set(TOPIC_MCV_PRESETS).issubset(ALL_INTERESTS):
        raise ValueError("Неизвестный код интереса в тематических пресетах")
    for group in (CATEGORY_MCV_PRESETS, ACTIVITY_MCV_PRESETS, TOPIC_MCV_PRESETS):
        for part in group.values():
            for dimension, allowed in (
                ("competencies", COMPETENCY_CODES),
                ("motivators", MOTIVATOR_CODES),
                ("values", VALUE_CODES),
            ):
                for key, level in part[dimension].items():
                    if key not in allowed or level not in THRESHOLDS:
                        raise ValueError(f"Ошибка в {dimension}: {key}={level}")


validate_mcv_presets()
