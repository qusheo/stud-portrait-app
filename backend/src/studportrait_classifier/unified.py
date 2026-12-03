"""Единая классификация карточки Добро.рф, паспорта и произвольной темы."""

from collections.abc import Mapping

from .core import FIELDS, _field, classify_project
from .mcv_presets import build_project_mcv_preset
from .passports import MAX_TEXT_CHARS, UNIVERSITY_PASSPORT, Passport, parse_passport_upload
from .university_topics import detect_org_recommended_theme

FREE_TOPIC = "free_topic"


def normalize_project_input(source: object) -> dict:
    """Принимает только исходные текстовые поля, подтверждённые в форме."""
    if not isinstance(source, Mapping):
        raise ValueError("Ожидается объект с описанием проекта")
    kind = source.get("source_kind")
    if kind not in (FREE_TOPIC, UNIVERSITY_PASSPORT):
        raise ValueError("Неизвестный источник проекта")

    fields = {}
    length = 0
    for field in FIELDS:
        value = source.get(field, "")
        if field == "tasks" and isinstance(value, list):
            if not all(isinstance(item, str) for item in value):
                raise ValueError("Задачи должны быть списком строк")
            value = "\n".join(value)
        if not isinstance(value, str):
            raise ValueError("Поля проекта должны содержать текст")
        length += len(value)
        fields[field] = value.strip()
    if length > MAX_TEXT_CHARS:
        raise ValueError("Слишком длинное описание проекта")
    if not any(fields.values()):
        raise ValueError("Заполните хотя бы одно поле описания проекта")
    return {"source_kind": kind, **fields}


def analyze_source(source: object, *, source_kind: str = "dobro") -> dict:
    if isinstance(source, Mapping):
        source = {**source, "source_kind": source.get("source_kind") or source_kind}
    if isinstance(source, Passport):
        project_input = normalize_project_input(source.classification_input())
        payload = project_input
        passport = source.to_dict()
        warnings = list(source.warnings)
    elif isinstance(source, Mapping) and source.get("source_kind") in (FREE_TOPIC, UNIVERSITY_PASSPORT):
        project_input = normalize_project_input(source)
        payload = project_input
        passport = None
        warnings = []
    else:
        project_input = None
        payload = source
        passport = None
        warnings = []

    profile = classify_project(payload)
    origin = profile["source_kind"]
    return {
        "source_kind": origin,
        "org_recommended_theme_2025_2026": (
            detect_org_recommended_theme(_field(payload, "title")) if project_input is not None else None
        ),
        "profile": profile,
        "suggested_mcv": build_project_mcv_preset(payload, profile),
        "passport": passport,
        "project_input": project_input,
        "warnings": warnings,
    }


def classify_passport_upload(content: bytes, filename: str) -> dict:
    return analyze_source(parse_passport_upload(content, filename))


def classify_free_topic(
    *, title: str, description: str = "", goal: str = "", tasks: list[str] | tuple[str, ...] | None = None,
    target_audience: str = "", expected_product: str = "",
) -> dict:
    if tasks is not None and not isinstance(tasks, (list, tuple)):
        raise ValueError("Задачи должны быть массивом строк")
    return analyze_source({
        "source_kind": FREE_TOPIC,
        "title": title,
        "description": description,
        "goal": goal,
        "tasks": list(tasks) if tasks is not None else [],
        "target_audience": target_audience,
        "desired_product": expected_product,
    })
