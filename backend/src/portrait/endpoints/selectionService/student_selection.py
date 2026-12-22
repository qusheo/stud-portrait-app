import json
import traceback

from django.db.models import OuterRef, Subquery
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from studportrait_classifier import classify_project
from studportrait_classifier.specialties import SPECIALTY_ACTIVITY_NAMES, specialty_ids_by_activity
from studportrait_classifier.unified import normalize_project_input

from ...models import ParticipantsWithNames, ServiceLearningProject, Specialties
from ..auth import can_search_students
from ..helpers.helpers import (
    DESCENDING_LEVELS,
    FIELDS,
    INDICATORS,
    LEVELS,
    get_latest_results,
    serialize_student,
)
from ..projects.constants import ProjectMatchWeights
from ..projects.profile import get_project_profile
from ..projects.scoring import (
    combine_scores,
    fetch_interest_codes_map,
    fetch_specialty_names_map,
    project_component_scores,
)
from .utils.projectToResultsMap import calculate_project_type_score

def parse_requirements(
    requirements: dict[str, dict[str, str]],
) -> dict[str, tuple[int, int, bool]]:
    filters = {}

    for category, indicators in requirements.items():
        if category not in INDICATORS:
            raise ValueError(f"Неизвестная категория: {category}")

        if not isinstance(indicators, dict):
            raise ValueError(f"Некорректные требования: {category}")

        allowed_fields = INDICATORS[category]

        if not indicators:
            filters.update({
                field: (*LEVELS["medium"], False)
                for field in allowed_fields
            })
            continue

        for field, level in indicators.items():
            if field not in allowed_fields:
                raise ValueError(f"Неизвестный показатель: {field}")

            if not isinstance(level, str) or level not in LEVELS:
                raise ValueError(f"Некорректный уровень: {level}")

            filters[field] = (*LEVELS[level], level in DESCENDING_LEVELS)

    return filters


def calculate_requirements_score(
    row: dict,
    filters: dict[str, tuple[int, int, bool]],
) -> float | None:
    if not filters:
        return None

    scores = []

    for field, (minimum, maximum, descending) in filters.items():
        value = float(row[field])

        if descending:
            scores.append((maximum - value) / (maximum - minimum))
        else:
            scores.append((value - minimum) / (maximum - minimum))

    return round(100 * sum(scores) / len(scores), 2)


def get_actual_project_profile(project_id: int) -> dict:
    """Профиль актуального проекта для подбора; завершённые проекты отклоняются."""
    try:
        project = ServiceLearningProject.objects.get(pk=project_id)
    except ServiceLearningProject.DoesNotExist:
        raise LookupError("Проект не найден")

    # Политика каталога: актуальны только проекты с period_end сегодня или позже.
    if project.period_end is None or project.period_end < timezone.localdate():
        raise ValueError("Проект завершён и недоступен для подбора")

    return get_project_profile(project)


def serialize_selection_student(row):
    """Данные кандидата для таблицы подбора и выгрузки выбранных строк."""
    return {
        **serialize_student(row),
        "specialty": row.get("res_edu_specialty__spec_name"),
        "institution": row.get("res_institution__inst_name"),
        "studentCode": row.get("res_participant__part_rsv_id"),
    }


def parse_specialty_activities(value) -> set[str]:
    if not isinstance(value, list) or any(
        not isinstance(code, str) or code not in SPECIALTY_ACTIVITY_NAMES for code in value
    ):
        raise ValueError("specialtyActivities должен быть массивом кодов направлений подготовки")
    return set(value)


def find_students_by_requirements(
    requirements: dict[str, dict[str, str]] | None = None,
    specialty_ids: list[int] | None = None,
    courses: list[int] | None = None,
    limit: int = 30,
    offset: int = 0,
    project_id: int | None = None,
    institution: int | None = None,
    project_input: dict | None = None,
    specialty_activities: set[str] | None = None,
) -> dict:
    if not 1 <= limit <= 100:
        raise ValueError("limit должен быть от 1 до 100")

    if offset < 0:
        raise ValueError("offset не может быть отрицательным")

    if project_id is not None and project_input is not None:
        raise ValueError("Выберите один источник проекта")
    if specialty_activities and (project_id is not None or project_input is not None):
        raise ValueError("Фильтр по направлениям доступен только в свободном поиске")

    profile = None
    if project_id is not None:
        profile = get_actual_project_profile(project_id)
    elif project_input is not None:
        profile = classify_project(normalize_project_input(project_input))

    filters = parse_requirements(requirements or {})
    queryset = get_latest_results().annotate(
        student_name=Subquery(
            ParticipantsWithNames.objects
            .filter(part_id=OuterRef("res_participant_id"))
            .values("student_name")[:1]
        )
    )

    # ВУЗ — первый фильтр: поиск только в контуре учреждения
    if institution:
        queryset = queryset.filter(res_institution_id=institution)

    if specialty_ids:
        queryset = queryset.filter(
            res_edu_specialty_id__in=specialty_ids
        )

    if specialty_activities:
        groups = specialty_ids_by_activity(Specialties.objects.values_list("spec_id", "spec_name"))
        matching_ids = set().union(*(groups.get(code, set()) for code in specialty_activities))
        queryset = queryset.filter(res_edu_specialty_id__in=matching_ids)

    if courses:
        queryset = queryset.filter(
            res_course__in=courses
        )

    for field, (minimum, maximum, _) in filters.items():
        queryset = queryset.filter(**{
            f"{field}__gte": minimum,
            f"{field}__lte": maximum,
        })

    if not filters and profile is None:
        queryset = queryset.order_by("res_participant_id")
        total = queryset.count()

        rows = queryset.values(*FIELDS, "student_name", "res_edu_specialty__spec_name", "res_institution__inst_name", "res_participant__part_rsv_id")[offset:offset + limit]

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "students": [
                {**serialize_selection_student(row), "matchScore": None}
                for row in rows
            ],
        }

    rows = list(queryset.values(*FIELDS, "student_name", "res_edu_specialty__spec_name", "res_institution__inst_name", "res_participant__part_rsv_id").iterator(chunk_size=2000))

    interests_map = {}
    specialty_map = {}
    if profile is not None:
        interests_map = fetch_interest_codes_map(
            row["res_participant_id"] for row in rows
        )
        specialty_map = fetch_specialty_names_map(
            row["res_edu_specialty_id"] for row in rows
        )

    students = []

    for row in rows:
        student = serialize_selection_student(row)

        mcv_score = calculate_requirements_score(row, filters)
        mcv = mcv_score / 100 if mcv_score is not None else None

        if profile is None:
            student["matchScore"] = mcv_score
        else:
            components = project_component_scores(
                profile,
                interests_map.get(row["res_participant_id"]),
                specialty_map.get(row["res_edu_specialty_id"]),
                mode="selection",
            )
            score, coverage = combine_scores(
                {
                    "interests": components["interests"]["score"],
                    "specialty": components["specialty"]["score"],
                    "mcv": mcv,
                },
                ProjectMatchWeights.SELECTION,
            )
            student["matchScore"] = (
                round(score * 100, 2) if score is not None else None
            )
            student["matchBreakdown"] = {
                "interests": components["interests"],
                "specialty": components["specialty"],
                "mcv": {"score": mcv},
            }
            student["matchCoverage"] = coverage

        students.append(student)

    students.sort(
        key=lambda item: (
            item["matchScore"] is None,
            -(item["matchScore"] or 0),
            item["studentId"],
        )
    )

    return {
        "total": len(students),
        "limit": limit,
        "offset": offset,
        "students": students[offset:offset + limit],
    }

@csrf_exempt
@require_POST
def get_students_by_requirememnts(request):
    """Подбор студентов по требованиям."""
    try:
        data = json.loads(request.body)

        if not isinstance(data, dict):
            raise ValueError("Ожидается JSON-объект")

        requirements = data.get("requirements", {})
        specialty_ids = data.get("specialtyIds", [])
        specialty_activities = parse_specialty_activities(data.get("specialtyActivities", []))
        courses = data.get("courses", [])

        if not isinstance(requirements, dict):
            raise ValueError("requirements должен быть объектом")

        if not isinstance(specialty_ids, list):
            raise ValueError("specialtyIds должен быть массивом")

        if not isinstance(courses, list):
            raise ValueError("courses должен быть массивом")

        specialty_ids = [ value for value in specialty_ids ]

        courses = [ value for value in courses ]

        limit = data.get("limit", 30)
        offset = data.get("offset", 0)

        project_id = data.get("projectId")
        if project_id is not None and (
            type(project_id) is not int or project_id <= 0
        ):
            raise ValueError("projectId должен быть положительным целым")

        project_input = data.get("projectInput")
        if project_input is not None and not can_search_students(request.user):
            return JsonResponse({"ok": False, "message": "Нет доступа к целевому поиску"}, status=403)

        institution = data.get("institution")
        if institution is not None and (
            type(institution) is not int or institution <= 0
        ):
            raise ValueError("institution должен быть положительным целым ID")

        result = find_students_by_requirements(
            requirements=requirements,
            specialty_ids=specialty_ids,
            specialty_activities=specialty_activities,
            courses=courses,
            limit=limit,
            offset=offset,
            project_id=project_id,
            institution=institution,
            project_input=project_input,
        )

        return JsonResponse({"ok": True, "data": result})

    except LookupError as e:
        return JsonResponse(
            {"ok": False, "message": str(e)},
            status=404,
        )

    except (ValueError, TypeError, json.JSONDecodeError) as e:
        return JsonResponse(
            {"ok": False, "message": str(e)},
            status=400,
        )

    except Exception as e:
        print(traceback.format_exc())
        return JsonResponse(
            {"ok": False, "message": "Ошибка поиска студентов"},
            status=500,
        )
