"""Пресеты требований К–М–Ц для формы подбора студентов.
Пресет не является обязательным фильтром
"""
import traceback

from django.http import JsonResponse
from django.views.decorators.http import require_GET

from studportrait_classifier.catalog import direction_id
from studportrait_classifier.mcv_presets import PRESET_VERSION, build_project_mcv_preset

from ...models import ServiceLearningProject
from .profile import get_project_profile

# Пороги пресета -> уровни формы подбора (helpers.LEVELS)
LEVEL_NAMES = {400: "medium", 600: "high"}


def to_form_levels(preset: dict[str, dict[str, int]]) -> dict[str, dict[str, str]]:
    return {
        dimension: {
            code: LEVEL_NAMES[threshold] for code, threshold in values.items()
        }
        for dimension, values in preset.items()
    }


@require_GET
def get_project_presets(request):
    """Пресет К–М–Ц по проекту (project_id) или теме (theme — категория Добро.рф)."""
    try:
        project_id = request.GET.get("project_id")
        theme = (request.GET.get("theme") or "").strip()
        profile = None

        if project_id:
            try:
                project = ServiceLearningProject.objects.get(pk=int(project_id))
            except (ServiceLearningProject.DoesNotExist, ValueError):
                return JsonResponse(
                    {"ok": False, "message": "Проект не найден"},
                    status=404,
                )
            profile = get_project_profile(project)
            preset = build_project_mcv_preset(project, profile=profile)
        else:
            if direction_id(theme) is None:
                raise ValueError("Неизвестная тема проекта")
            preset = build_project_mcv_preset({
                "id": None,
                "title": "",
                "description": "",
                "desired_product": "",
                "target_audience": "",
                "categories": [theme],
            })

        return JsonResponse({
            "ok": True,
            "data": {
                "requirements": to_form_levels(preset),
                "presetVersion": PRESET_VERSION,
                "profile": profile,
            },
        })

    except ValueError as e:
        return JsonResponse({"ok": False, "message": str(e)}, status=400)
    except Exception:
        print(traceback.format_exc())
        return JsonResponse(
            {"ok": False, "message": "Ошибка построения пресета"},
            status=500,
        )
