"""Сверка схемы с URLconf и ответы обработчиков без подключения к рабочей базе."""
import ast
from contextlib import closing
import inspect
from types import SimpleNamespace
from unittest.mock import patch

from django.test import Client
from django.urls import resolve, reverse
from openapi_schema_validator import OAS30Validator
from openapi_spec_validator import validate
import pytest

from portrait import urls
from portrait.endpoints.openapi.contracts import DOCX, JSON, MULTIPART, XLSX
from portrait.endpoints.openapi.schema import build_schema
from portrait.models import User


@pytest.fixture
def signed_client():
    account = SimpleNamespace(account_type=User.AccountType.ADMIN, participant_id=None)
    user = SimpleNamespace(is_authenticated=True, portrait_account=account)
    with patch("django.contrib.auth.get_user", return_value=user):
        yield Client(enforce_csrf_checks=True)


def _declared_methods(view):
    """Сверяем явные декораторы Django и проекта. Для старых представлений чтения документируется GET."""
    function = ast.parse(inspect.getsource(inspect.unwrap(view))).body[0]
    for decorator in function.decorator_list:
        if isinstance(decorator, ast.Name) and decorator.id in {"require_GET", "require_POST"}:
            return {decorator.id.removeprefix("require_").lower()}
        if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Name):
            if decorator.func.id == "require_http_methods":
                return {method.lower() for method in ast.literal_eval(decorator.args[0])}
            if decorator.func.id == "method":
                value = decorator.args[0]
                return {(value.id if isinstance(value, ast.Name) else value.value).lower()}
    return {"get"}


def _validate_payload(contract, value):
    OAS30Validator({"components": build_schema()["components"], **contract}).validate(value)


def test_openapi_covers_every_application_route():
    schema = build_schema()
    validate(schema)
    paths = schema["paths"]
    documented = set()
    operation_ids = set()
    for path, methods in paths.items():
        match = resolve(path.replace("{template_id}", "42"))
        documented.add(match.url_name)
        assert set(methods) == _declared_methods(match.func), path
        for spec in methods.values():
            assert spec["operationId"] not in operation_ids
            operation_ids.add(spec["operationId"])
            assert spec["summary"] and spec["tags"]
            assert "200" in spec["responses"]
            required = {p["name"] for p in spec.get("parameters", []) if p["in"] == "path" and p["required"]}
            assert required == set(match.kwargs)
    technical = {"swagger_ui", "swagger_asset", "openapi_schema"}
    assert documented == {pattern.name for pattern in urls.urlpatterns} - technical
    assert len(paths) == len(urls.urlpatterns) - len(technical)


@pytest.mark.parametrize("name,kwargs", [
    ("swagger_ui", {}), ("openapi_schema", {}), ("swagger_asset", {"filename": "swagger-ui.css"}),
])
def test_docs_require_a_session(name, kwargs):
    assert Client().get(reverse(name, kwargs=kwargs)).status_code == 401


def test_catalogs_are_public_and_student_data_requires_a_session():
    schema = build_schema()
    for name in ("filter_options", "teacher_by_id", "teachers_table", "dobro_projects"):
        operation = schema["paths"][reverse(name)]["get"]
        assert operation["security"] == []
        assert "401" not in operation["responses"]
    for name in ("students_list", "student_results", "project_recommendations", "get_filter_options_with_counts"):
        operation = schema["paths"][reverse(name)]["get"]
        assert operation.get("security", schema["security"]) == [{"session": []}]
        assert {"401", "403"} <= operation["responses"].keys()


def test_local_ui_and_schema(signed_client):
    response = signed_client.get(reverse("swagger_ui"))
    assert response.status_code == 200
    assert reverse("openapi_schema") in response.content.decode()
    assert "no-store" in response["Cache-Control"]
    assert signed_client.get(reverse("openapi_schema")).json() == build_schema()
    for asset, mime in (("swagger-ui.css", "text/css"), ("swagger-ui-bundle.js", "text/javascript")):
        path = reverse("swagger_asset", args=[asset])
        assert path in response.content.decode()
        with closing(signed_client.get(path)) as static:
            assert static.status_code == 200
            assert static["Content-Type"].startswith(mime)
            assert next(iter(static.streaming_content))
    assert signed_client.get(reverse("swagger_asset", args=["LICENSE"])).status_code == 404


def test_free_topic_example_uses_session_and_csrf(signed_client):
    path = reverse("project_free_topic_analysis")
    spec = build_schema()["paths"][path]["post"]
    assert spec["security"] == [{"session": [], "csrf": []}]
    body = build_schema()["components"]["schemas"]["FreeTopic"]["example"]
    _validate_payload(spec["requestBody"]["content"][JSON]["schema"], body)
    assert signed_client.post(path, data=body, content_type=JSON).status_code == 403
    token = signed_client.get(reverse("auth_csrf")).json()["csrfToken"]
    response = signed_client.post(path, data=body, content_type=JSON, HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 200
    _validate_payload(spec["responses"]["200"]["content"][JSON]["schema"], response.json())
    assert response.json()["data"]["profile"]["activity_labels"] == ["Разработка ПО"]


def test_passport_and_export_formats(signed_client):
    paths = build_schema()["paths"]
    for name in ("upload_import", "dataload_import_excel", "project_passport_analysis"):
        spec = paths[reverse(name)]["post"]["requestBody"]["content"][MULTIPART]["schema"]
        assert "file" in spec["required"]
        assert spec["properties"]["file"]["format"] == "binary"
    for name, method, media in (
        ("upload_template", "get", XLSX), ("datasesh_export_selected", "post", XLSX),
        ("gendox_generate_resume_docx", "get", DOCX), ("gendox_geography_report", "get", DOCX),
    ):
        spec = paths[reverse(name)][method]["responses"]["200"]
        assert spec["content"][media]["schema"]["format"] == "binary"
    response = signed_client.get(reverse("upload_template"), {"type": "teachers"})
    assert response.status_code == 200 and response["Content-Type"] == XLSX
    assert response.content.startswith(b"PK")


def test_selection_sources_are_mutually_exclusive():
    schema = build_schema()["components"]["schemas"]["StudentSelection"]
    validator = OAS30Validator({"components": build_schema()["components"], **schema})
    project = {"source_kind": "free_topic", "title": "Учебный курс"}
    assert validator.is_valid({"projectId": 10})
    assert validator.is_valid({"projectInput": project})
    assert not validator.is_valid({"projectId": 10, "projectInput": project})


@pytest.mark.parametrize("name", [
    "student_interests", "duplicate_accounts", "matching_teachers_by_student", "match_groups",
])
def test_stub_responses_match_their_contracts(signed_client, name):
    path = reverse(name)
    spec = build_schema()["paths"][path]["get"]
    response = signed_client.get(path)
    assert response.status_code == 200
    _validate_payload(spec["responses"]["200"]["content"][JSON]["schema"], response.json())
    assert "Заглушка" in spec["description"]


def test_saved_template_can_be_incomplete_before_import():
    schemas = build_schema()["components"]["schemas"]
    template = {"sheets": [{"name": "Лист"}]}
    _validate_payload(schemas["WorkbookTemplate"], template)
    assert not OAS30Validator(schemas["WorkbookConfig"]).is_valid(template)


def test_filter_requires_only_the_values_for_its_type():
    validator = OAS30Validator(build_schema()["components"]["schemas"]["DataFilter"])
    common = {"id": "test", "field": "res_course", "min": None, "max": None}
    assert validator.is_valid({**common, "type": "categorial", "categories": [1]})
    assert validator.is_valid({**common, "type": "numeric", "categories": None, "min": 1, "max": 2})
    assert not validator.is_valid({**common, "type": "numeric"})
