
"""Локальный парсер публичных социальных задач Добро.рф."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup


BASE = "https://sl.dobro.ru"
CATALOG = f"{BASE}/catalog"

CARD_RE = re.compile(r"^/catalog/(\d+)/?$", re.IGNORECASE)
DATE_RE = re.compile(r"\b\d{2}\.\d{2}\.\d{4}\b")
SPACE_RE = re.compile(r"\s+")

SECTIONS = [
    "Дата публикации",
    "Социальный партнер",
    "Социальный партнёр",
    "ID соц. партнера",
    "ID соц. партнёра",
    "ID задачи",
    "Регион",
    "Период осуществления проектной деятельности",
    "Условия для реализации",
    "Описание",
    "Целевая аудитория",
    "Желаемый продукт",
    "Тип учебного заведения - исполнителя социальной задачи",
    "Формат участия",
    "Дополнительная информация",
]


def norm(value: str) -> str:
    return SPACE_RE.sub(
        " ", value.replace("\xa0", " ")
    ).strip()


def normalized_label(value: str) -> str:
    return norm(value).rstrip(":").casefold().replace("ё", "е")


SECTIONS_NORMALIZED = [
    normalized_label(x) for x in SECTIONS
]


def match_section(line: str) -> tuple[str, str] | None:
    cleaned = norm(line)

    for label, key in zip(SECTIONS, SECTIONS_NORMALIZED):
        if normalized_label(cleaned) == key:
            return label, ""

        prefix = norm(label) + ":"

        if cleaned.casefold().replace("ё", "е").startswith(
            prefix.casefold().replace("ё", "е")
        ):
            return label, norm(cleaned[len(prefix):])

    return None


def text_lines(html: str) -> tuple[BeautifulSoup, list[str]]:
    soup = BeautifulSoup(html, "html.parser")

    for node in soup.select(
        "script, style, noscript, svg, nav, footer"
    ):
        node.decompose()

    root = soup.select_one("main") or soup.body or soup
    heading = root.select_one("h1")
    if heading:
        title = norm(heading.get_text(" ", strip=True))
        heading.clear()
        heading.string = title

    lines = [
        norm(s)
        for s in root.get_text("\n", strip=True).splitlines()
    ]

    return soup, [s for s in lines if s]


def section(lines: list[str], *possible_labels: str) -> str:
    keys = {
        normalized_label(x) for x in possible_labels
    }

    for i, line in enumerate(lines):
        matched = match_section(line)

        if matched and normalized_label(matched[0]) in keys:
            values = [matched[1]] if matched[1] else []

            for line_after in lines[i + 1:]:
                if match_section(line_after):
                    break

                if line_after not in {
                    "Показать полностью",
                    "Свернуть",
                }:
                    values.append(line_after)

            text = "\n".join(values).strip()

            for label in possible_labels:
                prefix = re.compile(
                    r"^" + re.escape(label) + r"\s*:\s*",
                    re.IGNORECASE,
                )
                text = prefix.sub("", text)

            return text

    return ""


def single_value(lines: list[str], *labels: str) -> str:
    value = section(lines, *labels)
    return value.splitlines()[0] if value else ""


def project_url(value: str) -> str | None:
    """Проверяет адрес карточки проекта."""

    url = urljoin(BASE, value.strip())
    parts = urlsplit(url)

    if parts.scheme != "https":
        return None

    if parts.hostname not in {
        "sl.dobro.ru",
        "www.sl.dobro.ru",
    }:
        return None

    path = parts.path.rstrip("/")

    if not CARD_RE.match(path):
        return None

    return urlunsplit(
        ("https", "sl.dobro.ru", path, "", "")
    )


# Дополнительные атрибуты, которые могут
# содержать адрес карточки проекта.

LINK_ATTRIBUTES = (
    "href",
    "data-href",
    "data-url",
    "data-to",
    "data-path",
    "to",
)

ROUTE_IN_TEXT = re.compile(
    r"(?<![\w/])"
    r"(?:https?://(?:www\.)?sl\.dobro\.ru)?"
    r"(/catalog/\d+)(?!\d)",
    re.I,
)



def extract_card_links(html: str) -> list[str]:
    """Извлекает ссылки на проекты из HTML каталога."""

    soup = BeautifulSoup(html, "html.parser")
    result = []

    def add_link(value: str):
        url = project_url(value)
        if url and url not in result:
            result.append(url)

    # 1. Ищем обычные HTML-ссылки.
    attributes = [
        "href",
        "data-href",
        "data-url",
        "data-to",
        "data-path",
        "to",
    ]

    for tag in soup.find_all(True):
        for attr in attributes:
            value = tag.get(attr)

            if isinstance(value, str):
                add_link(value)

    # 2. Ищем идентификаторы социальных задач
    # во встроенных данных Next.js.
    #
    # Пример фрагмента:
    # \"item\":{\"name\":\"...\",\"id\":5611}

    pattern = re.compile(
        r'\\"item\\":\{[^{}]{0,2000}?\\"id\\":(\d+)\}'
    )

    for script in soup.find_all("script"):
        script_text = script.get_text()

        for match in pattern.finditer(script_text):
            project_id = match.group(1)
            add_link(f"/catalog/{project_id}")

    return result



def write_catalog_debug(
    page,
    response_status: int | None,
) -> None:
    """Сохраняет диагностические сведения о каталоге."""

    html = page.content()

    Path("catalog_debug.html").write_text(
        html,
        encoding="utf-8",
    )

    try:
        page.screenshot(
            path="catalog_debug.png",
            full_page=True,
            timeout=15000,
        )
    except Exception as exc:
        print(
            f"Не удалось сохранить скриншот: {exc}",
            file=sys.stderr,
        )

    soup = BeautifulSoup(html, "html.parser")

    clickable = soup.select(
        "a, button, [role='link'], "
        "[onclick], [data-href], "
        "[data-url], [data-to]"
    )

    preview = []

    for tag in clickable:
        attrs = {
            key: str(tag.get(key, ""))[:180]
            for key in (
                *LINK_ATTRIBUTES,
                "onclick",
                "role",
            )
            if tag.has_attr(key)
        }

        txt = norm(
            tag.get_text(" ", strip=True)
        )[:110]

        if attrs or txt:
            preview.append(
                {
                    "tag": tag.name,
                    "text": txt,
                    "attributes": attrs,
                }
            )

        if len(preview) >= 60:
            break

    root = (
        soup.select_one("main")
        or soup.body
        or soup
    )

    report = {
        "final_url": page.url,
        "http_status": response_status,
        "page_title": page.title(),
        "html_size": len(html),
        "anchors": len(soup.select("a[href]")),
        "found_project_links": extract_card_links(html),
        "clickable_elements_preview": preview,
        "main_text_preview": norm(
            root.get_text(" ", strip=True)
        )[:2500],
    }

    Path("catalog_diagnostic.json").write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        "Диагностика сохранена: "
        "catalog_diagnostic.json, "
        "catalog_debug.html, "
        "catalog_debug.png",
        file=sys.stderr,
    )

    print(
        f"DOM: ссылок <a href> — {report['anchors']}; "
        f"адресов проектов — "
        f"{len(report['found_project_links'])}",
        file=sys.stderr,
    )


@dataclass
class Project:
    id: int
    title: str
    description: str
    organization: str | None
    published_at: str | None
    period: str | None
    target_audience: str | None
    desired_product: str | None
    categories: list[str]
    tags: list[str]
    url: str

class UnavailableCard(ValueError):
    """Карточка удалена или больше недоступна."""


def extract_categories(lines: list[str], title: str) -> list[str]:
    """Извлекает категории, указанные под названием проекта."""

    try:
        title_index = lines.index(title)
    except ValueError:
        return []

    categories = []

    for line in lines[title_index + 1:]:
        # В карточке направления идут между заголовком и блоком партнёра.
        section_marker = match_section(line)
        if section_marker:
            if normalized_label(section_marker[0]) == "социальный партнер":
                return categories
            return []

        value = norm(line)

        if normalized_label(value) in {"направление", "направления", "категории"}:
            continue

        if value and value not in categories:
            categories.append(value)

    return []




def parse_card(html: str, url: str) -> Project:
    """Извлекает данные из карточки социального заказа."""

    normalized = project_url(url)

    if not normalized:
        raise ValueError(
            f"Неизвестный адрес карточки: {url}"
        )

    task_id = int(
        CARD_RE.match(
            urlsplit(normalized).path
        ).group(1)
    )

    soup, lines = text_lines(html)

    if re.search(
        r"возможно\s*,?\s+вы ошиблись\s*[,!.]?\s+такой страницы не существует",
        norm(" ".join(lines)),
        re.IGNORECASE,
    ):
        raise UnavailableCard(f"Карточка {task_id} недоступна")

    h1 = (
        soup.select_one("main h1")
        or soup.select_one("h1")
    )

    title = (
        norm(h1.get_text(" ", strip=True))
        if h1
        else ""
    )

    if not title:
        raise ValueError(
            f"На карточке {task_id} не найден заголовок H1"
        )

    start = next(
        (
            i for i, s in enumerate(lines)
            if s == title
        ),
        0,
    )

    body_lines = lines[start:]
    displayed_id = single_value(body_lines, "ID задачи")
    if displayed_id and displayed_id != str(task_id):
        raise ValueError(f"ID карточки {displayed_id} не совпадает с ID в URL {task_id}")

    published = single_value(
        lines,
        "Дата публикации",
    )

    date_match = DATE_RE.search(published)

    return Project(
        id=task_id,
        title=title,
        description=section(
            body_lines,
            "Описание",
        ),
        organization=single_value(
            body_lines,
            "Социальный партнер",
            "Социальный партнёр",
        ) or None,
        published_at=(
            date_match.group(0)
            if date_match
            else None
        ),
        period=section(
            body_lines,
            "Период осуществления проектной деятельности",
        ) or None,
        target_audience=section(
            body_lines,
            "Целевая аудитория",
        ) or None,
        desired_product=section(
            body_lines,
            "Желаемый продукт",
        ) or None,
        categories=extract_categories(lines, title),
        tags=[],
        url=normalized,
    )


def read_urls(path: Path) -> list[str]:
    """Читает список прямых ссылок из TXT-файла."""

    result = []

    for line in path.read_text(
        encoding="utf-8-sig"
    ).splitlines():
        candidate = line.strip()

        if not candidate:
            continue

        if candidate.startswith("#"):
            continue

        link = project_url(candidate)

        if link and link not in result:
            result.append(link)
        else:
            print(
                f"Пропускаю неизвестную/повторную ссылку: "
                f"{candidate}",
                file=sys.stderr,
            )

    return result


def write_json(
    projects: list[Project],
    path: Path,
) -> None:
    """Сохраняет проекты в JSON."""

    payload = {
        "source": CATALOG,
        "collected_at": datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds"),
        "count": len(projects),
        "projects": [
            asdict(item)
            for item in projects
        ],
    }

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )



def discover_online(
    page,
    *,
    max_projects: int,
    max_rounds: int,
    delay: float,
    debug: bool = False,
) -> list[str]:
    """Находит карточки проектов на страницах каталога."""

    result = []

    for page_number in range(1, max_rounds + 1):

        if page_number == 1:
            url = CATALOG
        else:
            url = f"{CATALOG}?page={page_number}"

        print(
            f"Открываю страницу каталога №{page_number}",
            file=sys.stderr,
        )

        response = page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=45000,
        )

        if response is not None and response.status in (
            401, 403, 429
        ):
            print(
                f"Доступ ограничен: HTTP {response.status}.",
                file=sys.stderr,
            )
            break

        page.wait_for_timeout(2500)

        html = page.content()
        links = extract_card_links(html)

        print(
            f"Найдено карточек на странице: {len(links)}",
            file=sys.stderr,
        )

        if debug and page_number == 1:
            write_catalog_debug(
                page,
                response.status if response else None,
            )

        if not links:
            print(
                "Карточки не найдены. "
                "Останавливаю просмотр каталога.",
                file=sys.stderr,
            )
            break

        new_count = 0

        for link in links:
            if link not in result:
                result.append(link)
                new_count += 1

            if len(result) >= max_projects:
                return result

        if new_count == 0:
            print(
                "Новых проектов нет.",
                file=sys.stderr,
            )
            break

        if page_number < max_rounds:
            time.sleep(delay)

    return result



def collect_online(
    urls_file: Path | None,
    max_projects: int,
    delay: float,
    rounds: int,
    debug: bool,
) -> list[Project]:
    """Получает и обрабатывает карточки проектов."""

    from playwright.sync_api import sync_playwright

    projects = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True
        )

        context = browser.new_context(
            locale="ru-RU",
            viewport={
                "width": 1365,
                "height": 900,
            },
        )

        page = context.new_page()

        try:
            if urls_file:
                urls = read_urls(
                    urls_file
                )[:max_projects]
            else:
                urls = discover_online(
                    page,
                    max_projects=max_projects,
                    max_rounds=rounds,
                    delay=delay,
                    debug=debug,
                )

            if not urls:
                print(
                    "В каталоге не найдены ссылки "
                    "на проекты. Возможно, каталог "
                    "не загрузил карточки или "
                    "использует другую разметку. "
                    "Изучи catalog_diagnostic.json "
                    "после запуска с --debug.",
                    file=sys.stderr,
                )
                return []

            print(
                f"Найдено ссылок: {len(urls)}",
                file=sys.stderr,
            )

            for index, url in enumerate(
                urls, 1
            ):
                if index > 1 or not urls_file:
                    time.sleep(delay)

                try:
                    response = page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=45000,
                    )

                    if (
                        response is not None
                        and response.status
                        in (401, 403, 429)
                    ):
                        print(
                            f"Доступ ограничен: "
                            f"HTTP {response.status}; "
                            f"останавливаю работу.",
                            file=sys.stderr,
                        )
                        break

                    page.wait_for_timeout(1200)

                    card = parse_card(
                        page.content(),
                        url,
                    )

                    if not card.description:
                        print(
                            f"[{index}/{len(urls)}] "
                            f"Внимание: описание пустое.",
                            file=sys.stderr,
                        )

                        if debug:
                            Path(
                                f"card_{card.id}_debug.html"
                            ).write_text(
                                page.content(),
                                encoding="utf-8",
                            )

                    projects.append(card)

                    print(
                        f"[{index}/{len(urls)}] "
                        f"{card.id}: {card.title}",
                        file=sys.stderr,
                    )

                except Exception as exc:
                    print(
                        f"[{index}/{len(urls)}] "
                        f"Ошибка {url}: {exc}",
                        file=sys.stderr,
                    )

        finally:
            context.close()
            browser.close()

    return projects


def collect_offline(
    directory: Path,
    max_projects: int,
) -> list[Project]:
    """Обрабатывает локально сохранённые HTML-файлы."""

    projects = []

    for path in sorted(
        directory.glob("*.html")
    )[:max_projects]:

        if not path.stem.isdigit():
            print(
                f"Пропущен файл без числового ID: "
                f"{path.name}",
                file=sys.stderr,
            )
            continue

        url = f"{CATALOG}/{path.stem}"

        try:
            project = parse_card(
                path.read_text(
                    encoding="utf-8"
                ),
                url,
            )

            projects.append(project)

        except Exception as exc:
            print(
                f"Ошибка обработки "
                f"{path.name}: {exc}",
                file=sys.stderr,
            )

    return projects


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Сохранить сведения "
            "о социальных задачах в JSON"
        )
    )

    source = parser.add_mutually_exclusive_group()

    source.add_argument(
        "--urls",
        type=Path,
        help="TXT-файл с URL карточек",
    )

    source.add_argument(
        "--html-dir",
        type=Path,
        help="Папка с локальными HTML",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("projects.json"),
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Максимум карточек за запуск",
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=3.0,
        help="Пауза между действиями, минимум 2 секунды",
    )

    parser.add_argument(
        "--rounds",
        type=int,
        default=12,
        help="Количество попыток подгрузки каталога",
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Сохранить диагностику каталога",
    )

    args = parser.parse_args()

    if (
        args.limit < 1
        or args.rounds < 1
        or args.delay < 2
    ):
        parser.error(
            "Укажите --limit >= 1, "
            "--rounds >= 1 и --delay >= 2"
        )

    if args.html_dir:
        if not args.html_dir.is_dir():
            parser.error(
                "Папка --html-dir не найдена"
            )

        projects = collect_offline(
            args.html_dir,
            args.limit,
        )

    else:
        if (
            args.urls
            and not args.urls.is_file()
        ):
            parser.error(
                "Файл --urls не найден"
            )

        projects = collect_online(
            args.urls,
            args.limit,
            args.delay,
            args.rounds,
            args.debug,
        )

    write_json(
        projects,
        args.output,
    )

    print(
        f"Готово: {len(projects)} проектов. "
        f"Файл: {args.output.resolve()}"
    )

    if not projects:
        print(
            "Внимание: ни одна карточка "
            "не собрана. Это не подтверждает "
            "отсутствие проектов.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
