"""Общие элементы контрактов. Запросы описаны у своих модулей, адреса берутся из URLconf."""

from http import HTTPStatus

JSON = "application/json"
MULTIPART = "multipart/form-data"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

STRING = {"type": "string"}
NULLABLE_STRING = {**STRING, "nullable": True}
INT = {"type": "integer"}
NULLABLE_INT = {**INT, "nullable": True}
ID = {**INT, "minimum": 1}
NUMBER = {"type": "number"}
NULLABLE_NUMBER = {**NUMBER, "nullable": True}
FRACTION = {**NUMBER, "minimum": 0, "maximum": 1}
BOOL = {"type": "boolean"}
FILE = {"type": "string", "format": "binary"}
OBJECT = {"type": "object"}
DATE_TIME = {"type": "string", "format": "date-time"}
YEAR = {**STRING, "example": "2024/2025", "description": "Учебный год"}
ERRORS = {
    400: "Некорректные параметры или тело запроса",
    401: "Нужна авторизация",
    403: "Недостаточно прав или неверный CSRF-токен",
    404: "Объект не найден",
    413: "Превышен размер файла",
    422: "Не удалось разобрать содержимое",
    500: "Ошибка обработки запроса",
    503: "Источник данных недоступен",
}


def ref(name):
    return {"$ref": f"#/components/schemas/{name}"}


def array(items):
    return {"type": "array", "items": items}


def obj(*required, **properties):
    schema = {"type": "object", "properties": properties}
    if required:
        schema["required"] = list(required)
    return schema


def ok(**properties):
    return obj("ok", ok={**BOOL, "enum": [True]}, **properties)


def data(schema):
    return ok(data=schema)


def choices(values, **options):
    return {**STRING, "enum": list(values), **options}


def param(name, schema, description="", *, required=False):
    item = {"in": "query", "name": name, "schema": schema, "required": required}
    if description:
        item["description"] = description
    if schema.get("type") == "array":
        item.update(style="form", explode=True)
    return item


def content(media_type, schema):
    return {media_type: {"schema": schema}}


def operation(method, summary, result, *, query=(), body=None, consumes=JSON, produces=JSON,
              description="", errors=(), public=False, optional_body=False):
    """Обязательность полей внутри JSON и обязательность самого тела задаются отдельно."""
    success = {"description": "Успешный ответ", "content": content(produces, result)}
    if produces != JSON:
        success["headers"] = {"Content-Disposition": {"schema": STRING, "description": "Имя файла"}}
    responses = {"200": success}
    statuses = set(errors)
    if not public:
        statuses.add(HTTPStatus.UNAUTHORIZED)
    for status in sorted(statuses):
        responses[str(status)] = {"$ref": f"#/components/responses/Error{status}"}
    spec = {"summary": summary, "responses": responses}
    if description:
        spec["description"] = description
    if query:
        spec["parameters"] = list(query)
    if body is not None:
        spec["requestBody"] = {"required": not optional_body, "content": content(consumes, body)}
    if public:
        spec["security"] = []
    return {method: spec}


def error_responses():
    result = {}
    for status, description in ERRORS.items():
        media = content(JSON, ref("Error"))
        if status == HTTPStatus.FORBIDDEN:
            # Стандартный обработчик Django отвечает HTML при отклонении CSRF.
            media.update(content("text/html", STRING))
        result[f"Error{status}"] = {"description": description, "content": media}
    return result
