
"""Полный обход каталога с сохранением промежуточных результатов.

Использовать только при наличии разрешения на
автоматизированный сбор данных с платформы.
"""

import argparse
import json
import os
import re
import sys
import time

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from . import projects_parse as source_parser


BASE_DIR = Path(__file__).resolve().parent

LINKS_FILE = BASE_DIR / "catalog_all_links.json"
PROGRESS_FILE = BASE_DIR / "catalog_all_progress.json"
OUTPUT_FILE = BASE_DIR / "dobro_projects_all.json"


def save_json(path, data):
    """Безопасно сохраняет JSON через временный файл."""

    temp = path.with_suffix(path.suffix + ".tmp")

    temp.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    os.replace(temp, path)


def load_json(path, default):
    """Загружает существующий JSON или возвращает значение по умолчанию."""

    if path.exists():
        return json.loads(
            path.read_text(encoding="utf-8")
        )

    return default


def visit(page, url, *, card=False):
    """Открывает страницу и проверяет HTTP-ответ."""

    for retry_delay in (5, 10, None):
        try:
            response = page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60000,
            )
        except PlaywrightTimeoutError:
            if retry_delay is None:
                raise
            reason = "Тайм-аут навигации"
        else:
            if (
                response is None
                or response.status not in (502, 503, 504)
                or retry_delay is None
            ):
                break
            reason = f"HTTP {response.status}"

        print(f"{reason}: повтор через {retry_delay} с. {url}", file=sys.stderr, flush=True)
        time.sleep(retry_delay)

    if response is None:
        raise RuntimeError(
            f"Нет ответа от сайта: {url}"
        )

    status = response.status

    if card and status in (404, 410):
        raise source_parser.UnavailableCard(f"HTTP {status}: {url}")

    if status in (401, 403, 429):
        raise RuntimeError(
            f"Доступ ограничен (HTTP {status}). "
            "Останавливаем сбор."
        )

    if status >= 400:
        raise RuntimeError(
            f"HTTP {status}: {url}"
        )

    page.wait_for_timeout(1200)

    return page.content()


def pagination_info(html):
    """Определяет текущую и последнюю страницы каталога."""

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    nav = soup.select_one(
        'nav[aria-label="pagination"]'
    )

    if nav is None:
        raise RuntimeError(
            "Не найдена навигация по страницам каталога"
        )

    pages = []

    for a in nav.select(
        'a[aria-label^="Страница "]'
    ):
        match = re.fullmatch(
            r"Страница\s+(\d+)",
            a.get("aria-label", "")
        )

        if match:
            pages.append(
                int(match.group(1))
            )

    current = nav.select_one(
        'a[aria-current="page"]'
    )

    match = (
        re.fullmatch(
            r"Страница\s+(\d+)",
            current.get("aria-label", "")
        )
        if current
        else None
    )

    if not pages or not match:
        raise RuntimeError(
            "Не удалось определить текущую "
            "и последнюю страницы"
        )

    return (
        int(match.group(1)),
        max(pages)
    )


def discover_links(page, delay, *, checkpoint=LINKS_FILE):
    """Находит проекты на всех страницах каталога."""

    state = {"total_pages": None, "scanned_pages": 0, "links": []}
    if checkpoint is not None:
        state = load_json(checkpoint, state)

    known = set(state["links"])

    # Первый запуск: определяем количество страниц.

    if state["total_pages"] is None:

        html = visit(
            page,
            source_parser.CATALOG
        )

        current, total = pagination_info(html)

        if current != 1:
            raise RuntimeError(
                "Каталог открылся не на первой странице"
            )

        cards = source_parser.extract_card_links(
            html
        )

        if not cards:
            raise RuntimeError(
                "На первой странице не найдены проекты. "
                "Проверь extract_card_links."
            )

        state["total_pages"] = total

        for link in cards:
            if link not in known:
                known.add(link)
                state["links"].append(link)

        state["scanned_pages"] = 1

        if checkpoint is not None:
            save_json(checkpoint, state)

        print(
            f"Страница 1/{total}: "
            f"{len(cards)} карточек; "
            f"уникальных: {len(known)}",
            flush=True
        )

        time.sleep(delay)

    # Последовательно обходим оставшиеся страницы.

    total = state["total_pages"]

    for number in range(
        state["scanned_pages"] + 1,
        total + 1
    ):

        url = (
            f"{source_parser.CATALOG}"
            f"?page={number}"
        )

        html = visit(
            page,
            url
        )

        try:
            current, page_total = pagination_info(html)

        except RuntimeError as exc:
            if checkpoint is None:
                raise RuntimeError(f"Не удалось проверить страницу №{number}") from exc

            debug_html = BASE_DIR / f"catalog_error_page_{number}.html"
            debug_png = BASE_DIR / f"catalog_error_page_{number}.png"

            debug_html.write_text(html, encoding="utf-8")
            page.screenshot(path=str(debug_png), full_page=True)

            print(f"Ошибка на странице №{number}")
            print(f"Фактический адрес: {page.url}")
            print(f"Заголовок страницы: {page.title()}")
            print(f"Найдено карточек: {len(source_parser.extract_card_links(html))}")
            print(f"Диагностика: {debug_html.name}, {debug_png.name}")

            raise RuntimeError(
                f"Не удалось проверить страницу №{number}. "
                "Прогресс сохранён."
            ) from exc

        if current != number:
            raise RuntimeError(
                f"Ожидалась страница {number}, "
                f"сайт показал {current}"
            )

        if checkpoint is None and page_total != total:
            raise RuntimeError(f"Число страниц изменилось при обходе страницы №{number}")

        cards = source_parser.extract_card_links(
            html
        )

        if not cards:
            raise RuntimeError(
                f"Страница {number} оказалась пустой. "
                "Сбор не завершён."
            )

        if checkpoint is None and known.issuperset(cards):
            raise RuntimeError(f"Страница №{number} повторяет уже собранные карточки")

        for link in cards:

            if link not in known:
                known.add(link)
                state["links"].append(link)

        state["scanned_pages"] = number

        if checkpoint is not None:
            save_json(checkpoint, state)

        print(
            f"Страница {number}/{total}: "
            f"{len(cards)} карточек; "
            f"уникальных: {len(known)}",
            flush=True
        )

        time.sleep(delay)

    return state["links"]


def collect_cards(page, links, delay):
    """Получает данные всех проектов по найденным ссылкам."""

    progress = load_json(
        PROGRESS_FILE,
        {
            "projects": {}
        }
    )

    done = progress["projects"]

    print(
        f"Карточек найдено: {len(links)}. "
        f"Уже обработано: {len(done)}",
        flush=True
    )

    try:

        for index, url in enumerate(
            links,
            1
        ):

            project_id = (
                urlsplit(url)
                .path.rstrip("/")
                .split("/")[-1]
            )

            # Не загружаем повторно обработанные проекты.

            if project_id in done:
                continue

            try:

                html = visit(
                    page,
                    url
                )

                project = source_parser.parse_card(
                    html,
                    url
                )

                project_data = asdict(project)

                if not str(project_data.get("title") or "").strip():
                    raise ValueError(
                        "Не удалось извлечь название проекта"
                    )

                if not str(project_data.get("description") or "").strip():
                    project_data["description"] = ""
                    project_data["parse_warning"] = (
                        "Описание отсутствует или не извлечено"
                    )

                done[project_id] = project_data

                print(
                    f"[{index}/{len(links)}] "
                    f"{project.id}: "
                    f"{project.title}",
                    flush=True
                )

            except RuntimeError as exc:

                print(
                    f"Остановка на {url}: {exc}",
                    file=sys.stderr
                )

                raise

            except Exception as exc:

                print(
                    f"Не удалось обработать "
                    f"{url}: {exc}",
                    file=sys.stderr
                )

            # Сохраняем результат каждые 10 карточек.

            if index % 10 == 0:
                save_json(
                    PROGRESS_FILE,
                    progress
                )

            time.sleep(delay)

    finally:

        # Сохраняем прогресс даже при прерывании.

        save_json(
            PROGRESS_FILE,
            progress
        )

    # Проверяем, что собрали все карточки.

    missing = [
        url
        for url in links
        if (
            urlsplit(url)
            .path.rstrip("/")
            .split("/")[-1]
        ) not in done
    ]

    if missing:

        print(
            f"Не обработано карточек: {len(missing)}. "
            "Повтори запуск для новой попытки.",
            file=sys.stderr
        )

        return False

    # Формируем итоговый JSON.

    ordered = [
        done[
            urlsplit(url)
            .path.rstrip("/")
            .split("/")[-1]
        ]
        for url in links
    ]

    result = {
        "source": source_parser.CATALOG,
        "collected_at": datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds"),
        "count": len(ordered),
        "projects": ordered
    }

    save_json(
        OUTPUT_FILE,
        result
    )

    print(
        f"Полный файл создан: {OUTPUT_FILE.name}; "
        f"проектов: {len(ordered)}"
    )

    return True


def main():

    args_parser = argparse.ArgumentParser(
        description="Обойти весь доступный каталог"
    )

    args_parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Собрать только список ссылок"
    )

    args_parser.add_argument(
        "--delay",
        type=float,
        default=3.0,
        help="Пауза между запросами"
    )

    args = args_parser.parse_args()

    if args.delay < 2:
        args_parser.error(
            "Задай --delay не меньше 2 секунд"
        )

    with sync_playwright() as p:

        browser = p.chromium.launch(
            headless=True
        )

        try:

            page = browser.new_page(
                locale="ru-RU",
                viewport={
                    "width": 1365,
                    "height": 900
                }
            )

            links = discover_links(
                page,
                args.delay
            )

            print(
                "Обход страниц завершён. "
                f"Уникальных ссылок: {len(links)}"
            )

            if not args.discover_only:

                if not collect_cards(
                    page,
                    links,
                    args.delay
                ):
                    sys.exit(1)

        finally:

            browser.close()


if __name__ == "__main__":
    main()
