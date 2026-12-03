from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from ..base import authorized_client, create_account


class ProjectSourceAnalysisTests(TestCase):
    def setUp(self):
        self.client = authorized_client()
        self.passport_url = reverse("project_passport_analysis")
        self.topic_url = reverse("project_free_topic_analysis")

    def test_analysis_requires_the_target_search_role(self):
        self.assertEqual(Client().post(self.topic_url, {}).status_code, 401)
        student = authorized_client(account_type="student")
        self.assertEqual(student.post(self.topic_url, {}).status_code, 403)
        self.assertEqual(student.post(self.passport_url, {}).status_code, 403)

    def test_analysis_uses_django_csrf_validation(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(create_account(account_type="centre"))
        body = {"title": "Разработка сайта", "description": "Помощь приюту", "desired_product": "Сайт приюта"}
        self.assertEqual(client.post(self.topic_url, body, content_type="application/json").status_code, 403)
        token = client.get(reverse("auth_csrf")).json()["csrfToken"]
        response = client.post(self.topic_url, body, content_type="application/json", headers={"x-csrftoken": token})
        self.assertEqual(response.status_code, 200)

    def test_analysis_returns_reviewable_fields_and_form_requirements(self):
        file = SimpleUploadedFile("passport.txt", (
            "Название проекта: Помощь приюту\n"
            "Команда проекта: Фамилия участника\n"
            "Цель проекта: Создать видеоролик\n"
        ).encode())
        response = self.client.post(self.passport_url, {"file": file})
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["project_input"]["goal"], "Создать видеоролик")
        self.assertIn("video_production", data["profile"]["products"])
        self.assertIn("competencies", data["requirements"])
        self.assertNotIn("Фамилия участника", repr(data))

    def test_validation_errors_use_the_api_envelope(self):
        invalid_file = SimpleUploadedFile("passport.doc", b"old format")
        response = self.client.post(self.passport_url, {"file": invalid_file})
        self.assertEqual(response.status_code, 422)
        self.assertFalse(response.json()["ok"])
        response = self.client.post(self.topic_url, {"tasks": [1]}, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_free_topic_requires_title_description_and_product(self):
        valid = {"title": "Экология", "description": "Создать видеоролик", "desired_product": "Видеоролик"}
        for field in valid:
            for value in (None, "", "   "):
                with self.subTest(field=field, value=value):
                    response = self.client.post(self.topic_url, {**valid, field: value}, content_type="application/json")
                    self.assertEqual(response.status_code, 400)
        response = self.client.post(self.topic_url, valid, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("video_production", response.json()["data"]["profile"]["activities"])
