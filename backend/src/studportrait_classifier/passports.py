"""Чтение паспортов университетских проектов в единый профиль классификатора.

Поддерживаются DOCX, текстовые PDF, TXT/MD и ручной ввод. Пустые шаблоны,
сканы без текста и неподдерживаемые форматы отклоняются с объяснением.
В исходном шаблоне № 568-1 нет обязательного поля «Желаемый продукт»:
он определяется как признак из целей/задач/показателей, без выдумывания значения.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from io import BytesIO
from pathlib import Path
import re
from typing import Any
import zipfile

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 100_000
MAX_PDF_PAGES = 40
MAX_DOCX_ENTRIES = 400
MAX_DOCX_EXPANDED_BYTES = 30 * 1024 * 1024
SUPPORTED_EXTENSIONS = frozenset({".docx", ".pdf", ".txt", ".md"})
UNIVERSITY_PASSPORT = "university_passport"


class PassportParsingError(ValueError):
    """Документ нельзя надёжно интерпретировать как паспорт проекта."""


@dataclass
class Passport:
    title: str = ""
    social_partner: str = ""
    team: str = ""
    curators: str = ""
    problem_statement: str = ""
    goal: str = ""
    tasks: list[str] = field(default_factory=list)
    roadmap: list[dict[str, str]] = field(default_factory=list)
    resources: list[dict[str, str]] = field(default_factory=list)
    result_indicators: list[dict[str, str]] = field(default_factory=list)
    risks: list[dict[str, str]] = field(default_factory=list)
    target_audience: str = ""    # необязательное поле, если есть в другом шаблоне
    desired_product: str = ""     # необязательное поле, если есть в другом шаблоне
    project_description: str = "" # необязательный общий текст
    warnings: list[str] = field(default_factory=list)

    def to_dict(self, *, include_people: bool = False) -> dict:
        data = asdict(self)
        if not include_people:
            data.pop("team", None)
            data.pop("curators", None)
            for row in data["roadmap"]:
                row.pop("responsible", None)
        return data

    def classification_input(self) -> dict:
        """Только релевантные классификации поля, без имён участников."""
        return {
            "source_kind": UNIVERSITY_PASSPORT,
            "title": self.title,
            "description": self.project_description,
            "desired_product": self.desired_product,
            "target_audience": self.target_audience,
            "problem_statement": self.problem_statement,
            "goal": self.goal,
            "tasks": "\n".join(self.tasks),
            "roadmap_activities": "\n".join(x.get("activity", "") for x in self.roadmap),
            "result_indicators": "\n".join(x.get("indicator", "") for x in self.result_indicators),
        }


def _clean(text: Any) -> str:
    s = str(text or "").replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"[ \t]+", " ", s).strip(" \r\n\t;|")


_LABELS = {
    "название проекта": "title", "тема проекта": "title",
    "социальный партнер": "social_partner", "социальный партнёр": "social_partner",
    "заказчик": "social_partner", "социальный заказчик": "social_partner",
    "команда проекта": "team", "состав команды": "team",
    "кураторы проекта": "curators", "куратор проекта": "curators",
    "постановка проблемы": "problem_statement", "социальная проблема": "problem_statement",
    "проблема проекта": "problem_statement", "описание проблемы": "problem_statement",
    "цель проекта": "goal", "цели проекта": "goal", "цель": "goal",
    "задачи проекта": "tasks", "задачи": "tasks",
    "желаемый продукт": "desired_product", "ожидаемый продукт": "desired_product",
    "проектный продукт": "desired_product", "конечный продукт": "desired_product",
    "целевая аудитория": "target_audience", "описание проекта": "project_description",
    "дорожная карта проекта": "roadmap", "дорожная карта": "roadmap",
    "план-график": "roadmap", "ресурсы проекта": "resources",
    "показатели результативности проекта": "result_indicators",
    "показатели результативности": "result_indicators",
    "риски проекта": "risks", "риски": "risks",
}

PLACEHOLDERS = frozenset({
    "яркое креативное название", "название организации, задачу которой решает проект",
    "ф.и.о. всех участников команды", "ф.и.о. педагога-наставника и наставника от партнера",
    "описание проблемы, сформулированной социальным партнером", "заполнить",
    "указать", "нет данных",
})


def _key(value: str | None) -> str:
    v = _clean(value).strip("*").casefold().replace("ё", "е")
    v = re.sub(r"[\s.:№\-/]+", " ", v)
    return " ".join(v.split())


KEY_TO_FIELD = {_key(k): v for k, v in _LABELS.items()}
PLACEHOLDER_KEYS = frozenset(map(_key, PLACEHOLDERS))
TABLE_LAYOUTS = (
    ("roadmap", ("мероприят", "срок"), ("activity", "deadline", "responsible")),
    ("result_indicators", ("наименование показател", "значение"), ("indicator", "value")),
    ("resources", ("тип ресурс", "источник"), ("resource", "quantity", "source")),
    ("risks", ("риск", "действ"), ("risk", "mitigation")),
)
TABLE_FIELDS = frozenset(layout[0] for layout in TABLE_LAYOUTS)
SECTION_HEADERS = {
    "цели и задачи проекта", "паспорт проекта обучение служением",
    "мероприятие проекта", "результаты проекта",
}


def _value(text: str | None) -> str:
    result = _clean(text)
    if _key(result) in PLACEHOLDER_KEYS:
        return ""
    return result


def _append_multiline(passport: Passport, field_name: str, text: str) -> None:
    value = _value(text)
    if not value:
        return
    if field_name == "tasks":
        # В паспортах задачи часто нумеруются в одной ячейке таблицы.
        values = re.split(r"\n+|(?=\s+\d+[.)]\s+)", value)
        for item in values:
            item = re.sub(r"^\s*\d+[.)]\s*", "", _clean(item)).strip()
            if item and not re.fullmatch(r"\d+[.)]?", item) and item not in passport.tasks:
                passport.tasks.append(item)
    elif field_name not in TABLE_FIELDS:
        old = getattr(passport, field_name)
        if value not in old.splitlines():
            setattr(passport, field_name, f"{old}\n{value}".strip() if old else value)


def _parse_lines(lines: list[str], passport: Passport) -> None:
    active: str | None = None
    for line in lines:
        line = _clean(line).lstrip("# ").replace("**", "")
        if not line:
            continue
        # Заголовок раздела может быть встроен в ту же строку с значением.
        key = _key(line)
        if key in KEY_TO_FIELD:
            active = KEY_TO_FIELD[key]
            continue
        # Явная пара «Цель проекта: сформировать ...» или «Задачи проекта — ...».
        pair = re.match(r"^([^:—]+?)\s*[:—]\s*(.+)$", line)
        if pair:
            label = _key(pair.group(1))
            if label in KEY_TO_FIELD:
                active = KEY_TO_FIELD[label]
                _append_multiline(passport, active, pair.group(2))
                continue
            if active == "roadmap" and label == "мероприятие":
                passport.roadmap.append({"activity": _value(pair.group(2))})
                continue
            if active == "result_indicators" and label in ("показатель", "наименование показателя"):
                passport.result_indicators.append({"indicator": _value(pair.group(2))})
                continue
        if key in SECTION_HEADERS or key.startswith("паспорт проекта"):
            active = None
            continue
        if re.match(r"^(ресурсы|дорожная карта|показатели результативности|риски)\b", line.casefold()):
            active = None
            continue
        if active:
            _append_multiline(passport, active, line)


def _parse_table_rows(rows: list[list[str | None]], passport: Passport) -> None:
    if not rows:
        return
    # Таблицы дорожной карты, ресурсов, результативности и рисков имеют свои заголовки.
    normalized_headers = " ".join(_key(x) for x in rows[0])
    for field_name, headers, columns in TABLE_LAYOUTS:
        if all(header in normalized_headers for header in headers):
            records = getattr(passport, field_name)
            for row in rows[1:]:
                values = [_value(cell) for cell in row[-len(columns):]]
                if values and values[0] and not re.fullmatch(r"\d+[.)]?", values[0]):
                    records.append(dict(zip(columns, values)))
            return
    # Обычные таблицы «название поля | значение», в т.ч. 2-3 столбца.
    for cells in rows:
        if len(cells) < 2:
            continue
        first = _key(cells[0])
        if first in KEY_TO_FIELD:
            key = KEY_TO_FIELD[first]
            for cell in cells[1:]:
                _append_multiline(passport, key, cell)


def _parse_docx(content: bytes) -> Passport:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    try:
        doc = Document(BytesIO(content))
    except Exception as exc:
        raise PassportParsingError("Не удалось прочитать DOCX") from exc
    passport = Passport()
    current_paragraphs: list[str] = []
    for item in doc.iter_inner_content():
        if isinstance(item, Table):
            if current_paragraphs:
                _parse_lines(current_paragraphs, passport)
                current_paragraphs.clear()
            rows = [[_clean(c.text) for c in row.cells] for row in item.rows]
            _parse_table_rows(rows, passport)
        elif isinstance(item, Paragraph):
            current_paragraphs.append(item.text)
    _parse_lines(current_paragraphs, passport)
    if len(str(asdict(passport))) > MAX_TEXT_CHARS:
        raise PassportParsingError("Слишком много текста в документе")
    return passport


def _parse_pdf(content: bytes) -> Passport:
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect

    try:
        with pdfplumber.open(BytesIO(content)) as document:
            return _read_pdf_pages(document.pages)
    except PassportParsingError:
        raise
    except PDFPasswordIncorrect as exc:
        raise PassportParsingError("PDF защищён паролем") from exc
    except Exception as exc:
        raise PassportParsingError("Не удалось прочитать PDF") from exc


def _read_pdf_pages(pages) -> Passport:
    if len(pages) > MAX_PDF_PAGES:
        raise PassportParsingError(f"Слишком много страниц: предел {MAX_PDF_PAGES}")
    passport = Passport()
    total_chars = 0
    pending_lines = []
    for page in pages:
        total_chars += len(page.chars)
        if total_chars > MAX_TEXT_CHARS:
            raise PassportParsingError("Слишком много текста в PDF")
        x0, top, x1, bottom = page.bbox
        cursor = top
        for table in sorted(page.find_tables(), key=lambda item: item.bbox[1]):
            _, table_top, _, table_bottom = table.bbox
            if cursor < table_top:
                pending_lines.extend(page.crop((x0, cursor, x1, table_top)).extract_text().splitlines())
            _parse_lines(pending_lines, passport)
            pending_lines.clear()
            _parse_table_rows(table.extract(), passport)
            cursor = max(cursor, table_bottom)
        if cursor < bottom:
            pending_lines.extend(page.crop((x0, cursor, x1, bottom)).extract_text().splitlines())
    if not total_chars:
        raise PassportParsingError("PDF не содержит извлекаемого текста (возможно, скан). Нужен DOCX или PDF с текстом")
    _parse_lines(pending_lines, passport)
    return passport


def parse_passport_text(text: str) -> Passport:
    if not isinstance(text, str) or not text.strip():
        raise PassportParsingError("Текст паспорта пуст")
    if len(text) > MAX_TEXT_CHARS:
        raise PassportParsingError("Слишком длинный текст")
    passport = Passport()
    paragraphs = []
    table = []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            _parse_lines(paragraphs, passport)
            paragraphs.clear()
            cells = line.strip().strip("|").split("|")
            if not all(re.fullmatch(r"\s*:?-+:?\s*", cell) for cell in cells):
                table.append(cells)
        else:
            _parse_table_rows(table, passport)
            table.clear()
            paragraphs.append(line)
    _parse_table_rows(table, passport)
    _parse_lines(paragraphs, passport)
    _validate(passport)
    return passport


def _validate(passport: Passport) -> None:
    if not passport.title and not passport.goal and not passport.problem_statement:
        raise PassportParsingError("Не удалось извлечь тему, цель или проблему. Проверьте шаблон и текст")
    if not passport.title:
        passport.warnings.append("Не определено название проекта; проверьте перед подбором")
    if not passport.goal:
        passport.warnings.append("Не определена цель проекта")
    if not passport.tasks:
        passport.warnings.append("Не определены задачи проекта")
    if not passport.roadmap:
        passport.warnings.append("Не найдены мероприятия дорожной карты")
    if not passport.desired_product:
        passport.warnings.append("В шаблоне нет отдельного продукта: определяйте тип результата по цели, задачам и показателям")


def parse_passport_upload(content: bytes, filename: str) -> Passport:
    """Разбирает пользовательский файл без сохранения, вызовов сети и OCR."""
    if not isinstance(content, bytes):
        raise PassportParsingError("Ожидается содержимое файла в байтах")
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise PassportParsingError("Пустой или слишком большой файл (максимум 10 МиБ)")
    suffix = Path(filename).suffix.casefold()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise PassportParsingError("Поддерживаются PDF с текстом, DOCX, TXT, MD")
    if suffix == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise PassportParsingError("Неверный формат PDF")
        passport = _parse_pdf(content)
    elif suffix == ".docx":
        if not content.startswith(b"PK"):
            raise PassportParsingError("Неверный формат DOCX")
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_DOCX_ENTRIES or sum(x.file_size for x in infos) > MAX_DOCX_EXPANDED_BYTES:
                    raise PassportParsingError("DOCX содержит слишком много распакованных данных")
        except zipfile.BadZipFile as exc:
            raise PassportParsingError("Повреждённый DOCX") from exc
        passport = _parse_docx(content)
    else:
        try:
            passport = parse_passport_text(content.decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise PassportParsingError("TXT/MD должен быть в UTF-8") from exc
        return passport
    _validate(passport)
    return passport
