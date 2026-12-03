"""Предварительный анализ паспорта и произвольной темы для целевого поиска."""

import json

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from studportrait_classifier import classify_passport_upload
from studportrait_classifier.passports import MAX_UPLOAD_BYTES
from studportrait_classifier.unified import FREE_TOPIC, analyze_source

from ..auth import can_search_students
from .presets import to_form_levels


def _error(message, status):
    return JsonResponse({"ok": False, "message": message}, status=status)


def _analysis_response(analysis):
    return JsonResponse({
        "ok": True,
        "data": {**analysis, "requirements": to_form_levels(analysis["suggested_mcv"])},
    })


@require_POST
def analyze_passport(request):
    if not can_search_students(request.user):
        return _error("Нет доступа к целевому поиску", 403)
    upload = request.FILES.get("file")
    if upload is None:
        return _error("Выберите файл паспорта", 400)
    if upload.size > MAX_UPLOAD_BYTES:
        return _error("Максимальный размер файла — 10 МиБ", 413)
    try:
        analysis = classify_passport_upload(upload.read(), upload.name)
    except ValueError as exc:
        return _error(str(exc), 422)
    return _analysis_response(analysis)


@require_POST
def analyze_free_topic(request):
    if not can_search_students(request.user):
        return _error("Нет доступа к целевому поиску", 403)
    try:
        source = json.loads(request.body)
        if not isinstance(source, dict):
            raise ValueError("Ожидается JSON-объект")
        # Имя поля в контракте свободной темы совпадает с примером интеграции.
        if "expected_product" in source:
            source["desired_product"] = source["expected_product"]
        for field, label in (("title", "Название"), ("description", "Описание"), ("desired_product", "Ожидаемый результат")):
            if not isinstance(source.get(field), str) or not source[field].strip():
                raise ValueError(f'Заполните обязательное поле «{label}»')
        analysis = analyze_source({**source, "source_kind": FREE_TOPIC})
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _error("Некорректный формат JSON", 400)
    except ValueError as exc:
        return _error(str(exc), 400)
    return _analysis_response(analysis)
