"""Запасной сборщик проектов Добро.рф через curl.

Основной путь — sync_projects (Playwright). Запасной нужен, когда сайт
блокирует автоматизированный браузер и python-requests анти-ботом Яндекса
(_yasc): curl проходит. Парсинг тот же — переиспользуются
projects_parse.extract_card_links / parse_card и проверки из
import_projects.prepare_project (через import_projects --file).

Запуск из backend/src:

    python -m portrait.endpoints.parsers.tools.fetch_projects_curl \
        --pages 10 --output projects_sample.json
    python manage.py import_projects --file projects_sample.json --apply

Использовать только при наличии разрешения на автоматизированный сбор
данных с платформы; пауза между запросами — не меньше 2 секунд.
"""
import argparse
import json
import subprocess
import time
from dataclasses import asdict
from pathlib import Path

from .. import projects_parse as pp
from ..projects_parse import UnavailableCard

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
)


def fetch(url: str) -> str:
    result = subprocess.run(
        ["curl", "-sS", "-m", "30", "-L", "-A", USER_AGENT, url],
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"curl завершился с кодом {result.returncode}: "
            f"{result.stderr.decode(errors='replace')}"
        )
    return result.stdout.decode("utf-8", errors="replace")


def discover_links(pages: int, delay: float) -> list[str]:
    links = []
    for page in range(1, pages + 1):
        url = pp.CATALOG if page == 1 else f"{pp.CATALOG}?page={page}"
        cards = pp.extract_card_links(fetch(url))
        if not cards:
            raise RuntimeError(f"Страница {page} без карточек, сбор прерван")
        print(f"страница {page}/{pages}: {len(cards)} карточек", flush=True)
        for link in cards:
            if link not in links:
                links.append(link)
        time.sleep(delay)
    return links


def collect_cards(links: list[str], delay: float) -> list[dict]:
    projects = []
    unavailable = errors = 0
    for index, url in enumerate(links, 1):
        try:
            card = pp.parse_card(fetch(url), url)
            projects.append(asdict(card))
        except UnavailableCard:
            unavailable += 1
        except Exception as exc:
            errors += 1
            print(f"ошибка {url}: {exc}", flush=True)
        if index % 20 == 0:
            print(
                f"[{index}/{len(links)}] собрано {len(projects)}, "
                f"недоступно {unavailable}, ошибок {errors}",
                flush=True,
            )
        time.sleep(delay)
    return projects


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Запасной сбор проектов Добро.рф через curl"
    )
    parser.add_argument(
        "--pages", type=int, default=10,
        help="Сколько страниц каталога обойти (12 карточек на страницу)",
    )
    parser.add_argument(
        "--output", type=Path, default=Path("projects_sample.json"),
        help="JSON в формате команды import_projects",
    )
    parser.add_argument(
        "--delay", type=float, default=3.0,
        help="Пауза между запросами, минимум 2 секунды",
    )
    args = parser.parse_args()

    if args.pages < 1 or args.delay < 2:
        parser.error("Укажите --pages >= 1 и --delay >= 2")

    links = discover_links(args.pages, args.delay)
    print(f"всего уникальных ссылок: {len(links)}", flush=True)

    projects = collect_cards(links, args.delay)

    args.output.write_text(
        json.dumps(
            {"source": pp.CATALOG, "count": len(projects), "projects": projects},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"готово: {len(projects)} проектов в {args.output}", flush=True)


if __name__ == "__main__":
    main()
