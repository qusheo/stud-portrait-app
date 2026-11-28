from django.test import Client, RequestFactory
from django.urls import reverse

from portrait.access_control import AccessControlMiddleware, get_access_permissions, require_permission

from ..base import BaseTestCase, authorized_client, create_account


class AccessPolicyTests(BaseTestCase):
    def test_anonymous_has_no_permissions(self):
        class Anonymous:
            is_authenticated = False

        self.assertEqual(get_access_permissions(Anonymous()), {})

    def test_authenticated_gets_full_access_by_default(self):
        for role in ("admin", "centre", "institution_admin", "teacher", "student"):
            with self.subTest(role=role):
                user = create_account(account_type=role)
                permissions = get_access_permissions(user)
                self.assertTrue(permissions)
                self.assertTrue(all(permissions.values()))


class AccessControlMiddlewareTests(BaseTestCase):
    def test_anonymous_gets_401_on_protected_endpoint(self):
        response = Client().get(reverse("students_list"))
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["ok"])
        self.assertFalse(response.json()["is_authenticated"])

    def test_anonymous_gets_401_on_post_endpoint(self):
        response = Client().post(
            reverse("get_boxplot_data"), data="{}", content_type="application/json"
        )
        self.assertEqual(response.status_code, 401)

    def test_health_is_public(self):
        response = Client().get("/portrait/health/")
        self.assertNotEqual(response.status_code, 401)

    def test_auth_endpoints_are_public(self):
        response = Client().get(reverse("auth_csrf"))
        self.assertEqual(response.status_code, 200)

        response = Client().get(reverse("auth_current_user"))
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["is_authenticated"])

    def test_authenticated_user_passes_any_endpoint(self):
        for role in ("admin", "centre", "institution_admin", "teacher", "student"):
            with self.subTest(role=role):
                response = authorized_client(account_type=role).get(
                    reverse("students_list")
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.json()["ok"])


class RequirePermissionDecoratorTests(BaseTestCase):
    def test_allows_with_full_access(self):
        from django.http import JsonResponse

        @require_permission("canViewStats")
        def view(request):
            return JsonResponse({"ok": True})

        request = RequestFactory().get("/portrait/dashboard-stats/")
        request.user = create_account()
        request.access_permissions = get_access_permissions(request.user)

        response = view(request)
        self.assertEqual(response.status_code, 200)

    def test_denies_without_permission(self):
        from django.http import JsonResponse

        @require_permission("canViewStats")
        def view(request):
            return JsonResponse({"ok": True})

        request = RequestFactory().get("/portrait/dashboard-stats/")
        request.access_permissions = {"canViewStats": False}

        response = view(request)
        self.assertEqual(response.status_code, 403)
