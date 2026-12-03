"""Тематический ориентир дисциплины ОРГ из приложения № 1 регламента № 568-1.

Это НЕ официальные категории Добро.рф, НЕ фиксированный набор тем новой
дисциплины «Социальное проектирование» и НЕ прямые интересы StudPortrait.
"""
import re

ORG_RECOMMENDED_THEMES_2025_2026 = (
    "Герой нашего времени",
    "День Победы",
    "День России",
    "Национальные проекты",
    "Семья как ценность",
    "Команда как ценность",
    "Россия — страна народов",
    "Образование как ценность",
    "Традиционные духовно-нравственные ценности через российскую культуру",
    "Россия и мир",
    "Культурный код России",
    "Комфортная Россия",
    "Образ России",
    "Современная Россия",
    "Россия — страна возможностей",
    "Символы России глазами поколения",
)


def _normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.casefold().replace("ё", "е").replace("–", "—")).strip()


def detect_org_recommended_theme(title: str) -> str | None:
    """Только дословный заголовок или заголовок с уточнением после ':'/'—'."""
    name = _normalize_title(title)
    for theme in ORG_RECOMMENDED_THEMES_2025_2026:
        normalized = _normalize_title(theme)
        if name == normalized or name.startswith(normalized + ":") or name.startswith(normalized + " —"):
            return theme
    return None
