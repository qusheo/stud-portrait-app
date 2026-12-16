import csv
import secrets
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from portrait.constants import (
    RsvCompetencies as COMP,
    RsvMotivators as MOT,
    RsvValues as VAL,
    SyntheticStudentProfiles as Config,
)
from portrait.management.seeding.student_profiles import (
    generate_interests,
    generate_missing_values,
    random_stream,
)
from portrait.models import (
    Academicperformances,
    Participants,
    Results,
    User as PortraitUser,
)
from studportrait_classifier.catalog import ALL_INTERESTS


TARGETS = {
    'student_3': 8344,
    'student_4': 8376,
    'student_5': 8399,
    'student_6': 8401,
    'student_7': 8410,
}

OLD_IDS = {
    'student_3': 3,
    'student_4': 4,
    'student_5': 5,
    'student_6': 6,
    'student_7': 7,
}

SEED = 20261212


class Command(BaseCommand):
    help = 'Подготовка пяти демонстрационных профилей и создание аккаунтов студентов'

    def handle(self, *args, **options):
        usernames = list(TARGETS)
        target_ids = list(TARGETS.values())
        DjangoUser = get_user_model()

        accounts = {
            account.django_user.username: account
            for account in PortraitUser.objects.filter(
                django_user__username__in=usernames
            ).select_related('django_user')
        }
        django_users = {
            user.username: user
            for user in DjangoUser.objects.filter(username__in=usernames)
        }

        participants = {
            p.part_id: p
            for p in Participants.objects.filter(part_id__in=target_ids)
        }

        if set(participants) != set(target_ids):
            raise CommandError('Не найдены все пять целевых участников.')

        for username, account in accounts.items():
            if account.account_type != PortraitUser.AccountType.STUDENT:
                raise CommandError(f'{username} не является студенческим аккаунтом.')

            if account.participant_id not in {
                OLD_IDS[username], TARGETS[username]
            }:
                raise CommandError(
                    f'{username} уже привязан к неожиданному участнику '
                    f'{account.participant_id}.'
                )

        for username, django_user in django_users.items():
            if username not in accounts and (
                django_user.is_staff or django_user.is_superuser
            ):
                raise CommandError(
                    f'Логин {username} занят привилегированной учётной записью.'
                )

        occupied = PortraitUser.objects.filter(
            participant_id__in=target_ids
        ).exclude(
            django_user__username__in=usernames
        ).values_list('participant_id', flat=True)

        if occupied.exists():
            raise CommandError('Один из выбранных участников уже имеет другой аккаунт.')

        plans = {}

        for username, participant_id in TARGETS.items():
            participant = participants[participant_id]

            result = Results.objects.filter(
                res_participant=participant
            ).select_related(
                'res_institution',
                'res_edu_level',
                'res_edu_form',
                'res_edu_specialty',
            ).order_by('-res_year', '-res_id').first()

            if result is None:
                raise CommandError(f'Нет результатов у участника {participant_id}.')

            if not any(getattr(result, f) is not None for f in COMP.list):
                raise CommandError(f'Нет компетенций у участника {participant_id}.')

            if not all(getattr(result, f) is not None for f in MOT.list):
                raise CommandError(f'Не все мотиваторы заполнены у {participant_id}.')

            education_fields = (
                'res_institution_id',
                'res_edu_level_id',
                'res_edu_form_id',
                'res_edu_specialty_id',
            )

            if not all(getattr(result, f) is not None for f in education_fields):
                raise CommandError(f'Не полностью заполнено образование у {participant_id}.')

            if not Academicperformances.objects.filter(
                perf_participant=participant
            ).exists():
                raise CommandError(f'Нет успеваемости у участника {participant_id}.')

            result_data = {'res_id': result.res_id}
            result_data.update({
                field: getattr(result, field) for field in MOT.list
            })

            updates = {}

            for field in COMP.list:
                if getattr(result, field) is None:
                    rng = random_stream(SEED, result.res_id, field)
                    updates[field] = rng.randint(
                        Config.SCORE_MIN, Config.SCORE_MAX
                    )

            updates.update(generate_missing_values(result_data, SEED))

            plans[username] = {
                'participant': participant,
                'result': result,
                'updates': updates,
                'result_data': result_data,
            }

        credentials = []
        passwords = {}

        for username, participant_id in TARGETS.items():
            participant = participants[participant_id]
            password = secrets.token_urlsafe(18)
            passwords[username] = password

            credentials.append({
                'part_id': participant.part_id,
                'rsv_id': participant.part_rsv_id,
                'display_name': f'Участник {participant.part_id}',
                'username': username,
                'password': password,
            })

        csv_path = Path.cwd() / 'student_accounts.csv'
        temp_path = csv_path.with_name('student_accounts.csv.tmp')

        if temp_path.exists():
            raise CommandError(f'Временный файл уже существует: {temp_path}')

        csv_path.parent.mkdir(parents=True, exist_ok=True)

        with temp_path.open('x', encoding='utf-8-sig', newline='') as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    'part_id',
                    'rsv_id',
                    'display_name',
                    'username',
                    'password',
                ],
            )
            writer.writeheader()
            writer.writerows(credentials)

        generated_interests = 0
        generated_competencies = 0
        generated_values = 0
        created_accounts = 0

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SELECT code FROM interests')
                    available_codes = {row[0] for row in cursor.fetchall()}

                    missing_codes = ALL_INTERESTS - available_codes
                    if missing_codes:
                        raise CommandError(
                            f'В справочнике interests отсутствуют коды: '
                            f'{sorted(missing_codes)}'
                        )

                    cursor.execute(
                        'SELECT DISTINCT participant_id FROM participant_interests'
                    )
                    existing_interest_ids = {
                        row[0] for row in cursor.fetchall()
                    }

                for username, participant_id in TARGETS.items():
                    if username in accounts:
                        continue

                    django_user = django_users.get(username)
                    if django_user is None:
                        django_user = DjangoUser.objects.create_user(
                            username=username
                        )

                    account = PortraitUser.objects.create(
                        django_user=django_user,
                        account_type=PortraitUser.AccountType.STUDENT,
                        participant=participants[participant_id],
                    )
                    accounts[username] = account
                    created_accounts += 1

                for username, participant_id in TARGETS.items():
                    plan = plans[username]
                    participant = plan['participant']
                    result = plan['result']
                    updates = plan['updates']

                    for field, value in updates.items():
                        setattr(result, field, value)

                    if updates:
                        result.save(update_fields=list(updates))

                    generated_competencies += sum(
                        field in COMP.list for field in updates
                    )
                    generated_values += sum(
                        field in VAL.list for field in updates
                    )

                    if participant_id not in existing_interest_ids:
                        specialty = result.res_edu_specialty.spec_name

                        interest_codes = generate_interests(
                            participant_id,
                            plan['result_data'],
                            specialty,
                            SEED,
                        )

                        with connection.cursor() as cursor:
                            for code in interest_codes:
                                cursor.execute(
                                    'INSERT INTO participant_interests '
                                    '(participant_id, interest_code) '
                                    'VALUES (%s, %s) '
                                    'ON CONFLICT (participant_id, interest_code) '
                                    'DO NOTHING',
                                    [participant_id, code],
                                )

                        generated_interests += len(interest_codes)

                    account = accounts[username]
                    account.participant = participant
                    account.save(update_fields=['participant'])

                    django_user = account.django_user
                    django_user.set_password(passwords[username])
                    django_user.save(update_fields=['password'])

            temp_path.replace(csv_path)

        except Exception:
            temp_path.unlink(missing_ok=True)
            raise

        self.stdout.write(self.style.SUCCESS('Демонстрационные профили обновлены.'))
        self.stdout.write(f'Создано аккаунтов: {created_accounts}')
        self.stdout.write(f'Обработано аккаунтов: {len(TARGETS)}')
        self.stdout.write(f'Дозаполнено компетенций: {generated_competencies}')
        self.stdout.write(f'Добавлено ценностей: {generated_values}')
        self.stdout.write(f'Добавлено связей интересов: {generated_interests}')
        self.stdout.write(f'Курсы и успеваемость сохранены без изменений.')
        self.stdout.write(f'CSV с новыми паролями: {csv_path.resolve()}')
