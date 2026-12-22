"""Сборка OpenAPI по именованным маршрутам приложения, без опроса рабочих эндпоинтов."""

from functools import lru_cache
import re

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse

from ...access_control import PUBLIC_ROUTES
from . import analytics, data, people, projects
from .contracts import BOOL, INT, STRING, error_responses, obj

GROUPS = {
    "Сессия и права": people.ACCESS,
    "Студенты и интересы": people.STUDENTS,
    "Проекты и подбор": projects.PROJECTS,
    "Сопоставление профилей": people.MATCHING,
    "Преподаватели и наука": people.TEACHERS,
    "Документы": people.DOCUMENTS,
    "Справочники и фильтры": analytics.REFERENCE,
    "Статистика": analytics.STATISTICS,
    "Динамика и переводы": analytics.TRAJECTORIES,
    "Аналитика": analytics.ANALYSIS,
    "Выборки и экспорт": data.SESSIONS,
    "Загрузка данных": data.IMPORT,
    "Учебные планы": data.CURRICULUM,
    "Аудит": data.AUDIT,
}
SECURITY = {
    "session": {
        "type": "apiKey", "in": "cookie", "name": settings.SESSION_COOKIE_NAME,
        "description": "Сессия Django. Браузер отправляет cookie текущей сессии StudPortrait автоматически.",
    },
    "csrf": {
        "type": "apiKey", "in": "header", "name": "X-CSRFToken",
        "description": "Значение csrfToken из auth/csrf/. Swagger UI добавляет заголовок автоматически.",
    },
}
CONVERTERS = {"int": {**INT, "minimum": 0}, "str": STRING, "uuid": {**STRING, "format": "uuid"}}
PATH_PARAM = re.compile(r"<(?:(\w+):)?(\w+)>")


def _path(pattern):
    """Преобразуем конвертеры Django в обязательные параметры пути OpenAPI."""
    params = []

    def replace(match):
        converter, name = match.groups()
        params.append({"name": name, "in": "path", "required": True, "schema": CONVERTERS[converter or "str"]})
        return "{" + name + "}"

    return PATH_PARAM.sub(replace, str(pattern.pattern)), params


def _operation(pattern, tag, method, contract, path_params):
    operation_id = re.sub(r"\W+", "_", pattern.name).strip("_")
    spec = {**contract, "operationId": operation_id, "tags": [tag]}
    if path_params:
        spec["parameters"] = [*path_params, *spec.get("parameters", [])]
    public = pattern.name in PUBLIC_ROUTES
    csrf = method not in {"get", "head", "options"} and not getattr(pattern.callback, "csrf_exempt", False)
    spec["responses"] = dict(contract["responses"])
    if public:
        spec["security"] = []
    else:
        spec["responses"]["401"] = {"$ref": "#/components/responses/Error401"}
    if csrf:
        spec["security"] = [{"csrf": []} if public else {"session": [], "csrf": []}]
    if csrf or not public:
        spec["responses"]["403"] = {"$ref": "#/components/responses/Error403"}
    return spec


def _paths(patterns, prefix):
    registry = {}
    for tag, contracts in GROUPS.items():
        for name, contract in contracts.items():
            if name in registry:
                raise ImproperlyConfigured(f"Повтор описания API для {name}")
            registry[name] = tag, contract
    paths = {}
    for pattern in patterns:
        if pattern.name not in registry:
            raise ImproperlyConfigured(f"Отсутствует описание API для {pattern.pattern}")
        tag, methods = registry.pop(pattern.name)
        path, params = _path(pattern)
        paths[f"{prefix}/{path}"] = {
            method: _operation(pattern, tag, method, spec, params) for method, spec in methods.items()
        }
    if registry:
        raise ImproperlyConfigured(f"Нет маршрутов для описаний API {sorted(registry)}")
    return paths


@lru_cache(maxsize=1)
def build_schema():
    from ...urls import api_patterns

    prefix = reverse("openapi_schema").rsplit("/", 1)[0]
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "StudPortrait API",
            "version": "1.0.0",
            "description": (
                "Используется текущая сессия StudPortrait. Для запросов с проверкой CSRF интерфейс получает токен автоматически. "
                "«Try it out» отправляет настоящий запрос. Импорт, удаление и изменение данных влияют на подключённую базу."
            ),
        },
        "tags": [{"name": tag} for tag in GROUPS],
        "security": [{"session": []}],
        "paths": _paths(api_patterns, prefix),
        "components": {
            "schemas": {
                "Error": obj(ok=BOOL, message=STRING, error=STRING, is_authenticated=BOOL),
                **people.SCHEMAS, **projects.SCHEMAS, **data.SCHEMAS,
            },
            "securitySchemes": SECURITY,
            "responses": error_responses(),
        },
    }
