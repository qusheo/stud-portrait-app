
import json
import re

from datetime import datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from portrait.models import ServiceLearningProject


def parse_date(value):
    if not value:
        return None

    return datetime.strptime(
        value, "%d.%m.%Y"
    ).date()


def prepare_project(project):
    dates = re.findall(
        r"\b\d{2}\.\d{2}\.\d{4}\b",
        str(project.get("period") or "")
    )

    if len(dates) != 2:
        raise ValueError("Некорректный период проекта")

    start = parse_date(dates[0])
    end = parse_date(dates[1])

    if start > end:
        raise ValueError("Дата начала позже даты окончания")

    # Истёкшие проекты не импортируем.
    if end < timezone.localdate():
        return None

    categories = project.get("categories")

    if not isinstance(categories, list) or not categories:
        raise ValueError("Отсутствуют категории")

    title = str(project.get("title") or "").strip()
    url = str(project.get("url") or "").strip()

    if not title or not url:
        raise ValueError("Нет названия или ссылки")

    return {
        "id": int(project["id"]),
        "title": title,
        "description": project.get("description"),
        "organization": project.get("organization"),
        "published_at": parse_date(
            project.get("published_at")
        ),
        "period_start": start,
        "period_end": end,
        "target_audience": project.get("target_audience"),
        "desired_product": project.get("desired_product"),
        "categories": list(dict.fromkeys(categories)),
        "url": url,
    }


class Command(BaseCommand):
    help = "Импорт актуальных проектов Добро.рф из JSON"

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            required=True,
            help="Путь к JSON с проектами"
        )

        parser.add_argument(
            "--apply",
            action="store_true",
            help="Разрешить запись в PostgreSQL"
        )

    def handle(self, *args, **options):
        file_path = Path(options["file"])

        if not file_path.is_file():
            raise CommandError(
                f"Файл не найден: {file_path}"
            )

        data = json.loads(
            file_path.read_text(encoding="utf-8")
        )

        projects = data["projects"]
        prepared = {}
        urls = set()
        expired = 0

        for project in projects:
            try:
                row = prepare_project(project)
            except (ValueError, TypeError, KeyError) as error:
                raise CommandError(
                    f"Ошибка проекта {project.get('id')}: {error}"
                ) from error

            if row is None:
                expired += 1
                continue

            project_id = row.pop("id")

            if project_id in prepared:
                raise CommandError(
                    f"Повторяется ID {project_id}"
                )

            if row["url"] in urls:
                raise CommandError(
                    f"Повторяется URL {row['url']}"
                )

            urls.add(row["url"])
            prepared[project_id] = row

        self.stdout.write(
            f"Всего проектов: {len(projects)}"
        )
        self.stdout.write(
            f"Актуальных для импорта: {len(prepared)}"
        )
        self.stdout.write(
            f"С истёкшим сроком: {expired}"
        )

        if not options["apply"]:
            self.stdout.write(
                "Режим проверки: запись в БД не выполнялась."
            )
            return

        with transaction.atomic():
            for project_id, fields in prepared.items():
                ServiceLearningProject.objects.update_or_create(
                    pk=project_id,
                    defaults={
                        **fields,
                        "last_imported_at": timezone.now(),
                    }
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Обработано в PostgreSQL: {len(prepared)}"
            )
        )
