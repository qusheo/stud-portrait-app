"""Заполнение пропусков синтетическими данными для тестирования подбора.

python manage.py seed_student_profiles --dry-run
python manage.py seed_student_profiles --seed 20261203

Ценности заполняются во всех строках Results только вместо NULL. Интересы
генерируются только участникам без выбранных интересов; специальность и
мотиваторы берутся из последней строки Results (как в подборе).
Отчёт сохраняет все созданные значения и связи для идентификации синтетики.
Повторный запуск сохраняет заполненные данные. Исторические результаты
мотиваторов, компетенции и пользовательские интересы не изменяются.
"""

from collections import Counter
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from portrait.constants import RsvMotivators, RsvValues, SyntheticStudentProfiles as Config
from portrait.management.seeding.student_profiles import generate_interests, generate_missing_values
from portrait.models import Participants, Results, Specialties
from studportrait_classifier.catalog import ALL_INTERESTS
from studportrait_classifier.specialties import specialty_activities


def plan_value_rows(seed, lock):
    results = Results.objects.order_by('res_id')
    if lock:
        results = results.select_for_update()
    fields = ['res_id', 'res_participant_id', 'res_edu_specialty_id', *RsvMotivators.list, *RsvValues.list]
    latest = {}
    values = []
    for row in results.values(*fields).iterator(chunk_size=Config.BATCH_SIZE):
        latest[row['res_participant_id']] = row
        generated = generate_missing_values(row, seed)
        if generated:
            values.append({'result_id': row['res_id'], 'values': generated})
    return values, latest


def plan_interest_rows(seed, latest, lock):
    participants = Participants.objects.order_by('part_id')
    if lock:
        participants = participants.select_for_update()
    participant_ids = list(participants.values_list('part_id', flat=True))
    with connection.cursor() as cursor:
        cursor.execute('SELECT code FROM interests')
        missing_codes = ALL_INTERESTS - {row[0] for row in cursor.fetchall()}
        if missing_codes:
            raise CommandError(f'В справочнике interests отсутствуют: {sorted(missing_codes)}')
        cursor.execute('SELECT DISTINCT participant_id FROM participant_interests')
        existing_interests = {row[0] for row in cursor.fetchall()}
    specialties = dict(Specialties.objects.values_list('spec_id', 'spec_name'))
    interests = []
    missing_motivators = 0
    unknown_specialty = 0
    for participant_id in participant_ids:
        if participant_id in existing_interests:
            continue
        row = latest.get(participant_id, {})
        specialty = specialties.get(row.get('res_edu_specialty_id'))
        missing_motivators += not any(row.get(field) is not None for field in RsvMotivators.list)
        unknown_specialty += specialty_activities(specialty) is None
        interests.append({
            'participant_id': participant_id,
            'interests': generate_interests(participant_id, row, specialty, seed),
        })
    return {
        'preserved_interest_profiles': len(set(participant_ids) & existing_interests),
        'interest_profiles_without_motivators': missing_motivators,
        'interest_profiles_without_known_specialty': unknown_specialty,
        'interests': interests,
    }


def build_plan(seed, lock=False):
    values, latest = plan_value_rows(seed, lock)
    return {
        'synthetic': True, 'seed': seed, 'generated_at': timezone.now().isoformat(),
        'description': 'Тестовые данные; связи с мотиваторами не являются диагностикой.',
        'values': values, **plan_interest_rows(seed, latest, lock),
    }


def summarize_plan(plan):
    value_stats = {}
    for field in RsvValues.list:
        scores = [row['values'][field] for row in plan['values'] if field in row['values']]
        value_stats[field] = {
            'count': len(scores), 'mean': round(sum(scores) / len(scores), 2) if scores else None,
            'below_400': sum(score < 400 for score in scores),
            'at_least_600': sum(score >= 600 for score in scores),
        }
    counts = Counter(len(row['interests']) for row in plan['interests'])
    return {
        'result_rows': len(plan['values']), 'values': value_stats,
        'interest_profiles': len(plan['interests']), 'interest_counts': dict(sorted(counts.items())),
        'interest_links': sum(count * frequency for count, frequency in counts.items()),
        'preserved_interest_profiles': plan['preserved_interest_profiles'],
        'interest_profiles_without_motivators': plan['interest_profiles_without_motivators'],
        'interest_profiles_without_known_specialty': plan['interest_profiles_without_known_specialty'],
    }


def apply_value_rows(cursor, rows):
    fields = RsvValues.list
    assignments = ', '.join(f'{field} = COALESCE(target.{field}, source.{field})' for field in fields)
    columns = ', '.join(['res_id', *fields])
    # Явные типы нужны, в том числе когда весь пакет содержит NULL в одном столбце.
    placeholder = '(' + ', '.join(['%s::integer'] * (len(fields) + 1)) + ')'
    for start in range(0, len(rows), Config.BATCH_SIZE):
        batch = rows[start:start + Config.BATCH_SIZE]
        params = [value for row in batch for value in [row['result_id'], *[row['values'].get(field) for field in fields]]]
        cursor.execute(
            f'UPDATE results AS target SET {assignments} '
            f'FROM (VALUES {", ".join([placeholder] * len(batch))}) AS source ({columns}) '
            'WHERE target.res_id = source.res_id', params,
        )


def apply_interest_rows(cursor, rows):
    for start in range(0, len(rows), Config.BATCH_SIZE):
        batch = rows[start:start + Config.BATCH_SIZE]
        links = [(row['participant_id'], code) for row in batch for code in row['interests']]
        cursor.execute(
            'INSERT INTO participant_interests (participant_id, interest_code) '
            'SELECT source.participant_id, source.interest_code FROM (VALUES '
            + ', '.join(['(%s::integer, %s::varchar)'] * len(links))
            + ') AS source (participant_id, interest_code) '
            'WHERE NOT EXISTS (SELECT 1 FROM participant_interests existing '
            'WHERE existing.participant_id = source.participant_id) '
            'ON CONFLICT (participant_id, interest_code) DO NOTHING',
            [value for link in links for value in link],
        )
        if cursor.rowcount != len(links):
            raise CommandError('Интересы изменились во время заполнения. Транзакция отменена; повторите запуск.')


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


class Command(BaseCommand):
    help = 'Заполняет пропуски синтетическими ценностями и интересами, сохраняя существующие данные.'

    def add_arguments(self, parser):
        parser.add_argument('--seed', type=int, default=Config.SEED)
        parser.add_argument('--dry-run', action='store_true', help='Рассчитать и сохранить отчёт без записи в БД.')
        parser.add_argument('--report', type=Path, help='JSON-журнал созданных значений (по умолчанию backend/seed_reports/).')

    def handle(self, *args, **options):
        report_path = options['report'] or (
            Path(__file__).resolve().parents[4] / 'seed_reports'
            / f'student_profiles_{timezone.now():%Y%m%dT%H%M%S%f}.json'
        )
        if report_path.exists():
            raise CommandError('Файл отчёта уже существует. Укажите новый путь, чтобы сохранить предыдущий журнал.')
        with transaction.atomic():
            if options['dry_run']:
                with connection.cursor() as cursor:
                    cursor.execute('SET TRANSACTION READ ONLY')
            plan = build_plan(options['seed'], lock=not options['dry_run'])
            plan['summary'] = summarize_plan(plan)
            plan['status'] = 'dry_run' if options['dry_run'] else 'transaction_pending'
            write_report(report_path, plan)
            if not options['dry_run']:
                with connection.cursor() as cursor:
                    apply_value_rows(cursor, plan['values'])
                    apply_interest_rows(cursor, plan['interests'])
        if not options['dry_run']:
            plan['status'] = 'applied'
            write_report(report_path, plan)
        self.stdout.write(json.dumps(plan['summary'], ensure_ascii=False, indent=2))
        self.stdout.write(self.style.SUCCESS(f'{plan["status"]}: {report_path}'))
