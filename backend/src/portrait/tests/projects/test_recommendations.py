"""Персональные рекомендации проектов Добро.рф студенту."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from portrait.constants import RsvMotivators
from portrait.endpoints.selectionService.utils.projectToResultsMap import calculate_project_type_score
from portrait.models import (
    Participants,
    Results,
    ServiceLearningProject,
    Specialties,
    User as PortraitUser,
)

from ..base import BaseTestCase

TODAY = timezone.localdate()


def test_project_type_score_accepts_decimal_results_and_missing_fields():
    profile = {RsvMotivators.CREATIVITY: Decimal("700"), RsvMotivators.RECOGNITION: Decimal("500")}
    result = calculate_project_type_score(profile, "media")
    assert result["score"] == 0.25
    assert result["details"] == {"competencies": None, "motivators": 0.25, "values": None}


def create_interests_tables():
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS interests (code text PRIMARY KEY)"
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS participant_interests (
                participant_id integer NOT NULL,
                interest_code text NOT NULL,
                UNIQUE (participant_id, interest_code)
            )
            """
        )
        for code in ("photo_video", "animal_welfare"):
            cursor.execute(
                "INSERT INTO interests (code) VALUES (%s) ON CONFLICT DO NOTHING",
                [code],
            )


def make_project(project_id, **overrides):
    defaults = {
        "id": project_id,
        "title": "Создание видеоролика о жизни бездомных животных",
        "description": "Информационное продвижение приюта для животных.",
        "organization": "Приют «Друг»",
        "period_start": TODAY,
        "period_end": TODAY + timedelta(days=30),
        "desired_product": "Серия видеороликов для приюта",
        "categories": ["Маркетинг и коммуникации"],
        "url": f"https://sl.dobro.ru/project/{project_id}",
    }
    defaults.update(overrides)
    return ServiceLearningProject.objects.create(**defaults)


class RecommendationsTests(BaseTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        create_interests_tables()

    def setUp(self):
        self.client = Client()
        self.student = Participants.objects.create(part_rsv_id="REC001")
        journalism = Specialties.objects.create(spec_name="Журналистика")
        Results.objects.create(
            res_participant=self.student, res_year="2024/2025", res_course=2,
            res_edu_specialty=journalism, res_mot_creativity=700,
        )
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO participant_interests (participant_id, interest_code)
                VALUES (%s, 'photo_video') ON CONFLICT DO NOTHING
                """,
                [self.student.part_id],
            )

        django_user = get_user_model().objects.create_user(
            username="rec_tester", password="password"
        )
        PortraitUser.objects.create(
            django_user=django_user,
            account_type=PortraitUser.AccountType.STUDENT,
            participant=self.student,
        )
        self.user = django_user

        self.actual = make_project(920001)
        self.expired = make_project(
            920002,
            title="Старый проект",
            period_end=TODAY - timedelta(days=1),
        )

    def login(self):
        self.client.force_login(self.user)

    def get(self, student_id):
        return self.client.get(
            reverse("project_recommendations"), {"student_id": student_id}
        )

    def test_requires_authentication(self):
        self.assertEqual(self.get(self.student.part_id).status_code, 401)

    def test_student_cannot_view_foreign_recommendations(self):
        self.login()
        self.assertEqual(self.get(self.student.part_id + 100).status_code, 403)

    def test_unknown_student_returns_404(self):
        admin = get_user_model().objects.create_user(
            username="rec_admin_404", password="password"
        )
        PortraitUser.objects.create(
            django_user=admin,
            account_type=PortraitUser.AccountType.ADMIN,
        )
        self.client.force_login(admin)

        self.assertEqual(self.get(99999999).status_code, 404)

    def test_recommendations_for_own_profile(self):
        self.login()
        response = self.get(self.student.part_id)
        self.assertEqual(response.status_code, 200)

        data = response.json()["data"]
        self.assertEqual(data["studentId"], self.student.part_id)
        self.assertTrue(data["personalizationComplete"])

        # Завершённый проект исключён
        ids = [item["id"] for item in data["projects"]]
        self.assertIn(self.actual.id, ids)
        self.assertNotIn(self.expired.id, ids)

        top = data["projects"][0]
        self.assertGreater(top["matchScore"], 0)
        self.assertGreater(
            top["matchBreakdown"]["interests"]["score"], 0
        )
        matched = top["matchBreakdown"]["interests"]["matches"]
        self.assertTrue(any(m["interest"] == "photo_video" for m in matched))

    def test_without_interests_projects_not_excluded(self):
        self.login()
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM participant_interests WHERE participant_id = %s",
                [self.student.part_id],
            )

        response = self.get(self.student.part_id)
        data = response.json()["data"]

        self.assertFalse(data["personalizationComplete"])
        self.assertGreater(len(data["projects"]), 0)
        for item in data["projects"]:
            self.assertIsNone(item["matchBreakdown"]["interests"]["score"])

    def test_admin_without_participant_can_view(self):
        admin = get_user_model().objects.create_user(
            username="rec_admin", password="password"
        )
        PortraitUser.objects.create(
            django_user=admin,
            account_type=PortraitUser.AccountType.ADMIN,
        )
        self.client.force_login(admin)

        self.assertEqual(self.get(self.student.part_id).status_code, 200)

    def test_invalid_params(self):
        self.login()
        self.assertEqual(self.client.get(
            reverse("project_recommendations")
        ).status_code, 400)
        self.assertEqual(self.client.get(
            reverse("project_recommendations"),
            {"student_id": self.student.part_id, "limit": 0},
        ).status_code, 400)
