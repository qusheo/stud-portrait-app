"""Генерация Excel-шаблонов для загрузки по типам данных."""

from io import BytesIO

import openpyxl

from ...constants import RsvCompetencies as COMP, RsvMotivators as MOT, RsvValues as VAL
from .grades import FIELDS as GRADES_FIELDS
from .teachers import FIELDS as TEACHERS_FIELDS

# Заголовки широкого формата РСВ в стиле выгрузки КЦП (см. алиасы в rsv_results).
_WIDE_COMP_HEADERS = [
    "Анализ информации", "Планирование", "Ориентация на результат",
    "Стрессоустойчивость", "Партнерство", "Следование правилам",
    "Саморазвитие", "Лидерство", "Эмоциональный интеллект",
    "Клиентоориентированность", "Коммуникация", "Пассивный словарный запас",
]

_WIDE_MOT_HEADERS = [
    "Автономия", "Альтруизм", "Вызов", "Заработок", "Карьера",
    "Креативность", "Отношения", "Признание", "Принадлежность",
    "Саморазвитие", "Смысл", "Сотрудничество", "Стабильность",
    "Традиция", "Управление", "Условия труда",
]

_WIDE_VAL_HEADERS = [
    "Гуманизм", "Здоровый образ жизни", "Патриотизм",
    "Семейные ценности", "Сохранение природы", "Честность и справедливость",
]

_WIDE_PARTICIPANT_HEADERS = [
    "ID Корпоративный Email", "Подразделение", "Курс",
    "Уровень подготовки", "Форма обучения",
    "Специальность/направление", "ID участника проекта",
]


def _workbook_bytes(rows) -> BytesIO:
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    for row in rows:
        worksheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer


def _rsv_template() -> BytesIO:
    participants_count = len(_WIDE_PARTICIPANT_HEADERS)
    comp_count = len(_WIDE_COMP_HEADERS)
    mot_count = len(_WIDE_MOT_HEADERS)
    val_count = len(_WIDE_VAL_HEADERS)

    group_row = (
        ["Данные об участнике"] + [""] * (participants_count - 1)
        + ["Уровни проявленности компетенций"] + [""] * (comp_count - 1)
        + ["Мотивационный профиль"] + [""] * (mot_count - 1)
        + ["Ценностный профиль"] + [""] * (val_count - 1)
    )
    header_row = (
        _WIDE_PARTICIPANT_HEADERS + _WIDE_COMP_HEADERS
        + _WIDE_MOT_HEADERS + _WIDE_VAL_HEADERS
    )
    return _workbook_bytes([group_row, header_row])


TEMPLATES = {
    "rsv": _rsv_template,
    "grades": lambda: _workbook_bytes([GRADES_FIELDS]),
    "teachers": lambda: _workbook_bytes([TEACHERS_FIELDS]),
}


def build_template(upload_type: str) -> BytesIO | None:
    """Возвращает xlsx-шаблон для типа загрузки или None для неизвестного типа."""
    builder = TEMPLATES.get(upload_type)
    return builder() if builder else None
