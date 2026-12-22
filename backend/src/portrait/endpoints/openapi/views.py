"""Swagger UI и OpenAPI доступны через обычную сессию приложения."""

from importlib.resources import files

from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.http import require_GET

from .schema import build_schema

ASSETS = {"swagger-ui.css": "text/css", "swagger-ui-bundle.js": "text/javascript"}


@require_GET
@never_cache
def schema(request):
    return JsonResponse(build_schema(), json_dumps_params={"ensure_ascii": False})


@require_GET
@never_cache
def swagger(request):
    return render(request, "portrait/swagger.html")


@require_GET
@cache_control(private=True, max_age=3600)
def swagger_asset(request, filename):
    # Статика пакета доступна и через Uvicorn за прокси /portrait/, без collectstatic.
    if filename not in ASSETS:
        raise Http404
    assets = files("drf_spectacular_sidecar") / "static" / "drf_spectacular_sidecar" / "swagger-ui-dist"
    return FileResponse((assets / filename).open("rb"), content_type=ASSETS[filename])
