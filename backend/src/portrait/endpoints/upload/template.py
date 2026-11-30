"""Генерация Excel-шаблонов для загрузки по типам данных."""

from io import BytesIO

import openpyxl

from ...constants import (
    RsvCompetencies as COMP,
    RsvCourses as CUR,
    RsvMotivators as MOT,
    RsvValues as VAL,
)
from .grades import FIELD_LABELS as GRADES_LABELS
from .grades import FIELDS as GRADES_FIELDS
from .teachers import FIELD_LABELS as TEACHERS_LABELS
from .teachers import FIELDS as TEACHERS_FIELDS

# Заголовки блока участника широкого формата РСВ (см. алиасы в rsv_results).
_WIDE_PARTICIPANT_HEADERS = [
    "ID участника проекта", "ID Корпоративный Email", "Вуз", "ЦК", "Пол",
    "Курс", "Уровень подготовки", "Форма обучения", "Специальность/направление",
    "Высокопотенциальный участник",
]

_WIDE_MAIN_SHEET = "РСВ"
_WIDE_COURSES_SHEET = "Образовательные курсы"


def _save_workbook(workbook) -> BytesIO:
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer


def _workbook_bytes(rows) -> BytesIO:
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    for row in rows:
        worksheet.append(row)
    return _save_workbook(workbook)


def _rsv_template() -> BytesIO:
    participants_count = len(_WIDE_PARTICIPANT_HEADERS)
    comp_headers = [COMP.names[field] for field in COMP.list]
    mot_headers = [MOT.names[field] for field in MOT.list]
    val_headers = [VAL.names[field] for field in VAL.list]

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = _WIDE_MAIN_SHEET
    worksheet.append(
        ["Данные об участнике"] + [""] * (participants_count - 1)
        + ["Уровни проявленности компетенций"] + [""] * (len(comp_headers) - 1)
        + ["Мотивационный профиль"] + [""] * (len(mot_headers) - 1)
        + ["Ценностный профиль"] + [""] * (len(val_headers) - 1)
    )
    worksheet.append(
        _WIDE_PARTICIPANT_HEADERS + comp_headers + mot_headers + val_headers
    )

    courses = workbook.create_sheet(_WIDE_COURSES_SHEET)
    courses.append(
        ["ID участника проекта"] + [CUR.names[field] for field in CUR.list]
    )

    return _save_workbook(workbook)


TEMPLATES = {
    "rsv": _rsv_template,
    "grades": lambda: _workbook_bytes([
        [GRADES_LABELS[field][0] for field in GRADES_FIELDS]
    ]),
    "teachers": lambda: _workbook_bytes([
        [TEACHERS_LABELS[field][0] for field in TEACHERS_FIELDS]
    ]),
}


def build_template(upload_type: str) -> BytesIO | None:
    """Возвращает xlsx-шаблон для типа загрузки или None для неизвестного типа."""
    builder = TEMPLATES.get(upload_type)
    return builder() if builder else None
