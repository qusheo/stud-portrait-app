
import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from portrait.models import User as PortraitUser


# Разрешения, которые использует фронтенд.
# Пока доступ запрещён по умолчанию.
ACCESS_PERMISSION_KEYS = (
    "canViewStats",
    "canViewGeography",
    "canViewSearch",
    "canViewGrouping",
    "canViewResults",
    "canViewCourses",
    "canViewMotivators",
    "canViewCompetences",
    "canViewPortrait",
    "canViewTeachers",
    "canViewAnalysisDisciplines",
    "canViewAP",
    "canViewAnalysisAdvanced",
    "canViewAiAnalytics",
    "canViewEduProfiles",
    "canViewTransferAnalysis",
    "canViewAnomalousStudents",
    "canViewDuplicateAccounts",
    "canViewHelp",
    "canViewAudit",
    "canViewUpload",
    "canUploadData",
    "canViewSql",
    "canViewOwnPortrait",
    "canViewOwnReport",
)


def get_portrait_account(user):
    """Возвращает профиль StudPortrait или None."""
    if not user.is_authenticated:
        return None

    try:
        return user.portrait_account
    except PortraitUser.DoesNotExist:
        return None


def get_account_type(user):
    """Получает существующую роль из профиля StudPortrait."""
    account = get_portrait_account(user)

    if account is None:
        return None

    if account.account_type not in PortraitUser.AccountType.values:
        return None

    return account.account_type


def get_participant_id(user):
    """
    Возвращает ID участника, связанного с учётной записью.

    Для студента это ID его собственного профиля.
    Для остальных ролей значение может быть None.
    """
    account = get_portrait_account(user)

    if account is None:
        return None

    return account.participant_id


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    """Выдаёт CSRF-cookie для запросов, изменяющих данные."""
    return JsonResponse({
        "ok": True,
        "csrfToken": get_token(request),
    })


@require_POST
def login_view(request):
    """Проверяет логин и пароль и создаёт Django-сессию."""
    try:
        data = json.loads(request.body or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({
            "ok": False,
            "message": "Некорректный формат запроса",
        }, status=400)

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not isinstance(password, str):
        return JsonResponse({
            "ok": False,
            "message": "Укажите логин и пароль",
        }, status=400)

    username = username.strip()

    if not username or not password:
        return JsonResponse({
            "ok": False,
            "message": "Укажите логин и пароль",
        }, status=400)

    user = authenticate(
        request,
        username=username,
        password=password,
    )

    if user is None:
        return JsonResponse({
            "ok": False,
            "message": "Неверный логин или пароль",
        }, status=401)

    # Не разрешаем вход без связанного профиля StudPortrait.
    account_type = get_account_type(user)

    if account_type is None:
        return JsonResponse({
            "ok": False,
            "message": "Для учётной записи не настроена роль StudPortrait",
        }, status=403)

    participant_id = get_participant_id(user)

    login(request, user)

    return JsonResponse({
        "ok": True,
        "message": "Вход выполнен",
        "user_id": user.pk,
        "username": user.get_username(),
        "account_type": account_type,
        "participant_id": participant_id,
        "is_authenticated": True,
    })


@require_GET
def current_user(request):
    """Возвращает сведения о текущей сессии."""
    if not request.user.is_authenticated:
        return JsonResponse({
            "ok": False,
            "is_authenticated": False,
            "message": "Требуется авторизация",
        }, status=401)

    account_type = get_account_type(request.user)

    if account_type is None:
        return JsonResponse({
            "ok": False,
            "is_authenticated": True,
            "message": "Для учётной записи не настроена роль StudPortrait",
        }, status=403)

    return JsonResponse({
        "ok": True,
        "is_authenticated": True,
        "user_id": request.user.pk,
        "username": request.user.get_username(),
        "email": request.user.email,
        "first_name": request.user.first_name,
        "last_name": request.user.last_name,
        "account_type": account_type,
        "participant_id": get_participant_id(request.user),
    })


@require_POST
def logout_view(request):
    """Завершает текущую Django-сессию."""
    if request.user.is_authenticated:
        logout(request)

    return JsonResponse({
        "ok": True,
        "message": "Выход выполнен",
        "is_authenticated": False,
    })



def permissions_for_account_type(account_type):
    permissions = dict.fromkeys(ACCESS_PERMISSION_KEYS, False)
    if account_type not in PortraitUser.AccountType.values:
        return permissions

    # Администратор и ЦК имеют полный административный доступ.
    if account_type in (
        PortraitUser.AccountType.ADMIN,
        PortraitUser.AccountType.CENTRE,
    ):
        permissions = dict.fromkeys(ACCESS_PERMISSION_KEYS, True)

    elif account_type == PortraitUser.AccountType.TEACHER:
        permissions.update({
            "canViewPortrait": True,
            "canViewSearch": True,
            "canViewGrouping": True,
        })

    # АУП получает аналитические права, загрузку данных, но не служебные разделы.
    elif account_type == PortraitUser.AccountType.INSTITUTION_ADMIN:
        institution_admin_permissions = (
            "canViewStats",
            "canViewGeography",
            "canViewSearch",
            "canViewGrouping",
            "canViewResults",
            "canViewCourses",
            "canViewMotivators",
            "canViewCompetences",
            "canViewPortrait",
            "canViewTeachers",
            "canViewAnalysisDisciplines",
            "canViewAP",
            "canViewAnalysisAdvanced",
            "canViewAiAnalytics",
            "canViewEduProfiles",
            "canViewTransferAnalysis",
            "canViewAnomalousStudents",
            "canViewDuplicateAccounts",
            "canViewHelp",
            "canUploadData",
        )
        permissions.update(
            dict.fromkeys(institution_admin_permissions, True)
        )

    # Все роли могут открывать собственный профиль и собственный отчёт.
    permissions.update({
        "canViewOwnPortrait": True,
        "canViewOwnReport": True,
    })
    return permissions


def can_search_students(user):
    return permissions_for_account_type(get_account_type(user))["canViewSearch"]


@require_GET
def get_user_permissions(request):
    if not request.user.is_authenticated:
        return JsonResponse({
            "ok": False,
            "error": "Пользователь не авторизован"
        }, status=401)

    account_type = get_account_type(request.user)
    if account_type is None:
        return JsonResponse({
            "ok": False,
            "error": "Неизвестный тип учётной записи"
        }, status=403)

    return JsonResponse({
        "ok": True,
        "account_type": account_type,
        "user_id": request.user.pk,
        "participant_id": get_participant_id(request.user),
        "username": request.user.get_username(),
        "is_authenticated": True,
        "permissions": permissions_for_account_type(account_type),
    })
