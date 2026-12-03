"""Единая точка получения классифицированного профиля проекта Добро.рф."""
import logging

from studportrait_classifier import classify_project

logger = logging.getLogger(__name__)


def get_project_profile(project) -> dict:
    """Профиль проекта через Django-кеш (content-hash ключ), при сбое кеша — прямой расчёт."""
    try:
        from studportrait_classifier.django_adapter import classify_project_cached

        return classify_project_cached(project)
    except Exception:
        logger.exception("Недоступен кеш профиля проекта, выполняется прямой расчёт")
        return classify_project(project)
