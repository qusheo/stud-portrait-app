"""Серверный контроль доступа к API.

Проверки доступа выполняются на бэкенде, а не только на фронтенде.
Текущая политика по умолчанию: полный доступ всем авторизованным
пользователям с аккаунтом. Гранулярные проверки по правам (canView*)
добавляются поверх `get_access_permissions` и `require_permission`.
"""

from functools import wraps

from django.http import JsonResponse

from .endpoints.auth import ACCESS_PERMISSION_KEYS

# Пути, доступные без авторизации.
PUBLIC_PATHS = (
    #"/portrait/health/",
    "/portrait/",
)

# Префиксы путей, доступные без авторизации.
PUBLIC_PATH_PREFIXES = (
    "/portrait/auth/",
)


def get_access_permissions(user) -> dict:
    """Права пользователя на бэкенде.

    Пока действует политика по умолчанию: полный доступ всем
    авторизованным
    """
    if not user.is_authenticated:
        return {}
    return dict.fromkeys(ACCESS_PERMISSION_KEYS, True)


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
    """Требует авторизацию для всех API-запросов к /portrait/."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._is_protected(request.path):
            if not request.user.is_authenticated:
                return JsonResponse(
                    {
                        "ok": False,
                        "is_authenticated": False,
                        "message": "Требуется авторизация",
                    },
                    status=401,
                )
            request.access_permissions = get_access_permissions(request.user)
        return self.get_response(request)

    @staticmethod
    def _is_protected(path: str) -> bool:
        if not path.startswith("/portrait/"):
            return False
        if path in PUBLIC_PATHS:
            return False
        return not path.startswith(PUBLIC_PATH_PREFIXES)
