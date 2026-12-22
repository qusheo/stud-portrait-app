"""Права на именованные маршруты API и проверка владельца профиля до чтения данных."""

from functools import wraps

from django.http import JsonResponse
from django.urls import is_valid_path
from django.utils.cache import add_never_cache_headers

from .endpoints.auth import get_account_type, get_participant_id, permissions_for_account_type

PUBLIC_ROUTES = {
    "health", "auth_csrf", "auth_login", "auth_logout",
    "filter_options", "available_years", "get_institutions", "get_directions",
    "get_institution_directions", "get-disciplines", "student_interests",
    "teachers_table", "teacher_by_id", "dobro_projects",
}

# Изменение интересов дополнительно проверяет владельца по ID из тела запроса.
ACCOUNT_ROUTES = {
    "auth_current_user", "user_permissions", "my_teacher_profile", "update_student_interests",
    "openapi_schema", "swagger_ui", "swagger_asset",
}

STUDENT_ROUTES = {
    "student_results": "stud_id",
    "student_education": "stud_id",
    "students_list": "student_id",
    "student_portrait": "student_id",
    "student_by_id": "student_id",
    "get_student_interests": "student_id",
    "student_comparison_stats": "student_id",
    "analyze_student_vam": "student_id",
    "analyze_student_discipline_impact": "student_id",
    "gendox_generate_resume_docx": "student_id",
    "gendox_student_resume_data": "student_id",
    "project_recommendations": "student_id",
    "matching_teachers_by_student": "student_id",
}

PERMISSION_ROUTES = {
    "canViewSearch": {"students_by_requirements", "project_presets", "project_passport_analysis", "project_free_topic_analysis"},
    "canViewGrouping": {"matching_students", "match_groups"},
    "canViewPortrait": {"get_filter_options_with_counts"},
    "canViewResults": {
        "datasesh_new", "datasesh_extract_data", "datasesh_update_filters", "datasesh_update_columns",
        "datasesh_update_window", "datasesh_export_selected", "datasesh_group_selected", "datasesh_count_stats",
    },
    "canViewStats": {"dashboard_stats", "overall_stats", "scores_result"},
    "canViewGeography": {"centers_by_region", "gendox_geography_report"},
    "canViewCourses": {"courses"},
    "canViewMotivators": {"motivator_statistics", "motivation_counts"},
    "canViewCompetences": {"competency_average_by_years", "competency_trend_by_year"},
    "canViewAnalysisAdvanced": {
        "grades_competency_correlation", "top_correlations", "competency_segmentation", "get_boxplot_data",
        "analyze_cohort_lgm", "get_vam_trend_data", "get_lgm_growers",
        "get_competency_level_flow", "get_competency_level_flow_yearly",
    },
    "canViewAnalysisDisciplines": {
        "analyze_all_disciplines_impact", "analyze_discipline_impact_advanced", "get_discipline_heatmap_data",
        "parse_curriculum", "parse_curriculum_log", "parse_curriculum_mappings",
    },
    "canViewAiAnalytics": {"ai_analytics_summary"},
    "canViewEduProfiles": {"education_profiles_comparison"},
    "canViewTransferAnalysis": {"analyze_transfers", "analyze_transfer_students"},
    "canViewDuplicateAccounts": {"duplicate_accounts", "possible-duplicate-accounts/"},
    "canViewTeachers": {"science_statistics", "teacher_scientific_activity"},
    "canViewAudit": {"audit_schema", "audit_table_data", "audit_stats"},
    "canViewSql": {"audit_sql"},
    "canUploadData": {"upload_import", "upload_template"},
    "canViewUpload": {
        "dataload_import_excel", "dataload_expected_fields", "dataload_templates",
        "dataload_template_save", "dataload_template_delete",
    },
}
ROUTE_PERMISSIONS = {name: key for key, names in PERMISSION_ROUTES.items() for name in names}


def get_access_permissions(user) -> dict:
    """Используем ту же матрицу прав, что и /user/permissions/."""
    role = get_account_type(user)
    return permissions_for_account_type(role) if role else {}


def _forbidden():
    return JsonResponse({"ok": False, "message": "Доступ запрещён"}, status=403)


def _check_student_access(request, name):
    if request.access_permissions["canViewPortrait"]:
        return None

    participant_id = get_participant_id(request.user)
    if participant_id is None or not request.access_permissions["canViewOwnPortrait"]:
        return _forbidden()

    param = STUDENT_ROUTES[name]
    raw_id = request.GET.get(param)
    # Личный кабинет запрашивает одну запись через students/list/?student_id=...
    if name == "students_list" and not raw_id:
        return _forbidden()
    try:
        student_id = int(raw_id)
    except (TypeError, ValueError):
        return JsonResponse({"ok": False, "message": f"Некорректный {param}"}, status=400)
    if student_id != participant_id:
        return _forbidden()
    return None


def require_permission(permission: str):
    """Проверяет у request.access_permissions конкретное право (403 без него)."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            permissions = getattr(request, "access_permissions", None)
            if permissions is None:
                permissions = get_access_permissions(request.user)
            if not permissions.get(permission, False):
                return JsonResponse(
                    {"ok": False, "message": f"Доступ запрещён: {permission}"},
                    status=403,
                )
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


class AccessControlMiddleware:
    """Закрывает API по умолчанию, в том числе до проверки CSRF для анонимных запросов."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        if not path.startswith("/portrait/"):
            return self.get_response(request)

        match = is_valid_path(path, getattr(request, "urlconf", None))
        if not match and not path.endswith("/"):
            match = is_valid_path(path + "/", getattr(request, "urlconf", None))
        if not match or match.url_name in PUBLIC_ROUTES:
            return self.get_response(request)

        response = self._check_access(request, match.url_name)
        if response is None:
            response = self.get_response(request)
        add_never_cache_headers(response)
        return response

    @staticmethod
    def _check_access(request, name):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"ok": False, "is_authenticated": False, "message": "Требуется авторизация"},
                status=401,
            )
        request.access_permissions = get_access_permissions(request.user)
        if not request.access_permissions:
            return _forbidden()
        if name in STUDENT_ROUTES:
            return _check_student_access(request, name)
        if name in ACCOUNT_ROUTES or request.access_permissions.get(ROUTE_PERMISSIONS.get(name)):
            return None
        return _forbidden()
