import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from portrait.models import (
    Institutions,
    Teacher,
    TeacherEducation,
    TeacherDiscipline,
)


def decode_copy_value(value):
    """Декодирует экранирование PostgreSQL COPY TEXT."""
    if value == r"\N":
        return None

    result = []
    i = 0

    escapes = {
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "\\": "\\",
    }

    while i < len(value):
        if value[i] != "\\":
            result.append(value[i])
            i += 1
            continue

        i += 1
        if i >= len(value):
            result.append("\\")
            break

        char = value[i]

        if char in escapes:
            result.append(escapes[char])
            i += 1
        elif char == "x":
            match = re.match(r"[0-9a-fA-F]{1,2}", value[i + 1:])
            if match:
                result.append(chr(int(match.group(0), 16)))
                i += 1 + len(match.group(0))
            else:
                result.append("x")
                i += 1
        elif char in "01234567":
            match = re.match(r"[0-7]{1,3}", value[i:])
            result.append(chr(int(match.group(0), 8)))
            i += len(match.group(0))
        else:
            result.append(char)
            i += 1

    return "".join(result)


def parse_dump(path):
    lines = path.read_text(encoding="utf-8").splitlines()

    copy_index = next(
        (
            i for i, line in enumerate(lines)
            if line.startswith("COPY public.teacher (")
        ),
        None,
    )

    if copy_index is None:
        raise CommandError("В дампе не найдена таблица public.teacher")

    match = re.search(r"\((.*)\)\s+FROM stdin;", lines[copy_index])
    if not match:
        raise CommandError("Не удалось прочитать заголовок COPY")

    columns = [
        item.strip().strip('"')
        for item in match.group(1).split(",")
    ]

    required = {
        "id", "source_row", "name", "gender", "position",
        "disciplines", "institution", "edu_level",
        "academic_degree", "academic_title", "qualification",
        "experience", "education_details",
        "professional_development", "professional_retraining",
        "source_url",
    }

    missing = required - set(columns)
    if missing:
        raise CommandError(f"В дампе отсутствуют поля: {sorted(missing)}")

    json_fields = (
        "disciplines",
        "education_details",
        "professional_development",
        "professional_retraining",
    )

    records = []

    for line_number, line in enumerate(
        lines[copy_index + 1:],
        start=copy_index + 2,
    ):
        if line == r"\.":
            break

        values = line.split("\t")
        if len(values) != len(columns):
            raise CommandError(
                f"Некорректная строка дампа: {line_number}"
            )

        record = dict(zip(
            columns,
            [decode_copy_value(value) for value in values],
        ))

        for field in json_fields:
            try:
                value = json.loads(record[field]) if record[field] else []
            except (ValueError, TypeError) as exc:
                raise CommandError(
                    f"Ошибка JSON в строке {line_number}, поле {field}"
                ) from exc

            if not isinstance(value, list):
                raise CommandError(
                    f"Поле {field} должно содержать JSON-список"
                )

            record[field] = value

        for field in ("id", "source_row", "experience"):
            value = record[field]
            record[field] = int(value) if value is not None else None

        if not record["id"] or not record["name"] or not record["institution"]:
            raise CommandError(
                f"Не заполнены обязательные поля в строке {line_number}"
            )

        records.append(record)

    ids = [record["id"] for record in records]
    if len(ids) != len(set(ids)):
        raise CommandError("В дампе обнаружены повторяющиеся ID")

    source_rows = [
        record["source_row"]
        for record in records
        if record["source_row"] is not None
    ]
    if len(source_rows) != len(set(source_rows)):
        raise CommandError("В дампе обнаружены повторяющиеся source_row")

    return records


def prepare_education(record):
    parts = record["education_details"]

    education_type = (
        parts[0] if parts
        else (record["edu_level"] or "")
    )

    if len(parts) > 2:
        direction = " ".join(parts[1:-1])
        qualification = parts[-1]
    elif len(parts) == 2:
        direction = parts[1]
        qualification = record["qualification"] or ""
    else:
        direction = ""
        qualification = record["qualification"] or ""

    if not any((education_type, direction, qualification)):
        return None

    return education_type, direction, qualification


class Command(BaseCommand):
    help = "Переносит преподавателей из старого PostgreSQL COPY-дампа"

    def add_arguments(self, parser):
        parser.add_argument("dump", type=Path)
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Выполнить импорт. Без этого флага работает только проверка.",
        )
        parser.add_argument("--min-rows", type=int, default=1000)

    def handle(self, *args, **options):
        path = options["dump"]

        if not path.is_file():
            raise CommandError(f"Файл не найден: {path}")

        records = parse_dump(path)

        if len(records) < options["min_rows"]:
            raise CommandError(
                f"Найдено только {len(records)} записей. "
                f"Минимум: {options['min_rows']}"
            )

        if Teacher.objects.exists() or TeacherEducation.objects.exists() \
                or TeacherDiscipline.objects.exists():
            raise CommandError(
                "Таблицы преподавателей уже содержат данные. "
                "Импорт остановлен, существующие записи не изменены."
            )

        institution_map = {}

        for name in {record["institution"] for record in records}:
            matches = list(
                Institutions.objects.filter(
                    inst_name__iexact=name
                ).values_list("inst_id", flat=True)
            )

            if len(matches) != 1:
                raise CommandError(
                    f"Для учреждения «{name}» найдено совпадений: "
                    f"{len(matches)}. Импорт остановлен."
                )

            institution_map[name] = matches[0]

        teachers = []
        educations = []
        disciplines = []

        for record in records:
            teacher_id = record["id"]

            teachers.append(Teacher(
                id=teacher_id,
                source_row=record["source_row"],
                name=record["name"],
                gender=record["gender"],
                position=record["position"],
                institution_id=institution_map[record["institution"]],
                academic_degree=record["academic_degree"],
                academic_title=record["academic_title"],
                experience=record["experience"],
                professional_development=record["professional_development"],
                professional_retraining=record["professional_retraining"],
                source_url=record["source_url"] or "",
            ))

            education = prepare_education(record)
            if education:
                educations.append(TeacherEducation(
                    teacher_id=teacher_id,
                    education_type=education[0],
                    direction=education[1],
                    qualification=education[2],
                ))

            for discipline in dict.fromkeys(record["disciplines"]):
                if discipline:
                    disciplines.append(TeacherDiscipline(
                        teacher_id=teacher_id,
                        name=discipline,
                    ))

        self.stdout.write(self.style.SUCCESS(
            f"Проверка пройдена: {len(teachers)} преподавателей, "
            f"{len(educations)} записей образования, "
            f"{len(disciplines)} дисциплин."
        ))

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING(
                    "Это предварительный просмотр. "
                    "База данных не изменена. "
                    "Для импорта потребуется флаг --apply."
                )
            )
            return

        with transaction.atomic():
            Teacher.objects.bulk_create(teachers, batch_size=500)
            TeacherEducation.objects.bulk_create(
                educations, batch_size=500
            )
            TeacherDiscipline.objects.bulk_create(
                disciplines, batch_size=500
            )

            # Синхронизация последовательности ID после сохранения
            # исходных идентификаторов преподавателей.
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT setval(
                        pg_get_serial_sequence('public.teacher', 'id'),
                        COALESCE((SELECT MAX(id) FROM public.teacher), 1),
                        EXISTS(SELECT 1 FROM public.teacher)
                    )
                """)

        self.stdout.write(self.style.SUCCESS(
            "Импорт завершён. "
            f"Преподавателей: {len(teachers)}; "
            f"образование: {len(educations)}; "
            f"дисциплины: {len(disciplines)}."
        ))