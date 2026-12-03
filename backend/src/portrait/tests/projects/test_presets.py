"""Эндпоинт пресетов К–М–Ц projects/presets/ (по теме и по проекту)."""
from datetime import timedelta

from django.test import Client
from django.urls import reverse
from django.utils import timezone

from portrait.models import ServiceLearningProject

from ..base import BaseTestCase, authorized_client


class ProjectPresetsTests(BaseTestCase):
    def setUp(self):
        self.client = authorized_client()
        self.project = ServiceLearningProject.objects.create(
            id=930001,
            title="Создание видеоролика о жизни бездомных животных",
            description="Информационное продвижение приюта.",
            desired_product="Серия видеороликов для приюта",
            period_end=timezone.localdate() + timedelta(days=30),
            categories=["Маркетинг и коммуникации"],
            url="https://sl.dobro.ru/project/930001",
        )

    def get(self, params):
        return self.client.get(reverse("project_presets"), params)

    def test_requires_authentication(self):
        response = Client().get(reverse("project_presets"), {"theme": "Экология"})
        self.assertEqual(response.status_code, 401)

    def test_theme_preset_uses_form_levels(self):
        response = self.get({"theme": "Экология"})
        self.assertEqual(response.status_code, 200)

        data = response.json()["data"]
        requirements = data["requirements"]
        self.assertEqual(
            requirements["values"], {"res_val_environment": "medium"}
        )
        self.assertEqual(data["presetVersion"], "1.0.0")

    def test_project_preset_uses_classifier_profile(self):
        response = self.get({"project_id": self.project.id})
        self.assertEqual(response.status_code, 200)
        profile = response.json()["data"]["profile"]
        self.assertEqual(profile["project_id"], self.project.id)
        self.assertIn("video_production", profile["activities"])
        self.assertTrue(profile["evidence"])

        requirements = response.json()["data"]["requirements"]
        # Категория «Маркетинг и коммуникации»
        self.assertIn("res_comp_communication", requirements["competencies"])
        # Видеопродакшн из профиля классификатора
        self.assertIn("res_mot_creativity", requirements["motivators"])

    def test_project_not_found(self):
        self.assertEqual(self.get({"project_id": 99999999}).status_code, 404)

    def test_unknown_theme(self):
        self.assertEqual(self.get({"theme": "Несуществующая"}).status_code, 400)

    def test_project_wins_when_both_params(self):
        # При одновременной передаче project_id приоритетнее theme
        response = self.get({"theme": "Экология", "project_id": self.project.id})
        self.assertEqual(response.status_code, 200)
        requirements = response.json()["data"]["requirements"]
        self.assertIn("res_comp_communication", requirements["competencies"])

    def test_requires_at_least_one_param(self):
        self.assertEqual(self.get({}).status_code, 400)
