"""Размеченные карточки, единицы наблюдения и разбиение без общих организаторов."""
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re

import numpy as np
from sklearn.model_selection import GroupKFold

from studportrait_classifier.catalog import ALL_INTERESTS
from studportrait_classifier.core import FIELDS as SOURCE_FIELDS
from studportrait_classifier.lexicon import ACTIVITY_PHRASES

DATA = Path(__file__).parent / "data"
FIELDS = ("title", "desired_product", "description", "target_audience")
LABEL_CODES = {"interests": sorted(ALL_INTERESTS), "activities": sorted(ACTIVITY_PHRASES)}
CODES = [(k, c) for k, codes in LABEL_CODES.items() for c in codes]
GROUPS = {kind: [i for i, (k, _) in enumerate(CODES) if kind == k] for kind in LABEL_CODES}
THRESHOLDS = {"interests": .5, "activities": .6}
ARCHIVE = "archive_27"
CHUNK_LENGTH = 360
N_FOLDS = 5
SIMILARITY = .8
SEED = 20261215


def read(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def records(*, original=False):
    """Для всех новых расчётов используем проверенные ответы. Архив доступен явно."""
    rows = []
    for name in ("moscow", "control", "dobro"):
        rows.extend({**r, "split": "train"} for r in read(DATA / f"{name}.json")["labels"])
    for name in ("local", "external"):
        rows.extend(read(DATA / f"{name}.json"))
    for name in ("purpose", "holdout"):
        rows.extend(read(DATA / f"{name}.json")["labels"])
    rows.extend({**r, "split": ARCHIVE} for r in read(DATA / "archive.json")["labels"])
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Повтор ID в разметке")
    if not original:
        apply_review(rows, read(DATA / "review.json"))
    return rows


def apply_review(rows, review):
    """Воспроизводим обе редакции поверх неизменённых исходников, без доступа к прогнозам."""
    by_id = {row["id"]: row for row in rows}
    for stage in ("labels", "corrections"):
        seen = set()
        for decision in review[stage]:
            key = decision["id"]
            if key not in by_id or key in seen:
                raise ValueError(f"Неизвестный или повторный ID разметки {key}")
            seen.add(key)
            row = by_id[key]
            if evidence := decision.get("evidence"):
                text = " ".join(row["project"][evidence["field"]].split())
                if evidence["quote"] not in text:
                    raise ValueError(f"Нет подтверждающей цитаты для {key}")
            active = set(row["gold"]["activities"])
            for code, enabled in decision.items():
                if code in {"id", "reason", "evidence"}:
                    continue
                if code not in LABEL_CODES["activities"] or type(enabled) is not bool:
                    raise ValueError(f"Некорректная поправка {key} / {code}")
                if enabled:
                    active.add(code)
                else:
                    active.discard(code)
            if active.intersection(row.get("excluded_activities", [])):
                raise ValueError(f"Взаимоисключающие метки {key}")
            row["gold"]["activities"] = sorted(active)
            row["annotation_note"] = decision["reason"]


def targets(rows):
    return np.array([[code in row["gold"][kind] for kind, code in CODES] for row in rows], dtype=bool)


def fragments(project):
    """Сохраняет исходную нумерацию 379 размеченных фрагментов."""
    for field in SOURCE_FIELDS:
        for part in re.split(r"(?<=[.!?;])\s+|[\r\n]+", project.get(field) or ""):
            part = " ".join(part.split())
            while len(part) > CHUNK_LENGTH:
                end = part.rfind(" ", 0, CHUNK_LENGTH)
                if end <= 0:
                    end = CHUNK_LENGTH
                yield field, part[:end]
                part = part[end:].strip()
            if part:
                yield field, part


def normalize(value):
    return re.sub("[^а-яa-z0-9]", "", value.casefold().replace("ё", "е"))


def groups_for(rows):
    """Компоненты связности. У 27 архивных проектов нет организатора, держим их вместе."""
    parents = list(range(len(rows)))
    organizers = [normalize(row.get("organization") or ARCHIVE) for row in rows]
    titles = [normalize(r["project"]["title"]) for r in rows]
    parts = [[set(re.findall("[а-яa-z0-9]+", (row["project"].get(k) or "").casefold().replace("ё", "е")))
              for k in ("description", "desired_product")] for row in rows]

    def root(i):
        while i != parents[i]:
            i = parents[i]
        return i

    for i, j in combinations(range(len(rows)), 2):
        if (organizers[i] == organizers[j] or titles[i] == titles[j]
                or any(a and b and len(a & b) >= SIMILARITY * len(a | b) for a, b in zip(parts[i], parts[j]))):
            parents[root(i)] = root(j)
    return np.array([root(i) for i in range(len(rows))])


def splits(groups):
    """Внешняя проверка и отдельный подбор на четверти оставшихся групп."""
    outer = GroupKFold(n_splits=N_FOLDS)
    inner = GroupKFold(n_splits=4)
    for i, (other, test) in enumerate(outer.split(groups, groups=groups)):
        options = list(inner.split(other, groups=groups[other]))
        train, dev = options[i % len(options)]
        yield other[train], other[dev], test
