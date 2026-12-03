"""Необязательный Django-адаптер для кеширования профиля через стандартный Django cache.

Совместим с текущим ServiceLearningProject; изменений в модели/миграций не требует.
Импорт django выполняется только при вызове classify_project_cached.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from .core import CLASSIFIER_VERSION, FIELDS, _field, _categories, classify_project


def project_cache_key(project: Any) -> str:
    """При изменении текста/направлений ключ меняется и профиль пересчитывается."""
    doc = {field: _field(project, field) for field in FIELDS}
    doc["categories"] = _categories(project)
    doc["source_kind"] = _field(project, "source_kind") or "dobro"
    payload = json.dumps(doc, ensure_ascii=False, sort_keys=True, default=str)
    sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]
    project_id = getattr(project, "id", None)
    if project_id is None and isinstance(project, dict):
        project_id = project.get("id")
    return f"sl:features:{CLASSIFIER_VERSION}:{project_id}:{sha}"


def classify_project_cached(project: Any, *, ttl_seconds: int = 7 * 86400) -> dict:
    """Использует настроенный в Django Redis / cache backend, если он имеется."""
    from django.core.cache import cache

    key = project_cache_key(project)
    result = cache.get(key)
    if result is None:
        result = classify_project(project)
        cache.set(key, result, ttl_seconds)
    return result
