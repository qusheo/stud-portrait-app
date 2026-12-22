from django.test import Client, RequestFactory
from django.urls import reverse

from portrait import urls
from portrait.access_control import (
    ACCOUNT_ROUTES, PERMISSION_ROUTES, PUBLIC_ROUTES, STUDENT_ROUTES,
    get_access_permissions, require_permission,
)
from portrait.endpoints.auth import ACCESS_PERMISSION_KEYS
from portrait.models import Participants, ParticipantsWithNames

from ..base import BaseTestCase, authorized_client, create_account


class AccessPolicyTests(BaseTestCase):
    def test_anonymous_has_no_permissions(self):
        class Anonymous:
            is_authenticated = False

        self.assertEqual(get_access_permissions(Anonymous()), {})

    def test_every_route_has_one_policy(self):
        names = [*ACCOUNT_ROUTES, *PUBLIC_ROUTES, *STUDENT_ROUTES]
        for routes in PERMISSION_ROUTES.values():
            names.extend(routes)
        self.assertCountEqual(names, [pattern.name for pattern in urls.urlpatterns])
        self.assertLessEqual(set(PERMISSION_ROUTES), set(ACCESS_PERMISSION_KEYS))

    def test_permissions_follow_profile_role(self):
        for role in ("admin", "centre", "institution_admin", "teacher", "student"):
            with self.subTest(role=role):
                permissions = get_access_permissions(create_account(account_type=role))
                self.assertEqual(permissions["canViewSearch"], role != "student")
                self.assertEqual(permissions["canViewPortrait"], role != "student")
                self.assertEqual(permissions["canViewSql"], role in ("admin", "centre"))
        self.assertEqual(get_access_permissions(create_account(account_type="invalid")), {})


class AccessControlMiddlewareTests(BaseTestCase):
    def test_anonymous_gets_401_on_protected_endpoint(self):
        for url in (reverse("students_list").rstrip("/"), *(reverse(name) for name in STUDENT_ROUTES)):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 401)
                self.assertFalse(response.json()["ok"])
                self.assertFalse(response.json()["is_authenticated"])
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_anonymous_gets_401_on_post_endpoint(self):
        client = Client(enforce_csrf_checks=True)
        for name in ("get_boxplot_data", "students_by_requirements", "project_free_topic_analysis"):
            with self.subTest(name=name):
                response = client.post(reverse(name), data="{}", content_type="application/json")
                self.assertEqual(response.status_code, 401)

    def test_public_catalogs_do_not_require_a_session(self):
        for name in ("filter_options", "get_institutions", "get_directions", "available_years",
                     "get_institution_directions", "student_interests", "teachers_table", "dobro_projects"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        response = self.client.get(reverse("teacher_by_id"), {"teacher_id": 999999})
        self.assertEqual(response.status_code, 404)

    def test_private_lists_and_personal_routes_still_require_login(self):
        for name in ("get_filter_options_with_counts", "courses", "matching_students", "my_teacher_profile",
                     "project_presets", "dashboard_stats", "datasesh_extract_data", "audit_table_data"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 401)

    def test_health_is_public(self):
        response = Client().get("/portrait/health/")
        self.assertNotEqual(response.status_code, 401)

    def test_auth_endpoints_are_public(self):
        response = Client().get(reverse("auth_csrf"))
        self.assertEqual(response.status_code, 200)

        response = Client().get(reverse("auth_current_user"))
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["is_authenticated"])

    def test_staff_can_read_students_and_search(self):
        student = Participants.objects.create(part_rsv_id="ACL001")
        for role in ("admin", "centre", "institution_admin", "teacher"):
            with self.subTest(role=role):
                client = authorized_client(account_type=role)
                self.assertEqual(client.get(reverse("students_list")).status_code, 200)
                self.assertEqual(client.get(reverse("student_results"), {"stud_id": student.pk}).status_code, 200)
                response = client.post(reverse("students_by_requirements"), data={}, content_type="application/json")
                self.assertEqual(response.status_code, 200)

    def test_student_cannot_read_other_students_or_enumerate_participants(self):
        own = Participants.objects.create(part_rsv_id="ACL002")
        other = Participants.objects.create(part_rsv_id="ACL003")
        ParticipantsWithNames.objects.create(part_id=own.pk, part_rsv_id=own.part_rsv_id, student_name="Свой профиль")
        client = authorized_client("student", own)
        response = client.get(reverse("students_list"), {"student_id": own.pk})
        self.assertEqual([row["id"] for row in response.json()["data"]], [own.pk])
        self.assertEqual(client.get(reverse("student_portrait"), {"student_id": own.pk}).status_code, 200)
        for name, param in STUDENT_ROUTES.items():
            with self.subTest(name=name):
                self.assertEqual(client.get(reverse(name), {param: other.pk}).status_code, 403)
        for name in ("students_list", "get_filter_options_with_counts", "matching_students", "courses",
                     "gendox_geography_report", "duplicate_accounts", "get_lgm_growers", "audit_table_data"):
            with self.subTest(name=name):
                self.assertEqual(client.get(reverse(name)).status_code, 403)
        for name in ("students_by_requirements", "datasesh_extract_data", "audit_sql"):
            with self.subTest(name=name):
                self.assertEqual(client.post(reverse(name), data={}, content_type="application/json").status_code, 403)

    def test_unlinked_student_or_unknown_role_cannot_access_any_profile(self):
        for role in ("student", "invalid"):
            client = authorized_client(role)
            for name in ("students_list", "project_recommendations", "student_portrait"):
                with self.subTest(role=role, name=name):
                    self.assertEqual(client.get(reverse(name), {"student_id": 1}).status_code, 403)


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
