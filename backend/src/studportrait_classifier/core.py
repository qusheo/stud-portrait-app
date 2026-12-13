"""Быстрая воспроизводимая классификация русскоязычных проектов без LLM.

Используются стемминг Snowball + словари цельных фраз, а не поиск подстроки.
Шкала 0..1 — эвристическая сила сигнала, НЕ вероятность и НЕ модельный confidence.
"""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import re
from typing import Any, Mapping

from nltk.stem.snowball import RussianStemmer

from .catalog import ALL_INTERESTS, CATEGORY_PRIORS, DOBRO_DIRECTIONS, direction_id, validate_catalog
from .context import evidence_role
from .lexicon import (
    TOPIC_PHRASES, ACTIVITY_PHRASES, PRODUCT_PHRASES,
    ACTIVITY_INTERESTS, TASK_ORIENTED_INTERESTS,
)

TOKEN = re.compile(r"[a-zа-яё0-9]+", re.IGNORECASE)
SENTENCE_BOUNDARY = re.compile(r"[.!?;\n]+")
STEMMER = RussianStemmer()
TOPIC_WEIGHTS = {
    "title": .89, "desired_product": .74, "description": .49, "target_audience": .30,
    "problem_statement": .67, "goal": .78, "tasks": .57,
    "roadmap_activities": .35, "result_indicators": .40,
}
ACTION_WEIGHTS = {
    "title": .94, "desired_product": .89, "description": .61,
    "goal": .78, "tasks": .88, "roadmap_activities": .82, "result_indicators": .58,
}
PRODUCT_WEIGHTS = {
    "title": .85, "desired_product": .92, "goal": .80, "tasks": .83,
    "roadmap_activities": .70, "result_indicators": .76,
}
FIELDS = tuple(TOPIC_WEIGHTS)
CLASSIFIER_VERSION = "1.4.0"
NEGATIONS = frozenset({"не", "без", "исключается", "отсутствие"})


@lru_cache(maxsize=80000)
def stem(token: str) -> str:
    token = token.casefold().replace("ё", "е")
    return STEMMER.stem(token) if token.isalpha() else token


def tokens(value: str) -> tuple[str, ...]:
    return tuple(stem(t) for t in TOKEN.findall(value or ""))


def _index_rules(lexicon: Mapping[str, tuple[str, ...]]) -> dict[str, list[tuple[tuple[str, ...], str, str]]]:
    index = defaultdict(list)
    for code, phrases in lexicon.items():
        for phrase in phrases:
            phrase_tokens = tokens(phrase)
            if phrase_tokens:
                index[phrase_tokens[0]].append((phrase_tokens, code, phrase))
    return dict(index)


@lru_cache(maxsize=1)
def _indexes() -> tuple[dict, dict, dict]:
    validate_catalog()
    assert set(TOPIC_PHRASES) == ALL_INTERESTS, "Для каждого интереса нужен словарь фраз"
    assert set(ACTIVITY_PHRASES) == set(ACTIVITY_INTERESTS)
    assert set(PRODUCT_PHRASES).issubset(ACTIVITY_PHRASES)
    assert all(c in ALL_INTERESTS for codes in ACTIVITY_INTERESTS.values() for c in codes)
    return tuple(map(_index_rules, (TOPIC_PHRASES, ACTIVITY_PHRASES, PRODUCT_PHRASES)))


def _negated(original: list[str], start: int) -> bool:
    """Ограниченная проверка отрицания рядом с фразой (не полный синтаксический анализ)."""
    window = [w.casefold().replace("ё", "е") for w in original[max(0, start - 5):start]]
    # Contrast starts an independent clause, unlike an enumerating «и».
    for boundary in ("но", "а"):
        if boundary in window:
            window = window[len(window) - window[::-1].index(boundary):]
    if "без" in window or "отсутствие" in window or "исключается" in window:
        return True
    if "не" not in window:
        return False
    last = len(window) - 1 - window[::-1].index("не")
    # «не только разработка...», «не менее ...» — не отрицание деятельности.
    if last + 1 < len(window) and window[last + 1] in ("только", "менее"):
        return False
    return True


def _adjective_like(token: str) -> bool:
    """Разрешает один определяющий признак в устойчивых глагольно-именных фразах."""
    return token.endswith(("ого", "ему", "ому", "ых", "их", "ыми", "ими", "ый", "ий", "ой", "ую", "ая", "ое", "ые", "яя", "ее"))


def _match_sentence(sentence: str, index: dict, allow_one_adjective: bool = False) -> list[tuple]:
    raw_tokens = [t.casefold() for t in TOKEN.findall(sentence)]
    normalized = tuple(stem(t) for t in raw_tokens)
    matches = []
    for pos, first in enumerate(normalized):
        for phrase_tokens, code, phrase in index.get(first, ()):
            end = pos + len(phrase_tokens)
            matched = normalized[pos:end] == phrase_tokens
            if not matched and allow_one_adjective and len(phrase_tokens) >= 2:
                # Пропускаем до трёх последовательных прилагательных между словами
                # фразы: «создание бесплатного общедоступного сайта» → «создание сайта».
                i, j, skipped = pos, 0, 0
                while j < len(phrase_tokens) and i < len(normalized):
                    if normalized[i] == phrase_tokens[j]:
                        i += 1
                        j += 1
                    elif j > 0 and skipped < 3 and _adjective_like(raw_tokens[i]):
                        i += 1
                        skipped += 1
                    else:
                        break
                matched = j == len(phrase_tokens)
                if matched:
                    end = i
            if not matched:
                continue
            matches.append((code, phrase, pos, end, _negated(raw_tokens, pos)))
    return matches


def _field(project: Any, name: str) -> str:
    value = project.get(name) if isinstance(project, Mapping) else getattr(project, name, None)
    if isinstance(value, (list, tuple)):
        return "\n".join(str(item) for item in value if item)
    return str(value).strip() if value is not None else ""


def _categories(project: Any) -> list:
    value = project.get("categories") if isinstance(project, Mapping) else getattr(project, "categories", None)
    return list(value) if isinstance(value, (list, tuple)) else []


def _evaluate_match(raw, match, *, field, kind, weights):
    """Apply context and existing strength caps independently of aggregation."""
    code, phrase, start, end, negated = match
    role, reason = evidence_role(raw, start, end, field=field,
                                 kind=kind, code=code, phrase=phrase)
    strength = weights.get(field, 0)
    accepted = not negated and bool(strength)
    if kind != "interest":
        accepted = accepted and role in {"direct_task", "deliverable"}
    elif code in TASK_ORIENTED_INTERESTS:
        accepted = accepted and role not in {"reused_asset", "organizational_context"}
    if kind == "interest":
        if field not in ("title", "goal", "tasks") and phrase in {
            "музей", "социальные сети", "соцсети", "логотип",
            "фестиваль", "конференция", "форум", "ярмарка",
        }:
            strength = min(strength, .24)
        if field in ("description", "target_audience", "problem_statement") and code in TASK_ORIENTED_INTERESTS:
            strength = min(strength, .24)
    return {
        "feature": f"{kind}:{code}", "phrase": phrase, "source": field,
        "evidence_type": role, "raw_strength": weights.get(field, 0),
        "final_strength": round(strength, 3) if accepted else 0,
        "accepted": accepted,
        "reason": "negated" if negated else (reason if field in weights else "source_not_used_for_feature"),
    }


def classify_project(project: Any, *, diagnostics: bool = False) -> dict:
    """Получает объект ServiceLearningProject ИЛИ dict, возвращает JSON-совместимый профиль.

    Не изменяет исходный объект и не делает запросов в БД. Предполагаемые
    компетенции/мотиваторы/ценности НЕ определяет по тексту проекта.
    """
    topic_index, action_index, product_index = _indexes()
    topic_scores: dict[str, float] = {}
    activity_scores: dict[str, float] = {}
    product_scores: dict[str, float] = {}
    scores = {"interest": topic_scores, "activity": activity_scores, "product": product_scores}
    evidence: dict[str, list[dict]] = defaultdict(list)
    per_source: dict[str, set[str]] = defaultdict(set)
    unknown_categories = []
    decisions = []

    def record(kind: str, code: str, strength: float, field: str, phrase: str) -> None:
        key = f"{kind}:{code}"
        dest = scores[kind]
        dest[code] = max(dest.get(code, 0.0), strength)
        per_source[key].add(field)
        item = {"source": field, "phrase": phrase, "strength": round(strength, 3)}
        if item not in evidence[key] and len(evidence[key]) < 8:
            evidence[key].append(item)

    for category in _categories(project):
        id_ = direction_id(category)
        if id_ is None:
            unknown_categories.append(str(category))
            continue
        for code, strength in CATEGORY_PRIORS[id_].items():
            record("interest", code, strength, "categories", DOBRO_DIRECTIONS[id_])

    for field in FIELDS:
        value = _field(project, field)
        if not value:
            continue
        # Не считаем 15 повторений слова в одном описании 15 независимыми сигналами.
        for sentence in SENTENCE_BOUNDARY.split(value):
            if not sentence.strip():
                continue
            raw = TOKEN.findall(sentence)
            for kind, index, weights in (
                ("interest", topic_index, TOPIC_WEIGHTS),
                ("activity", action_index, ACTION_WEIGHTS),
                ("product", product_index, PRODUCT_WEIGHTS),
            ):
                if field not in weights and not diagnostics:
                    continue
                for code, phrase, start, end, negated in _match_sentence(
                    sentence, index, allow_one_adjective=kind != "interest"
                ):
                    decision = _evaluate_match(
                        raw, (code, phrase, start, end, negated), field=field, kind=kind, weights=weights
                    )
                    if diagnostics:
                        decisions.append({**decision, "context": sentence.strip()})
                    accepted = decision["accepted"]
                    strength = decision["final_strength"]
                    if accepted:
                        record(kind, code, strength, field, phrase)
                        if kind == "product":
                            record("activity", code, strength, field, phrase)

    # Сильные сигналы фактической деятельности → соответствующий интерес.
    task_interests = {}
    for activity, score in activity_scores.items():
        for interest in ACTIVITY_INTERESTS.get(activity, ()):
            s = round(score * .96, 3)
            task_interests[interest] = max(task_interests.get(interest, 0), s)
            record("interest", interest, s, f"activity:{activity}", activity)

    # Небольшой бонус за совпадение в НЕЗАВИСИМЫХ полях: max + 0.04 за поле, cap 0.98
    for code in topic_scores:
        sources = per_source[f"interest:{code}"]
        distinct = sources.intersection((*FIELDS, "categories"))
        if len(distinct) >= 2:
            topic_scores[code] = min(.98, topic_scores[code] + .04 * (len(distinct) - 1))

    result = {
        "project_id": project.get("id") if isinstance(project, Mapping) else getattr(project, "id", None),
        "source_kind": _field(project, "source_kind") or "dobro",
        "interests": dict(sorted((k, round(v, 3)) for k, v in topic_scores.items())),
        "activities": dict(sorted((k, round(v, 3)) for k, v in activity_scores.items())),
        "products": dict(sorted((k, round(v, 3)) for k, v in product_scores.items())),
        "task_interests": dict(sorted(task_interests.items())),
        "evidence": dict(sorted(evidence.items())),
        "unknown_categories": unknown_categories,
        "classifier_version": CLASSIFIER_VERSION,
    }

    if diagnostics:
        result["diagnostics"] = decisions
    return result
