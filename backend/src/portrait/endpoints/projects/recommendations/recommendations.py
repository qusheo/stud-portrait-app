"""Персональные рекомендации актуальных проектов Добро.рф для студента.

Использует кешированные профили проектов классификатора, интересы студента
(participant_interests), специальность и карту типов проектов PROJECT_TYPE_RSV.
Чужие РСВ-результаты в ответ не включаются.
"""
import traceback

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from ....models import Participants, ServiceLearningProject
from ...auth import get_portrait_account
from ...entities.student_interests import fetch_student_interests
from ...helpers.helpers import FIELDS, get_latest_results
from ...selectionService.utils.projectToResultsMap import (
    calculate_project_type_score,
)
from ..constants import ProjectMatchWeights
from ..profile import get_project_profile
from ..scoring import (
    combine_scores,
    fetch_specialty_names_map,
    project_component_scores,
    project_type_from_profile,
)

PROJECT_CARD_FIELDS = (
    "id",
    "title",
    "description",
    "organization",
    "published_at",
    "period_start",
    "period_end",
    "target_audience",
    "desired_product",
    "categories",
    "url",
)


def can_view_recommendations(request, student_id: int) -> bool:
    """Студент видит только свои рекомендации; роли без participant — любые."""
    account = get_portrait_account(request.user)
    if account is None:
        return False

    return account.participant_id is None or account.participant_id == student_id


def recommend_projects_for_student(student_id: int, limit: int = 20) -> dict:
    interests = fetch_student_interests(student_id)

    student_row = (
        get_latest_results()
        .filter(res_participant_id=student_id)
        .values(*FIELDS)
        .first()
    )

    specialty_name = None
    if student_row and student_row.get("res_edu_specialty_id"):
        specialty_name = fetch_specialty_names_map(
            [student_row["res_edu_specialty_id"]]
        ).get(student_row["res_edu_specialty_id"])

    projects = ServiceLearningProject.objects.filter(
        period_end__gte=timezone.localdate()
    ).order_by("id")

    items = []

    for project in projects.iterator():
        profile = get_project_profile(project)

        components = project_component_scores(
            profile, interests, specialty_name, mode="recommendation"
        )

        # М-Ц-К — по существующей карте типов проектов, а не по тексту
        project_type = project_type_from_profile(profile)
        mcv = None
        if student_row is not None and project_type is not None:
            mcv_score = calculate_project_type_score(student_row, project_type)["score"]
            if mcv_score is not None:
                # Компоненты сводятся в шкале 0..1, демотиваторы обрезаются до 0
                mcv = max(0.0, min(1.0, mcv_score))

        score, coverage = combine_scores(
            {
                "interests": components["interests"]["score"],
                "specialty": components["specialty"]["score"],
                "mcv": mcv,
            },
            ProjectMatchWeights.RECOMMENDATION,
        )

        items.append({
            **{field: getattr(project, field) for field in PROJECT_CARD_FIELDS},
            "matchScore": score,
            "matchBreakdown": {
                "interests": components["interests"],
                "specialty": components["specialty"],
                "mcv": {"score": mcv, "projectType": project_type},
            },
            "matchCoverage": coverage,
        })

    items.sort(
        key=lambda item: (
            item["matchScore"] is None,
            -(item["matchScore"] or 0),
            item["id"],
        )
    )

    return {
        "studentId": student_id,
        # Без выбранных интересов персонализация неполная, но проекты не исключаются
        "personalizationComplete": bool(interests),
        "total": len(items),
        "limit": limit,
        "projects": items[:limit],
    }


@require_GET
def get_project_recommendations(request):
    """Рекомендации проектов Добро.рф для студента."""
    try:
        student_id = int(request.GET["student_id"])
        if student_id <= 0:
            raise ValueError("Некорректный student_id")

        limit = int(request.GET.get("limit", 20))
        if not 1 <= limit <= 100:
            raise ValueError("limit должен быть от 1 до 100")

        if not request.user.is_authenticated:
            return JsonResponse(
                {"ok": False, "message": "Необходима авторизация"},
                status=401,
            )

        if not can_view_recommendations(request, student_id):
            return JsonResponse(
                {"ok": False, "message": "Доступ запрещён"},
                status=403,
            )

        if not Participants.objects.filter(part_id=student_id).exists():
            return JsonResponse(
                {"ok": False, "message": "Студент не найден"},
                status=404,
            )

        return JsonResponse({
            "ok": True,
            "data": recommend_projects_for_student(student_id, limit),
        })

    except (ValueError, KeyError):
        return JsonResponse(
            {"ok": False, "message": "Некорректные параметры запроса"},
            status=400,
        )
    except Exception:
        print(traceback.format_exc())
        return JsonResponse(
            {"ok": False, "message": "Ошибка построения рекомендаций"},
            status=500,
        )
