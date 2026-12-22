import json
import unittest

from django.test import Client
from django.urls import reverse

from portrait.endpoints.selectionService.student_selection import (
    calculate_requirements_score,
    find_students_by_requirements,
    parse_requirements,
)
from portrait.models import Institutions, Participants, Results, Specialties

from ..base import BaseTestCase, authorized_client


class ParseRequirementsTests(unittest.TestCase):
    def test_unknown_category(self):
        with self.assertRaises(ValueError):
            parse_requirements({"unknown": {}})

    def test_unknown_indicator(self):
        with self.assertRaises(ValueError):
            parse_requirements({"competencies": {"res_comp_fake": "high"}})

    def test_unknown_level(self):
        with self.assertRaises(ValueError):
            parse_requirements({"competencies": {"res_comp_leadership": "extreme"}})

    def test_empty_indicators_use_medium_level(self):
        filters = parse_requirements({"competencies": {}})
        self.assertEqual(filters["res_comp_leadership"], (400, 800, False))

    def test_levels_mapping(self):
        filters = parse_requirements(
            {"competencies": {"res_comp_leadership": "basic"}}
        )
        self.assertEqual(filters["res_comp_leadership"], (200, 800, False))

    def test_requirements_must_be_dicts(self):
        with self.assertRaises(ValueError):
            parse_requirements({"competencies": ["res_comp_leadership"]})


class RequirementsScoreTests(unittest.TestCase):
    def test_no_filters_returns_none(self):
        self.assertIsNone(calculate_requirements_score({"res_comp_leadership": 500}, {}))

    def test_max_value_gives_hundred(self):
        filters = {"res_comp_leadership": (400, 800, False)}
        score = calculate_requirements_score(
            {"res_comp_leadership": 800}, filters
        )
        self.assertEqual(score, 100.0)

    def test_min_value_gives_zero(self):
        filters = {"res_comp_leadership": (400, 800, False)}
        score = calculate_requirements_score(
            {"res_comp_leadership": 400}, filters
        )
        self.assertEqual(score, 0.0)


class FindStudentsByRequirementsTests(BaseTestCase):
    def setUp(self):
        self.client = authorized_client()
        self.high = Participants.objects.create(part_rsv_id="SEL001")
        Results.objects.create(
            res_participant=self.high, res_year="2024/2025", res_course=2,
            res_comp_leadership=700,
        )
        self.low = Participants.objects.create(part_rsv_id="SEL002")
        Results.objects.create(
            res_participant=self.low, res_year="2024/2025", res_course=2,
            res_comp_leadership=300,
        )

    def post(self, body):
        return self.client.post(
            reverse("students_by_requirements"),
            data=json.dumps(body),
            content_type="application/json",
        )

    def test_no_requirements_returns_all_with_null_score(self):
        response = self.post({})
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["total"], 2)
        self.assertTrue(all(
            student["matchScore"] is None for student in data["students"]
        ))

    def test_high_level_filters_low_scores(self):
        response = self.post({
            "requirements": {"competencies": {"res_comp_leadership": "high"}}
        })
        data = response.json()["data"]
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["students"][0]["studentId"], self.high.part_id)

    def test_match_score_is_sorted(self):
        response = self.post({
            "requirements": {"competencies": {"res_comp_leadership": "basic"}}
        })
        data = response.json()["data"]
        scores = [student["matchScore"] for student in data["students"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_course_filter(self):
        response = self.post({"courses": [1]})
        self.assertEqual(response.json()["data"]["total"], 0)

    def test_activity_filter_matches_any_selected_specialty_activity_before_pagination(self):
        software = Specialties.objects.create(spec_name="09.03.04 Программная инженерия")
        design = Specialties.objects.create(spec_name="Дизайн")
        Results.objects.filter(res_participant=self.high).update(res_edu_specialty=software)
        Results.objects.filter(res_participant=self.low).update(res_edu_specialty=design)
        body = {"specialtyActivities": ["software_development", "graphic_design"], "limit": 1}
        data = self.post(body).json()["data"]
        self.assertEqual(data["total"], 2)
        self.assertEqual(len(data["students"]), 1)
        self.assertIsNone(data["students"][0]["matchScore"])
        data = self.post({**body, "specialtyIds": [design.pk]}).json()["data"]
        self.assertEqual([row["studentId"] for row in data["students"]], [self.low.pk])
        self.assertEqual(self.post({**body, "courses": [1]}).json()["data"]["total"], 0)
        self.assertEqual(self.post({"specialtyActivities": ["teaching"]}).json()["data"]["total"], 0)

    def test_activity_filter_uses_latest_specialty_and_excludes_unknowns(self):
        teaching = Specialties.objects.create(spec_name="Педагогическое образование")
        Results.objects.filter(res_participant=self.high).update(res_edu_specialty=teaching)
        body = {"specialtyActivities": ["teaching"]}
        data = self.post(body).json()["data"]
        self.assertEqual([row["studentId"] for row in data["students"]], [self.high.pk])
        Results.objects.create(res_participant=self.high, res_year="2025/2026", res_course=3)
        self.assertEqual(self.post(body).json()["data"]["total"], 0)
        self.assertEqual(self.post({"specialtyActivities": []}).json()["data"]["total"], 2)

    def test_other_includes_only_unmapped_specialties_and_combines_with_activities(self):
        unknown = Specialties.objects.create(spec_name="Специальность вне классификатора")
        Results.objects.filter(res_participant=self.low).update(res_edu_specialty=unknown)
        body = {"specialtyActivities": ["other"]}
        data = self.post(body).json()["data"]
        self.assertEqual([row["studentId"] for row in data["students"]], [self.low.pk])

        design = Specialties.objects.create(spec_name="Дизайн")
        Results.objects.filter(res_participant=self.high).update(res_edu_specialty=design)
        self.assertEqual(self.post(body).json()["data"]["total"], 1)
        combined = self.post({"specialtyActivities": ["other", "graphic_design"]})
        self.assertEqual(combined.json()["data"]["total"], 2)

    def test_activity_filter_validation(self):
        for invalid in ("teaching", None, [123], [["teaching"]], ["unknown"]):
            with self.subTest(value=invalid):
                self.assertEqual(self.post({"specialtyActivities": invalid}).status_code, 400)
        for source in ({"projectId": 1}, {"projectInput": {"title": "Проект"}}):
            self.assertEqual(self.post({**source, "specialtyActivities": ["teaching"]}).status_code, 400)

    def test_institution_filter(self):
        target = Institutions.objects.create(inst_name="Тестовый университет")
        other = Institutions.objects.create(inst_name="Другой университет")

        inside = Participants.objects.create(part_rsv_id="SELINST1")
        Results.objects.create(
            res_participant=inside, res_year="2024/2025", res_course=2,
            res_institution=target,
        )
        outside = Participants.objects.create(part_rsv_id="SELINST2")
        Results.objects.create(
            res_participant=outside, res_year="2024/2025", res_course=2,
            res_institution=other,
        )

        response = self.post({"institution": target.inst_id})
        data = response.json()["data"]

        self.assertEqual(data["total"], 1)
        self.assertEqual(data["students"][0]["studentId"], inside.part_id)

    def test_invalid_institution(self):
        for value in ("", "Тестовый университет", "123", 0, -1, True):
            response = self.post({"institution": value})
            self.assertEqual(response.status_code, 400, msg=value)

    def test_invalid_limit(self):
        for limit in (0, 101):
            response = self.post({"limit": limit})
            self.assertEqual(response.status_code, 400)

    def test_negative_offset(self):
        response = self.post({"offset": -1})
        self.assertEqual(response.status_code, 400)

    def test_invalid_requirements_shape(self):
        response = self.post({"requirements": ["not-a-dict"]})
        self.assertEqual(response.status_code, 400)

    def test_wrong_method(self):
        response = self.client.get(reverse("students_by_requirements"))
        self.assertEqual(response.status_code, 405)
