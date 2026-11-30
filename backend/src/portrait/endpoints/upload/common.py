"""Общие утилиты загрузки Excel: разбор заголовков и доступ."""

import re

import openpyxl

from ..auth import get_account_type
from ..dataload import clean_value
from ..helpers.common import ResponseError
from ...models import User as PortraitUser

UPLOAD_PERMISSION_ROLES = (
    PortraitUser.AccountType.ADMIN,
    PortraitUser.AccountType.CENTRE,
    PortraitUser.AccountType.INSTITUTION_ADMIN,
)

# Канонические текстовые оценки (CHECK-констрейнты в academicperformance).
GRADE_TEXT_MAP = {
    "отл.": "отл.", "отл": "отл.", "отлично": "отл.", "5": "отл.",
    "хор.": "хор.", "хор": "хор.", "хорошо": "хор.", "4": "хор.",
    "удовл.": "удовл.", "удовл": "удовл.", "удовлетворительно": "удовл.", "3": "удовл.",
    "неудовл.": "неудовл.", "неудовл": "неудовл.", "неудовлетворительно": "неудовл.", "2": "неудовл.",
    "не явился": "не явился", "неявка": "не явился", "1": "не явился",
}


def normalize_grade(value) -> str | None:
    """Приводит оценку к каноническому тексту ('отл.', 'хор.', …) или None."""
    text = clean_value(value)
    if text is None:
        return None
    key = str(text).strip().lower()
    if key in GRADE_TEXT_MAP:
        return GRADE_TEXT_MAP[key]
    # Числовые ячейки Excel приходят как 5.0 или '5,0' — приводим к ключу '5'
    number = clean_value(value, float)
    if number is not None and float(number).is_integer():
        return GRADE_TEXT_MAP.get(str(int(number)))
    return None


def parse_score(value, value_type=int):
    """Балл показателя РСВ: пустое или некорректное значение → 0.

    Разделитель дробной части — точка или запятая (см. clean_value).
    """
    parsed = clean_value(value, value_type)
    return parsed if parsed is not None else 0


def build_alias_queue(field_labels: dict) -> dict:
    """Очередь {нормализованный заголовок: [поле]} из {поле: [русские названия]}.

    Включает и английское имя поля для обратной совместимости.
    """
    queue = {}
    for field, labels in field_labels.items():
        queue.setdefault(normalize_header(field), []).append(field)
        for label in labels:
            queue.setdefault(normalize_header(label), []).append(field)
    return queue


def find_columns_by_aliases(
    worksheet, queue, key_field, scan_rows=10, min_matches=2, required=True
):
    """Находит строку заголовков по очереди алиасов и маппит поля на колонки.

    Дублирующиеся заголовки распределяются по порядку следования полей в очереди.
    required=False → вернуть None вместо ошибки (для проб по листам).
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

    if required:
        raise ResponseError("Не удалось найти строку заголовков в файле", status=400)
    return None


def check_upload_permission(request):
    """Проверяет, что пользователь авторизован и имеет право canUploadData."""
    if not request.user.is_authenticated:
        raise ResponseError("Authentication required", status=401)

    account_type = get_account_type(request.user)
    if account_type not in UPLOAD_PERMISSION_ROLES:
        raise ResponseError("No permission to upload data", status=403)


def normalize_header(value) -> str:
    """Приводит заголовок колонки к каноническому виду для сопоставления."""
    if value is None:
        return ""
    text = str(value).strip().lower().replace("ё", "е")
    return re.sub(r"[\s\-]+", "_", text)


def _header_matches(header: str, expected: str) -> bool:
    return header == expected or header.startswith(expected) or expected.startswith(header)


def find_columns(worksheet, expected_names, scan_rows=10):
    """Находит строку заголовков и сопоставляет ожидаемые поля с колонками.

    Возвращает (номер строки с данными, {поле: индекс колонки}).
    Отсутствующие в файле колонки отображаются в None.
    """
    expected = {name: normalize_header(name) for name in expected_names}

    for header_row in worksheet.iter_rows(min_row=1, max_row=scan_rows):
        headers = [normalize_header(cell.value) for cell in header_row]
        matches = sum(
            1
            for norm in expected.values()
            if any(_header_matches(header, norm) for header in headers if header)
        )
        if matches < 2:
            continue

        columns = {}
        for name, norm in expected.items():
            index = next(
                (idx for idx, header in enumerate(headers) if header and _header_matches(header, norm)),
                None,
            )
            columns[name] = index
        return header_row[0].row + 1, columns

    raise ResponseError("Не удалось найти строку заголовков в файле", status=400)


def iter_sheet_rows(worksheet, start_row, columns, key_field, empty_rows_limit=5):
    """Итерирует строки листа как dict поле → значение до серии пустых строк."""
    empty_streak = 0
    for row in worksheet.iter_rows(min_row=start_row):
        record = {
            field: (row[index].value if index is not None and index < len(row) else None)
            for field, index in columns.items()
        }
        if key_field and clean_value(record.get(key_field)) is None:
            empty_streak += 1
            if empty_streak >= empty_rows_limit:
                break
            continue
        empty_streak = 0
        yield record


def open_workbook(excel_file):
    try:
        return openpyxl.load_workbook(excel_file, data_only=True)
    except Exception as exc:
        raise ResponseError(f"Не удалось прочитать Excel файл: {exc}", status=400)
