"""Подбор студентов под проект Добро.рф (projectId в students/by-requirements/)."""
import json
from datetime import timedelta

from django.db import connection
from django.urls import reverse
from django.utils import timezone

from portrait.models import (
    Participants,
    Results,
    ServiceLearningProject,
    Specialties,
)

from ..base import BaseTestCase, authorized_client

PROJECT = {
    "id": 910001,
    "title": "Создание видеоролика о жизни бездомных животных",
    "description": "Информационное продвижение приюта для животных.",
    "organization": "Приют «Друг»",
    "period_start": timezone.localdate(),
    "period_end": timezone.localdate() + timedelta(days=30),
    "desired_product": "Серия видеороликов для приюта",
    "categories": ["Маркетинг и коммуникации"],
    "url": "https://sl.dobro.ru/project/910001",
}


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


def add_interest(participant_id, code):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO participant_interests (participant_id, interest_code)
            VALUES (%s, %s) ON CONFLICT DO NOTHING
            """,
            [participant_id, code],
        )


class ProjectSelectionTests(BaseTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        create_interests_tables()

    def setUp(self):
        self.client = authorized_client()
        self.project = ServiceLearningProject.objects.create(**PROJECT)

        journalism = Specialties.objects.create(spec_name="Журналистика")
        law = Specialties.objects.create(spec_name="Юриспруденция")

        self.matching = Participants.objects.create(part_rsv_id="PSEL001")
        Results.objects.create(
            res_participant=self.matching, res_year="2024/2025", res_course=2,
            res_edu_specialty=journalism, res_comp_leadership=700,
        )
        add_interest(self.matching.part_id, "photo_video")

        self.plain = Participants.objects.create(part_rsv_id="PSEL002")
        Results.objects.create(
            res_participant=self.plain, res_year="2024/2025", res_course=2,
            res_edu_specialty=law, res_comp_leadership=300,
        )

    def post(self, body):
        return self.client.post(
            reverse("students_by_requirements"),
            data=json.dumps(body),
            content_type="application/json",
        )

    def test_unknown_project_returns_404(self):
        response = self.post({"projectId": 424242})
        self.assertEqual(response.status_code, 404)

    def test_expired_project_is_rejected(self):
        self.project.period_end = timezone.localdate() - timedelta(days=1)
        self.project.save()

        response = self.post({"projectId": self.project.id})
        self.assertEqual(response.status_code, 400)

    def test_invalid_project_id(self):
        for value in ("abc", -5, 1.5):
            response = self.post({"projectId": value})
            self.assertEqual(response.status_code, 400, msg=value)

    def test_matching_student_ranks_first_with_breakdown(self):
        response = self.post({"projectId": self.project.id})
        self.assertEqual(response.status_code, 200)

        students = response.json()["data"]["students"]
        self.assertEqual(len(students), 2)

        first, second = students
        self.assertEqual(first["studentId"], self.matching.part_id)
        self.assertEqual(first["studentCode"], "PSEL001")
        self.assertEqual(first["specialty"], "Журналистика")
        self.assertIn("institution", first)
        self.assertGreater(first["matchScore"], second["matchScore"])

        breakdown = first["matchBreakdown"]
        self.assertIn("interests", breakdown)
        self.assertIn("specialty", breakdown)
        self.assertIn("mcv", breakdown)
        self.assertGreater(breakdown["interests"]["score"], 0)
        self.assertEqual(breakdown["mcv"]["score"], None)

    def test_missing_signals_reduce_coverage_not_score_to_zero(self):
        response = self.post({"projectId": self.project.id})
        students = {
            s["studentId"]: s for s in response.json()["data"]["students"]
        }

        matching = students[self.matching.part_id]
        plain = students[self.plain.part_id]

        # Интересы + специальность доступны, М-Ц-К без требований — нет
        self.assertAlmostEqual(matching["matchCoverage"], 0.6, places=2)
        # Без интересов остаётся только специальность; None не превращается в 0
        self.assertAlmostEqual(plain["matchCoverage"], 0.3, places=2)
        self.assertIsNone(plain["matchBreakdown"]["interests"]["score"])

    def test_preset_requirements_still_apply_with_project(self):
        response = self.post({
            "projectId": self.project.id,
            "requirements": {"competencies": {"res_comp_leadership": "high"}},
        })
        data = response.json()["data"]

        self.assertEqual(data["total"], 1)
        student = data["students"][0]
        self.assertEqual(student["studentId"], self.matching.part_id)
        self.assertIsNotNone(student["matchBreakdown"]["mcv"]["score"])

    def test_preset_values_used_as_sent(self):
        # Пресет применяется как отправлен: «basic» (200-800) пропускает обоих,
        # «high» (600-800) — только студента с 700
        response = self.post({
            "projectId": self.project.id,
            "requirements": {"competencies": {"res_comp_leadership": "basic"}},
        })
        self.assertEqual(response.json()["data"]["total"], 2)

    def test_without_project_response_format_unchanged(self):
        response = self.post({})
        students = response.json()["data"]["students"]

        self.assertEqual(len(students), 2)
        for student in students:
            self.assertNotIn("matchBreakdown", student)
            self.assertIsNone(student["matchScore"])

    def test_reviewed_passport_uses_existing_ranking_and_only_submitted_requirements(self):
        response = self.post({
            "projectInput": {
                "source_kind": "university_passport",
                "title": "Помощь приюту",
                "goal": "Создать видеоролик",
            },
            "requirements": {"competencies": {"res_comp_leadership": "basic"}},
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["students"][0]["studentId"], self.matching.part_id)
        self.assertGreater(data["students"][0]["matchBreakdown"]["interests"]["score"], 0)
        self.assertIsNotNone(data["students"][0]["matchBreakdown"]["mcv"]["score"])

    def test_catalogue_and_reviewed_project_sources_are_mutually_exclusive(self):
        response = self.post({
            "projectId": self.project.id,
            "projectInput": {"source_kind": "free_topic", "title": "Проект"},
        })
        self.assertEqual(response.status_code, 400)

    def test_reviewed_source_requires_search_permission(self):
        self.client = authorized_client(account_type="student")
        response = self.post({"projectInput": {"source_kind": "free_topic", "title": "Проект"}})
        self.assertEqual(response.status_code, 403)
