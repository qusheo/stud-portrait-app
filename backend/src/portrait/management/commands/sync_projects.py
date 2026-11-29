import math
import time
from dataclasses import asdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from playwright.sync_api import Error as PlaywrightError, sync_playwright

from portrait.endpoints.parsers.projects_catalog import discover_links, visit
from portrait.endpoints.parsers.projects_parse import UnavailableCard, parse_card
from portrait.management.commands.import_projects import prepare_project
from portrait.models import ServiceLearningProject


class Command(BaseCommand):
    help = "Собирает актуальные карточки Добро.рф для еженедельной синхронизации"

    def add_arguments(self, parser):
        parser.add_argument("--delay", type=float, default=3.0, help="Пауза между запросами, в секундах")
        parser.add_argument("--apply", action="store_true", help="Записать проверенные проекты в БД")

    def handle(self, *args, **options):
        delay = options["delay"]
        if not math.isfinite(delay) or delay < 2:
            raise CommandError("--delay должен быть не меньше 2 секунд")

        prepared = {}
        seen = set()
        expired = unavailable = duplicates = invalid = 0

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                try:
                    page = browser.new_page(locale="ru-RU")
                    links = discover_links(page, delay, checkpoint=None)

                    for url in links:
                        time.sleep(delay)
                        try:
                            project = parse_card(visit(page, url, card=True), url)
                            if project.id in seen:
                                duplicates += 1
                                continue
                            seen.add(project.id)
                            row = prepare_project(asdict(project))
                        except UnavailableCard as exc:
                            unavailable += 1
                            self.stderr.write(f"Недоступна {url}: {exc}")
                            continue
                        except (ValueError, TypeError, KeyError) as exc:
                            invalid += 1
                            self.stderr.write(f"Ошибка карточки {url}: {exc}")
                            continue

                        if row is None:
                            expired += 1
                            continue

                        prepared[row.pop("id")] = row
                finally:
                    browser.close()
        except (PlaywrightError, RuntimeError) as exc:
            raise CommandError(f"Сбор Добро.рф прерван: {exc}") from exc

        self.stdout.write(
            f"Ссылок: {len(links)}, актуальных: {len(prepared)}, "
            f"истёкших: {expired}, недоступных: {unavailable}, "
            f"повторных ID: {duplicates}, ошибок карточек: {invalid}"
        )

        if invalid:
            raise CommandError("Синхронизация остановлена из-за ошибок карточек")

        if not options["apply"]:
            self.stdout.write("Режим проверки. Запись в БД отключена.")
            return

        if prepared:
            imported_at = timezone.now()
            with transaction.atomic():
                for project_id, fields in prepared.items():
                    ServiceLearningProject.objects.update_or_create(
                        pk=project_id,
                        defaults={**fields, "last_imported_at": imported_at},
                    )

        self.stdout.write(self.style.SUCCESS(f"Синхронизировано проектов: {len(prepared)}"))
