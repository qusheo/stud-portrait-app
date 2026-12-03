from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from studportrait_classifier import PassportParsingError, classify_free_topic, classify_passport_upload
from studportrait_classifier.django_adapter import project_cache_key
from studportrait_classifier.unified import normalize_project_input


def make_docx():
    document = Document()
    details = document.add_table(rows=0, cols=2)
    for label, value in (
        ("Название проекта", "Помощь приюту животных"),
        ("Команда проекта", "Секретное имя участника"),
        ("Кураторы проекта", "Секретное имя куратора"),
        ("Цель проекта", "Создать сайт для приюта"),
        ("Задачи проекта", "1. Провести опрос\n2. Разработка сайта для приюта"),
    ):
        row = details.add_row()
        row.cells[0].text = label
        row.cells[1].text = value
    roadmap = document.add_table(rows=2, cols=4)
    for row, values in zip(roadmap.rows, (
        ("№ п/п", "Мероприятия", "Срок исполнения", "Ответственный участник команды"),
        ("1", "Проведение опроса", "Ноябрь", "Секретное имя ответственного"),
    )):
        for cell, value in zip(row.cells, values):
            cell.text = value
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_uses_goals_and_tasks_without_publishing_people():
    analysis = classify_passport_upload(make_docx(), "passport.docx")
    assert analysis["source_kind"] == "university_passport"
    assert "software_development" in analysis["profile"]["products"]
    assert "software_development" in analysis["profile"]["activities"]
    assert analysis["project_input"]["desired_product"] == ""
    assert analysis["passport"]["roadmap"] == [{"activity": "Проведение опроса", "deadline": "Ноябрь"}]
    assert "Секретное имя" not in repr(analysis)


def test_markdown_table_passport():
    content = """# Паспорт проекта
| Поле | Значение |
|---|---|
| Название проекта | Культурное наследие города |
| Цель проекта | Создать видеоролик |
"""
    analysis = classify_passport_upload(content.encode(), "passport.md")
    assert analysis["passport"]["title"] == "Культурное наследие города"
    assert "video_production" in analysis["profile"]["products"]


def test_free_topic_keeps_org_theme_as_separate_metadata():
    analysis = classify_free_topic(title="Семья как ценность", tasks=["Создать видеоролик"])
    assert analysis["org_recommended_theme_2025_2026"] == "Семья как ценность"
    assert analysis["profile"]["project_id"] is None
    assert analysis["profile"]["source_kind"] == "free_topic"
    assert "video_production" in analysis["profile"]["activities"]
    assert "res_val_family" not in analysis["suggested_mcv"]["values"]


def test_free_topic_rejects_non_list_tasks_in_public_classifier():
    with pytest.raises(ValueError, match="массивом строк"):
        classify_free_topic(title="Тема", tasks="Не список")


def test_reviewed_input_ignores_client_supplied_categories_and_scores():
    clean = normalize_project_input({
        "source_kind": "free_topic", "title": "Проект",
        "categories": ["Экология"], "id": 5, "activities": {"software_development": 1},
    })
    assert {"categories", "id", "activities"}.isdisjoint(clean)


def test_content_cache_changes_with_passport_fields_and_origin():
    project = {"title": "Проект", "goal": "Создать видеоролик"}
    assert project_cache_key(project) != project_cache_key({**project, "goal": "Разработка сайта"})
    assert project_cache_key(project) != project_cache_key({**project, "source_kind": "free_topic"})


@pytest.mark.parametrize(("filename", "content"), [
    ("legacy.doc", b"legacy"),
    ("damaged.docx", b"PK broken"),
    ("damaged.pdf", b"%PDF-1.6 broken"),
    ("encoding.txt", b"\xff"),
    ("template.txt", "Название проекта: Яркое креативное название".encode()),
])
def test_invalid_passport_returns_explanation(filename, content):
    with pytest.raises(PassportParsingError):
        classify_passport_upload(content, filename)


def make_pdf(lines=(), font="Helvetica"):
    buffer = BytesIO()
    canvas = Canvas(buffer)
    text = canvas.beginText(50, 750)
    text.setFont(font, 12)
    for line in lines:
        text.textLine(line)
    canvas.drawText(text)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def test_pdf_without_text_is_rejected():
    with pytest.raises(PassportParsingError, match="скан"):
        classify_passport_upload(make_pdf(), "scan.pdf")


def test_text_pdf_reads_title_and_goals():
    fonts = (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    )
    font = next((path for path in fonts if path.is_file()), None)
    if font is None:
        pytest.skip("Для синтетического PDF нужен системный шрифт с кириллицей")
    pdfmetrics.registerFont(TTFont("PassportTestFont", str(font)))
    content = make_pdf(
        ["Название проекта: Социальная инициатива", "Цель проекта: Создать видеоролик"],
        font="PassportTestFont",
    )
    analysis = classify_passport_upload(content, "passport.pdf")
    assert analysis["passport"]["title"] == "Социальная инициатива"
    assert "video_production" in analysis["profile"]["products"]
