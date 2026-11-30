"""Загрузка Excel с результатами РСВ-тестирования."""

import datetime

from django.db import transaction
from django.utils import timezone

from ...constants import (
    RsvCompetencies as COMP,
    RsvCourses as CUR,
    RsvMotivators as MOT,
    RsvValues as VAL,
    TableTestResults as tRES,
)
from ...models import (
    Competencecenters,
    Courseresults,
    Educationlevels,
    Institutions,
    Participants,
    Results,
    Specialties,
    Studentmapping,
    Studyforms,
)
from ..dataload import clean_value, parse_gender
from ..helpers.common import ResponseError
from .common import find_columns, iter_sheet_rows, normalize_header, open_workbook, parse_score

SHEETS = {
    "Связь ФИО и ID": {
        "key": "rsv_id",
        "fields": ["rsv_id", "student_name", "student_gender", "email"],
    },
    "Сравнение по компетенциям": {
        "key": "part_rsv_id",
        "fields": [
            "center_name", "inst_name", "edu_level_name", "form_name", "spec_name",
            "part_rsv_id", "part_gender", "part_course_num",
            "res_year", "res_course_num", "res_high_potential", "res_summary_report",
            *COMP.list,
        ],
    },
    "Мотивационный профиль": {
        "key": "part_rsv_id",
        "fields": ["part_rsv_id", "res_year", *MOT.list],
    },
    "Ценностный профиль": {
        "key": "part_rsv_id",
        "fields": ["part_rsv_id", "res_year", *VAL.list],
    },
    "Образовательные курсы": {
        "key": "part_rsv_id",
        "fields": ["part_rsv_id", *CUR.list],
    },
}

# Алиасы заголовков широкого однолистового формата (выгрузка КЦП).
_WIDE_EXTRA_ALIASES = {
    "следование_правилам": COMP.RULE_COMPLY,
    "заработок": "res_mot_salary",
    "смысл": "res_mot_purpose",
    "традиция": "res_mot_tradition",
    "условия_труда": "res_mot_work_conditions",
    "здоровый_образ_жизни": "res_val_health",
    "семейные_ценности": "res_val_family",
    "сохранение_природы": "res_val_environment",
}

_WIDE_PARTICIPANT_ALIASES = {
    "id_участника_проекта": "part_rsv_id",
    "id_корпоративный_email": "uni_id",
    "вуз": "inst_name",
    "цк": "center_name",
    "пол": "part_gender",
    "курс": "course",
    "уровень_подготовки": "edu_level_name",
    "форма_обучения": "form_name",
    "специальность/направление": "spec_name",
    "высокопотенциальный_участник": "res_high_potential",
}

_COURSE_NAMES = {
    "первый": 1, "второй": 2, "третий": 3,
    "четвёртый": 4, "четвертый": 4, "пятый": 5, "шестой": 6,
}


def _wide_alias_queue() -> dict:
    """Очередь полей по нормализованному заголовку (для дублей заголовков)."""
    queue = {}
    for field in COMP.list:
        queue.setdefault(normalize_header(COMP.names[field]), []).append(field)
        queue.setdefault(normalize_header(field), []).append(field)
    for field in MOT.list:
        queue.setdefault(normalize_header(MOT.names[field]), []).append(field)
        queue.setdefault(normalize_header(field), []).append(field)
    for field in VAL.list:
        queue.setdefault(normalize_header(VAL.names[field]), []).append(field)
        queue.setdefault(normalize_header(field), []).append(field)
    for alias, field in _WIDE_EXTRA_ALIASES.items():
        queue.setdefault(alias, []).append(field)
    for alias, field in _WIDE_PARTICIPANT_ALIASES.items():
        queue.setdefault(alias, []).append(field)
    return queue


def _courses_alias_queue() -> dict:
    """Очередь полей листа курсов: русские и английские заголовки."""
    queue = {"part_rsv_id": ["part_rsv_id"], "id_участника_проекта": ["part_rsv_id"]}
    for field in CUR.list:
        queue.setdefault(normalize_header(CUR.names[field]), []).append(field)
        queue.setdefault(normalize_header(field), []).append(field)
    return queue


def _find_alias_columns(worksheet, queue, key_field="part_rsv_id", scan_rows=10, min_matches=5):
    """Находит строку заголовков по очереди алиасов и маппит поля на колонки.

    Дублирующиеся заголовки (например «Саморазвитие» в компетенциях и
    мотиваторах) распределяются по порядку следования полей в очереди.
    """
    for row in worksheet.iter_rows(min_row=1, max_row=scan_rows):
        headers = [normalize_header(cell.value) for cell in row]
        if sum(1 for header in headers if header in queue) < min_matches:
            continue

        remaining = {key: list(fields) for key, fields in queue.items()}
        columns = {}
        for index, header in enumerate(headers):
            if header in remaining and remaining[header]:
                columns[remaining[header].pop(0)] = index

        if key_field in columns:
            return row[0].row + 1, columns

    return None


def _find_wide_columns(worksheet, scan_rows=10):
    """Находит строку заголовков широкого формата и маппит поля на колонки."""
    return _find_alias_columns(
        worksheet, _wide_alias_queue(), scan_rows=scan_rows
    )


def _parse_course(value):
    text = clean_value(value)
    if text is None:
        return None
    text = str(text).strip().lower()
    if text.isdigit():
        return int(text)
    return _COURSE_NAMES.get(text)


def _current_academic_year() -> str:
    today = datetime.date.today()
    start = today.year if today.month >= 7 else today.year - 1
    return f"{start}/{start + 1}"


def parse_rsv_excel(excel_file) -> dict:
    """Разбирает файл РСВ в словарь лист → список записей.

    Поддерживает мультисheet-формат (листы из SHEETS), широкий однолистовый
    формат (русские заголовки показателей, колонка «ID участника проекта»)
    и их комбинацию: широкий лист + лист «Образовательные курсы».
    """
    workbook = open_workbook(excel_file)
    parsed = {}

    for sheet_name, config in SHEETS.items():
        if sheet_name not in workbook.sheetnames:
            continue
        worksheet = workbook[sheet_name]
        if sheet_name == "Образовательные курсы":
            found = _find_alias_columns(
                worksheet, _courses_alias_queue(), min_matches=2
            )
            if found is None:
                raise ResponseError(
                    "Не удалось найти строку заголовков в файле", status=400
                )
            start_row, columns = found
        else:
            start_row, columns = find_columns(worksheet, config["fields"])
        parsed[sheet_name] = list(
            iter_sheet_rows(worksheet, start_row, columns, config["key"])
        )

    for worksheet in workbook.worksheets:
        if worksheet.title in SHEETS:
            continue
        found = _find_wide_columns(worksheet)
        if found is None:
            continue
        start_row, columns = found
        parsed["_wide"] = list(
            iter_sheet_rows(worksheet, start_row, columns, "part_rsv_id")
        )
        break

    if not parsed:
        raise ResponseError("Не удалось найти строку заголовков в файле", status=400)
    return parsed


def load_rsv_records(parsed: dict, context: dict | None = None) -> dict:
    """Загружает разобранные записи РСВ в БД. Возвращает счётчики результата.

    context — опциональные значения для широкого формата: res_year, inst_name.
    """
    counters = {
        "created": 0,
        "updated": 0,
        "mapped": 0,
        "participants_created": 0,
        "participants_updated": 0,
    }
    context = context or {}

    with transaction.atomic():
        for record in parsed.get("_wide", []):
            _load_wide_record(record, context, counters)

        for record in parsed.get("Связь ФИО и ID", []):
            rsv_id = clean_value(record.get("rsv_id"))
            student_name = clean_value(record.get("student_name"))
            if not rsv_id or not student_name:
                continue
            Studentmapping.objects.update_or_create(
                mapping_rsv=str(rsv_id),
                defaults={
                    "mapping_stud_name": student_name,
                    "mapping_stud_gender": parse_gender(record.get("student_gender")),
                    "mapping_created_at": timezone.now(),
                },
            )
            counters["mapped"] += 1

        for record in parsed.get("Сравнение по компетенциям", []):
            rsv = clean_value(record.get("part_rsv_id"))
            if not rsv:
                continue

            center = None
            if center_name := clean_value(record.get("center_name")):
                center, _ = Competencecenters.objects.get_or_create(center_name=center_name)
            institution = None
            if inst_name := clean_value(record.get("inst_name")):
                institution, _ = Institutions.objects.get_or_create(inst_name=inst_name)
            edu_level = None
            if level_name := clean_value(record.get("edu_level_name")):
                edu_level, _ = Educationlevels.objects.get_or_create(edu_level_name=level_name)
            edu_form = None
            if form_name := clean_value(record.get("form_name")):
                edu_form, _ = Studyforms.objects.get_or_create(form_name=form_name)
            edu_specialty = None
            if spec_name := clean_value(record.get("spec_name")):
                edu_specialty, _ = Specialties.objects.get_or_create(spec_name=spec_name)

            participant, created = Participants.objects.get_or_create(
                part_rsv_id=str(rsv),
                defaults={
                    "part_gender": parse_gender(record.get("part_gender")),
                    "part_course_num": clean_value(record.get("part_course_num"), int),
                },
            )
            if created:
                counters["participants_created"] += 1
            else:
                Participants.objects.filter(pk=participant.pk).update(
                    part_gender=parse_gender(record.get("part_gender")),
                    part_course_num=clean_value(record.get("part_course_num"), int),
                )
                counters["participants_updated"] += 1

            result, created_res = Results.objects.update_or_create(
                res_participant=participant,
                res_year=clean_value(record.get("res_year")),
                defaults={
                    tRES.CENTER: center,
                    tRES.INSTITUTION: institution,
                    tRES.EDU_LEVEL: edu_level,
                    tRES.EDU_FORM: edu_form,
                    tRES.EDU_SPEC: edu_specialty,
                    tRES.COURSE_NUM: clean_value(record.get("res_course_num"), int),
                    tRES.POTENTIAL: clean_value(record.get("res_high_potential"), int),
                    tRES.REPORT: clean_value(record.get("res_summary_report")),
                },
            )

            comp_updates = {
                comp: parse_score(record.get(comp), int) for comp in COMP.list
            }
            Results.objects.filter(pk=result.pk).update(**comp_updates)

            counters["created" if created_res else "updated"] += 1

        for record in parsed.get("Мотивационный профиль", []):
            counters["updated"] += _update_score_fields(record, MOT.list, float)

        for record in parsed.get("Ценностный профиль", []):
            counters["updated"] += _update_score_fields(record, VAL.list, int)

        for record in parsed.get("Образовательные курсы", []):
            rsv = clean_value(record.get("part_rsv_id"))
            if not rsv:
                continue
            try:
                participant = Participants.objects.get(part_rsv_id=str(rsv))
            except Participants.DoesNotExist:
                continue
            course_defaults = {
                course: value
                for course in CUR.list
                if (value := clean_value(record.get(course), float)) is not None
            }
            if course_defaults:
                _, created_course = Courseresults.objects.update_or_create(
                    course_participant=participant,
                    defaults=course_defaults,
                )
                counters["created" if created_course else "updated"] += 1

    return counters


def _update_score_fields(record: dict, fields, value_type) -> int:
    """Обновляет мотиваторы/ценности участника за указанный год."""
    rsv = clean_value(record.get("part_rsv_id"))
    if not rsv:
        return 0
    try:
        participant = Participants.objects.get(part_rsv_id=str(rsv))
    except Participants.DoesNotExist:
        return 0

    updates = {
        field: parse_score(record.get(field), value_type) for field in fields
    }

    return Results.objects.filter(
        res_participant=participant,
        res_year=clean_value(record.get("res_year")),
    ).update(**updates)


def _parse_flag(value) -> int | None:
    """Флаг «да/нет» из ячейки: 1/0, да/нет, yes/no → int."""
    text = clean_value(value)
    if text is None:
        return None
    text = str(text).strip().lower()
    if text in ("1", "да", "yes", "true"):
        return 1
    if text in ("0", "нет", "no", "false"):
        return 0
    return None


def _load_wide_record(record: dict, context: dict, counters: dict) -> None:
    """Загружает одну строку широкого формата (участник + показатели)."""
    rsv = clean_value(record.get("part_rsv_id"))
    if not rsv:
        return

    course = _parse_course(record.get("course"))
    uni_id = clean_value(record.get("uni_id"))
    gender = parse_gender(record.get("part_gender"))
    participant, created = Participants.objects.get_or_create(
        part_rsv_id=str(rsv),
        defaults={
            "part_course_num": course,
            "part_uni_id": uni_id,
            "part_gender": gender,
        },
    )
    participant_updates = {}
    if course is not None and participant.part_course_num != course:
        participant_updates["part_course_num"] = course
    if uni_id is not None and participant.part_uni_id != uni_id:
        participant_updates["part_uni_id"] = uni_id
    if gender is not None and participant.part_gender != str(gender):
        participant_updates["part_gender"] = gender
    if participant_updates:
        Participants.objects.filter(pk=participant.pk).update(**participant_updates)
    counters["participants_created" if created else "participants_updated"] += 1

    institution = None
    inst_name = clean_value(record.get("inst_name")) or clean_value(context.get("inst_name"))
    if inst_name:
        institution, _ = Institutions.objects.get_or_create(inst_name=inst_name)
    center = None
    center_name = clean_value(record.get("center_name")) or clean_value(context.get("center_name"))
    if center_name:
        center, _ = Competencecenters.objects.get_or_create(center_name=center_name)
    edu_level = None
    if level_name := clean_value(record.get("edu_level_name")):
        edu_level, _ = Educationlevels.objects.get_or_create(edu_level_name=level_name)
    edu_form = None
    if form_name := clean_value(record.get("form_name")):
        edu_form, _ = Studyforms.objects.get_or_create(form_name=form_name)
    edu_specialty = None
    if spec_name := clean_value(record.get("spec_name")):
        edu_specialty, _ = Specialties.objects.get_or_create(spec_name=spec_name)

    result, created_res = Results.objects.update_or_create(
        res_participant=participant,
        res_year=context.get("res_year") or _current_academic_year(),
        defaults={
            tRES.CENTER: center,
            tRES.INSTITUTION: institution,
            tRES.EDU_LEVEL: edu_level,
            tRES.EDU_FORM: edu_form,
            tRES.EDU_SPEC: edu_specialty,
            tRES.COURSE_NUM: course,
            tRES.POTENTIAL: _parse_flag(record.get("res_high_potential")),
        },
    )

    score_updates = {}
    for comp in COMP.list:
        score_updates[comp] = parse_score(record.get(comp), int)
    for mot in MOT.list:
        score_updates[mot] = parse_score(record.get(mot), float)
    for val in VAL.list:
        score_updates[val] = parse_score(record.get(val), int)
    Results.objects.filter(pk=result.pk).update(**score_updates)

    counters["created" if created_res else "updated"] += 1
