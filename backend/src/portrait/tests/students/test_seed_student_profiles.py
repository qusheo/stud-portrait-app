"""Распределения синтетики и сохранность существующих данных при заполнении."""

from collections import Counter

from django.core.management.base import CommandError
from django.db import connection, transaction
import pytest

from portrait.constants import RsvMotivators as Mot, RsvValues as Val
from portrait.management.commands.seed_student_profiles import apply_interest_rows, apply_value_rows, build_plan
from portrait.management.seeding.student_profiles import generate_interests, generate_missing_values, interest_weights
from portrait.models import Participants, Results, Specialties
from studportrait_classifier.catalog import ALL_INTERESTS

from ..base import BaseTestCase
from .test_student_interests import create_interests_tables


def test_values_are_reproducible_preserve_existing_and_follow_motivators():
    row = {'res_id': 7, Val.FAMILY: 0}
    first = generate_missing_values(row, 42)
    assert first == generate_missing_values(row, 42)
    assert Val.FAMILY not in first
    assert all(200 <= score <= 800 for score in first.values())
    low = generate_missing_values({**row, **dict.fromkeys(Mot.list, 200)}, 42)
    high = generate_missing_values({**row, **dict.fromkeys(Mot.list, 800)}, 42)
    assert all(high[field] > low[field] for field in first)
    assert first != generate_missing_values(row, 43)


def test_value_distribution_has_low_patriotism_and_high_health():
    rows = [generate_missing_values({'res_id': index}, 42) for index in range(4000)]
    patriotism = [row[Val.PATRIOTISM] for row in rows]
    health = [row[Val.HEALTH] for row in rows]
    assert 300 < sum(patriotism) / len(rows) < 340
    assert 630 < sum(health) / len(rows) < 670
    assert sum(value < 400 for value in patriotism) / len(rows) > .8
    assert sum(value >= 600 for value in health) / len(rows) > .7
    assert len(set(health)) > 150


def test_interest_counts_follow_probabilities_without_duplicates():
    groups = Counter()
    for participant in range(6000):
        codes = generate_interests(participant, {}, None, 42)
        assert len(codes) == len(set(codes))
        assert set(codes) <= ALL_INTERESTS
        groups['few' if len(codes) <= 2 else 'many' if len(codes) >= 5 else 'usual'] += 1
    for group, probability in [('few', .2), ('usual', .7), ('many', .1)]:
        assert abs(groups[group] / 6000 - probability) < .025


def test_specialty_and_motivators_affect_interest_selection():
    baseline = interest_weights({}, None)
    technical = interest_weights({}, '09.03.04 Программная инженерия')
    assert technical['programming'] > 5 * baseline['programming']
    assert technical['charity'] == baseline['charity']
    altruistic = interest_weights({Mot.ALTRUISM: 800, Mot.COOPERATION: 800}, None)
    assert altruistic['charity'] > baseline['charity']
    assert altruistic['programming'] == baseline['programming']
    choices = [generate_interests(i, {}, 'Программная инженерия', 42) for i in range(1500)]
    generic = [generate_interests(i, {}, None, 42) for i in range(1500)]
    assert sum('programming' in codes for codes in choices) > 3 * sum('programming' in codes for codes in generic)
    assert choices[0] == generate_interests(0, {}, 'Программная инженерия', 42)


class SeedStudentProfilesTests(BaseTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        create_interests_tables()

    def setUp(self):
        with connection.cursor() as cursor:
            for code in sorted(ALL_INTERESTS):
                cursor.execute('INSERT INTO interests (code) VALUES (%s) ON CONFLICT DO NOTHING', [code])
        self.participant = Participants.objects.create(part_rsv_id='SEED_PROFILE_TEST')
        self.existing = Participants.objects.create(part_rsv_id='SEED_PROFILE_EXISTING')
        self.old = Results.objects.create(res_participant=self.participant, res_year='2024', res_val_health=777)
        specialty = Specialties.objects.create(spec_name='Программная инженерия')
        self.latest = Results.objects.create(
            res_participant=self.participant, res_year='2025', res_edu_specialty=specialty, res_mot_challenge=750,
        )
        with connection.cursor() as cursor:
            cursor.execute('INSERT INTO participant_interests VALUES (%s, %s)', [self.existing.pk, 'research'])

    def test_fill_preserves_existing_uses_latest_and_is_idempotent(self):
        plan = build_plan(42, lock=True)
        expected = generate_interests(self.participant.pk, {Mot.CHALLENGE: 750}, 'Программная инженерия', 42)
        generated = next(row for row in plan['interests'] if row['participant_id'] == self.participant.pk)
        assert generated['interests'] == expected
        assert self.existing.pk not in {row['participant_id'] for row in plan['interests']}
        with connection.cursor() as cursor:
            apply_value_rows(cursor, plan['values'])
            apply_interest_rows(cursor, plan['interests'])
            cursor.execute('SELECT interest_code FROM participant_interests WHERE participant_id = %s', [self.existing.pk])
            assert cursor.fetchall() == [('research',)]
        self.old.refresh_from_db()
        self.latest.refresh_from_db()
        assert self.old.res_val_health == 777
        assert self.latest.res_val_health is not None
        assert self.latest.res_mot_challenge == 750
        second = build_plan(42)
        assert second['values'] == []
        assert second['interests'] == []

    def test_interest_conflict_rolls_back_values(self):
        plan = build_plan(42)
        # Изменение интересов пользователем после расчёта плана.
        with connection.cursor() as cursor:
            cursor.execute('INSERT INTO participant_interests VALUES (%s, %s)', [self.participant.pk, 'research'])
        with pytest.raises(CommandError), transaction.atomic():
            with connection.cursor() as cursor:
                apply_value_rows(cursor, plan['values'])
                apply_interest_rows(cursor, plan['interests'])
        self.latest.refresh_from_db()
        assert self.latest.res_val_health is None
