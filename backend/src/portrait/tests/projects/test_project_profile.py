"""Адаптация ORM ServiceLearningProject к классификатору и кеш профиля."""
from datetime import timedelta

from django.utils import timezone

from studportrait_classifier import classify_project
from studportrait_classifier.core import CLASSIFIER_VERSION
from studportrait_classifier.django_adapter import project_cache_key

from portrait.endpoints.projects.profile import get_project_profile
from portrait.models import ServiceLearningProject

from ..base import BaseTestCase


def make_project(**overrides):
    defaults = {
        "id": 900001,
        "title": "Создание видеоролика о жизни бездомных животных",
        "description": "Информационное продвижение приюта для животных.",
        "organization": "Приют «Друг»",
        "period_start": timezone.localdate(),
        "period_end": timezone.localdate() + timedelta(days=30),
        "target_audience": "Все желающие",
        "desired_product": "Серия видеороликов для приюта",
        "categories": ["Маркетинг и коммуникации"],
        "url": "https://sl.dobro.ru/project/900001",
    }
    defaults.update(overrides)
    return ServiceLearningProject.objects.create(**defaults)


class OrmAdapterTests(BaseTestCase):
    def test_orm_object_is_classified(self):
        project = make_project()
        profile = classify_project(project)

        self.assertEqual(profile["project_id"], project.id)
        self.assertEqual(profile["classifier_version"], CLASSIFIER_VERSION)
        self.assertIn("video_production", profile["activities"])
        self.assertGreater(profile["interests"]["animal_welfare"], 0)

    def test_empty_fields_do_not_crash(self):
        project = make_project(
            id=900002,
            description=None,
            target_audience=None,
            desired_product=None,
            categories=[],
        )
        profile = classify_project(project)

        self.assertEqual(profile["project_id"], 900002)
        self.assertEqual(profile["unknown_categories"], [])

    def test_multiple_official_categories(self):
        project = make_project(
            id=900003, categories=["Экология", "Юриспруденция"]
        )
        profile = classify_project(project)

        self.assertGreater(profile["interests"]["nature_protection"], 0)
        self.assertGreater(profile["interests"]["law_safety"], 0)

    def test_unknown_category_is_reported_not_mapped(self):
        project = make_project(
            id=900004, categories=["Придуманное направление"]
        )
        profile = classify_project(project)

        self.assertEqual(
            profile["unknown_categories"], ["Придуманное направление"]
        )


class CacheKeyTests(BaseTestCase):
    def test_key_changes_with_content(self):
        project = make_project()
        base_key = project_cache_key(project)

        for field, value in (
            ("title", "Другое название"),
            ("description", "Другое описание"),
            ("desired_product", "Другой продукт"),
            ("target_audience", "Другая аудитория"),
            ("categories", ["Экология"]),
        ):
            changed = ServiceLearningProject(
                id=project.id,
                title=project.title,
                description=project.description,
                desired_product=project.desired_product,
                target_audience=project.target_audience,
                categories=list(project.categories),
                url=project.url,
            )
            setattr(changed, field, value)
            self.assertNotEqual(
                project_cache_key(changed), base_key, msg=field
            )

    def test_key_stable_for_same_content(self):
        project = make_project()
        same = ServiceLearningProject.objects.get(pk=project.id)
        self.assertEqual(project_cache_key(project), project_cache_key(same))

    def test_sync_timestamp_does_not_change_key(self):
        project = make_project()
        key_before = project_cache_key(project)
        project.last_imported_at = timezone.now()
        self.assertEqual(project_cache_key(project), key_before)


class GetProjectProfileTests(BaseTestCase):
    def test_returns_classifier_profile(self):
        project = make_project()
        profile = get_project_profile(project)

        self.assertEqual(profile["project_id"], project.id)
        self.assertEqual(profile["classifier_version"], CLASSIFIER_VERSION)

    def test_cache_fallback_returns_same_result(self):
        project = make_project()
        first = get_project_profile(project)
        second = get_project_profile(project)

        self.assertEqual(first, second)
