"""Быстрая воспроизводимая классификация русскоязычных проектов без LLM.

Используются стемминг Snowball + словари цельных фраз, а не поиск подстроки.
Шкала 0..1 — эвристическая сила сигнала, НЕ вероятность и НЕ модельный confidence.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from functools import lru_cache
import re
from typing import Any, Iterable, Mapping, NamedTuple

from nltk.stem.snowball import RussianStemmer

from .activity import (
    GENERIC_DOCUMENTS, MAX_GRADE, QUALIFIED_OUTPUTS, SOFTWARE, Grade, assess, group_components, set_grade,
)
from .catalog import ALL_INTERESTS, CATEGORY_PRIORS, DOBRO_DIRECTIONS, direction_id, validate_catalog
from .context import (
    ALTERNATIVES, CLAUSE_LINKS, COORDINATORS, OTHER_DIGITAL_OPERATION,
    adjective_like, evidence_role, sections, work_sections,
)
from .labels import activity_labels, product_labels, topic_classes
from .operations import action_index, nearest_action, sentence_actions
from .topic_model import collect_terms, suggestions
from .lexicon import (
    TOPIC_PHRASES, ACTIVITY_NAMES, ACTIVITY_PHRASES, PRODUCT_PHRASES,
    ACTIVITY_INTERESTS, TASK_ORIENTED_INTERESTS,
    ACTION_EQUIVALENTS, MAX_PHRASE_MODIFIERS, BENEFICIARY_INTERESTS,
    AUDIO_POSTPRODUCTION_PHRASES, DIGITAL_ACTIONS, SOFTWARE_OBJECTS, VOLUNTEER_MENTIONS,
)

TOKEN = re.compile(r"[a-zа-яё0-9]+", re.IGNORECASE)
SENTENCE_BOUNDARY = re.compile(r"[.!?;\n]+")
STEMMER = RussianStemmer()
TOPIC_WEIGHTS = {
    "title": .89, "desired_product": .74, "description": .49, "target_audience": .30,
    "problem_statement": .67, "goal": .78, "tasks": .57,
    "roadmap_activities": .35, "result_indicators": .40,
}
FIELDS = tuple(TOPIC_WEIGHTS)
CLASSIFIER_VERSION = "1.13.0"
DEFAULT_LANGUAGE = object()
NEGATIONS = frozenset({"не", "без", "исключается", "отсутствие"})


@lru_cache(maxsize=1)
def _action_stems() -> dict[str, str]:
    return {
        STEMMER.stem(word): STEMMER.stem(group[0])
        for group in ACTION_EQUIVALENTS for word in group
    }


@lru_cache(maxsize=80000)
def stem(token: str) -> str:
    token = token.casefold().replace("ё", "е")
    if not token.isalpha():
        return token
    value = STEMMER.stem(token)
    return _action_stems().get(value, value)


def tokens(value: str) -> tuple[str, ...]:
    return tuple(stem(t) for t in TOKEN.findall(value or ""))


# При нескольких определениях одного объекта носитель важнее назначения игры.
GAME_TYPES = ("Обучающая игра", "Интерактивное мероприятие", "Настольная игра", "Цифровая игра")
GAME_NOUNS = ("игр", "квест", "приложени", "викторин")
DIGITAL_TARGETS = {"Веб-приложение", "Приложение", "Мобильное приложение", "Чат-бот"}
ANTECEDENT_WINDOW = 10
DIGITAL_STEMS = frozenset(stem(word) for word in SOFTWARE_OBJECTS)


def _index_rules(lexicon: Mapping[str, Iterable[str]]) -> dict[str, list[tuple[tuple[str, ...], str, str]]]:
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
    assert set(ACTIVITY_PHRASES) == set(ACTIVITY_INTERESTS) == set(ACTIVITY_NAMES)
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


def _phrase_end(raw, normalized, pos, phrase_tokens, allow_modifiers):
    i, j, skipped = pos, 0, 0
    while j < len(phrase_tokens) and i < len(normalized):
        if normalized[i] == phrase_tokens[j]:
            i += 1
            j += 1
        elif allow_modifiers and j > 0 and skipped < MAX_PHRASE_MODIFIERS and adjective_like(raw[i]):
            i += 1
            skipped += 1
        elif (allow_modifiers and j > 0 and raw[i] == "и" and i + 1 < len(raw)
              and skipped < MAX_PHRASE_MODIFIERS and adjective_like(raw[i - 1]) and adjective_like(raw[i + 1])):
            i += 1
            skipped += 1
        else:
            return None
    return i if j == len(phrase_tokens) else None


def _match_sentence(raw_tokens, normalized, index):
    for pos, first in enumerate(normalized):
        for phrase_tokens, code, phrase in index.get(first, ()):
            # Snowball conflates the verb «стать» with the noun «статья».
            if (phrase == "статья" and raw_tokens[pos] == "стать") or (phrase == "ПО" and raw_tokens[pos] != "ПО"):
                continue
            end = _phrase_end(raw_tokens, normalized, pos, phrase_tokens, allow_modifiers=True)
            if end is None:
                continue
            yield code, phrase, pos, end, _negated(raw_tokens, pos)


def _field(project: Any, name: str) -> str:
    value = project.get(name) if isinstance(project, Mapping) else getattr(project, name, None)
    if isinstance(value, (list, tuple)):
        return "\n".join(str(item) for item in value if item)
    return str(value).strip() if value is not None else ""


def _categories(project: Any) -> list:
    value = project.get("categories") if isinstance(project, Mapping) else getattr(project, "categories", None)
    return list(value) if isinstance(value, (list, tuple)) else []


def _evaluate_topic(raw, match, field, clause_start):
    """Apply context and existing strength caps independently of aggregation."""
    code, phrase, start, end, negated = match
    role, reason = evidence_role(raw, start, end, field=field,
                                 kind="interest", code=code, phrase=phrase, clause_start=clause_start)
    strength = TOPIC_WEIGHTS[field]
    accepted = not negated and bool(strength)
    if code in TASK_ORIENTED_INTERESTS:
        accepted = accepted and role not in {"reused_asset", "organizational_context"}
    if phrase in VOLUNTEER_MENTIONS and field != "title" and reason != "purpose_of_output":
        strength = min(strength, .30)
    if field == "target_audience" and code in BENEFICIARY_INTERESTS:
        strength = .55
    if field not in ("title", "goal", "tasks") and phrase in {
        "музей", "социальные сети", "соцсети", "логотип",
        "фестиваль", "конференция", "форум", "ярмарка",
    }:
        strength = min(strength, .24)
    if field in ("description", "target_audience", "problem_statement") and code in TASK_ORIENTED_INTERESTS:
        strength = min(strength, .24)
    return {
        "feature": f"interest:{code}", "phrase": phrase, "source": field,
        "evidence_type": role, "raw_strength": TOPIC_WEIGHTS[field],
        "final_strength": round(strength, 3) if accepted else 0,
        "accepted": accepted,
        "reason": "negated" if negated else reason,
    }


def _sentence_tokens(sentence, *, work=False):
    words, starts = [], []
    previous_end = clause = 0
    boundaries = ",()" if work else ",(:"
    for match in TOKEN.finditer(sentence):
        if any(c in sentence[previous_end:match.start()] for c in boundaries):
            clause = len(words)
        starts.append(clause)
        # Аббревиатуру ПО отличаем от предлога «по».
        words.append("ПО" if match[0] == "ПО" else match[0].casefold().replace("ё", "е"))
        previous_end = match.end()
    return words, starts


def _sentences(project, parts=None, *, outcomes=False):
    if parts is None:
        parts = ((source, _field(project, source)) for source in FIELDS)
    for position, (source, text) in enumerate(parts):
        for field, part in sections(source, text):
            for sentence, scope in work_sections(part, SENTENCE_BOUNDARY, outcomes=outcomes):
                words, starts = _sentence_tokens(sentence)
                if words:
                    yield position, source, field, sentence, words, starts, tuple(map(stem, words)), scope


def topic_terms(project):
    """Признаки для обучения на тех же полях и с той же нормализацией, что и при выдаче."""
    terms = {}
    for _, _, field, _, words, starts, stems, _ in _sentences(project):
        collect_terms(terms, words, stems, starts, TOPIC_WEIGHTS[field])
    return terms


def _resolve_digital_object(words, stems):
    """После «разработать сайт» фраза «наполнить его» ссылается на тот же объект."""
    if "его" not in words and "ее" not in words:
        return stems
    resolved = list(stems)
    for pos, word in enumerate(words):
        if word not in {"его", "ее"} or not pos or not words[pos - 1].startswith(OTHER_DIGITAL_OPERATION):
            continue
        antecedents = reversed(stems[max(0, pos - ANTECEDENT_WINDOW):pos - 1])
        resolved[pos] = next((token for token in antecedents if token in DIGITAL_STEMS), stems[pos])
    return resolved


def _game_types(words, matches):
    """Определяем носитель на каждом упоминании, включая «мобильная обучающая игра»."""
    types = {}
    for code, phrase, start, end, _ in matches:
        label = PRODUCT_PHRASES[code][phrase]
        if label not in GAME_TYPES:
            continue
        for pos in range(start, end):
            if words[pos].startswith(GAME_NOUNS):
                if pos not in types or GAME_TYPES.index(label) > GAME_TYPES.index(types[pos]):
                    types[pos] = label
    return types


def _shared_noun_matches(words, stems, matches, index):
    """В «карточную или мобильную игру» обе пары должны существовать в словаре."""
    for _, _, start, end, _ in matches:
        if start < 2 or end != start + 2 or words[start - 1] not in COORDINATORS:
            continue
        first = start - 2
        if not all(adjective_like(w) or w == "веб" for w in (words[first], words[start])):
            continue
        for pattern, code, phrase in index.get(stems[first], ()):
            if pattern == (stems[first], stems[end - 1]):
                # Правая граница первого варианта перед союзом сохраняет раздельный контекст.
                yield code, phrase, first, start - 1, _negated(words, first)


def _product_matches(words, stems, index):
    """Уточнение поглощает общее название только внутри одного совпадения."""
    matches = list(_match_sentence(words, stems, index))
    shared = list(_shared_noun_matches(words, stems, matches, index))
    if shared:
        matches = sorted(matches + shared, key=lambda match: match[2])
    specific = {pos for _, _, start, end, _ in matches if end - start > 1 for pos in range(start, end)}
    legal = {end for code, _, _, end, _ in matches if code == "legal_work"}
    games = _game_types(words, matches)
    for match in matches:
        code, phrase, start, end, _ = match
        if (phrase in QUALIFIED_OUTPUTS and start in specific) or (phrase in GENERIC_DOCUMENTS and end in legal):
            continue
        label = PRODUCT_PHRASES[code][phrase]
        if games and (label in GAME_TYPES or label in DIGITAL_TARGETS):
            if any(pos in games and games[pos] != label for pos in range(start, end)):
                continue
        yield match


@lru_cache(maxsize=1)
def _object_index():
    """Второй вход в тот же словарь действий для фраз вида «опрос надо провести»."""
    _, actions, _ = _indexes()
    words = action_index(stem)
    objects = defaultdict(list)
    for first, entries in actions.items():
        if first not in words:
            continue
        for pattern, code, phrase in entries:
            if len(pattern) > 1:
                objects[pattern[1]].append((pattern[1:], code, phrase, words[first][1]))
    return objects


def _object_actions(words, starts, stems, bind):
    """Проверяем действие на обеих сторонах объекта, включая словоформы вне прямого индекса."""
    index = _object_index()
    for start, token in enumerate(stems):
        for pattern, code, phrase, key in index.get(token, ()):
            end = _phrase_end(words, stems, start, pattern, allow_modifiers=True)
            if end is None or starts[start] != starts[end - 1]:
                continue
            for action in bind(start, end):
                if action.key == key:
                    pos = action.position
                    yield (code, phrase, min(pos, start), max(end, pos + 1), False), action


def _digital_actions(words, actions, match, action):
    """После объекта два глагола могут делить дополнение или противопоставляться."""
    if not action:
        return
    yield action
    pos = action.position
    if pos < match[3] or pos + 2 >= len(words) or words[pos + 1] not in CLAUSE_LINKS:
        return
    other = actions[pos + 2]
    if other and other.role in DIGITAL_ACTIONS:
        yield other


def _digital_operation(words, match, action):
    code, phrase, start, end, _ = match
    if action.role not in DIGITAL_ACTIONS or code != SOFTWARE:
        return None
    if PRODUCT_PHRASES[code][phrase] not in DIGITAL_TARGETS:
        return None
    if words[end - 1].startswith("приложени") and words[end:end + 1] == ["к"]:
        return None
    if start and words[start - 1] == "с":
        return None
    last = end - 1 if words[end - 1] == "для" else end
    first, last = min(action.position, start), max(action.position + 1, last)
    return DIGITAL_ACTIONS[action.role], " ".join(words[first:last]), first, last, False


def _activity_matches(words, starts, stems, index, actions, bind):
    for match in _match_sentence(words, stems, index):
        yield match, actions[match[2]] if actions else None
    if actions:
        yield from _object_actions(words, starts, stems, bind)


def _product_actions(words, matches, bind):
    """В перечне «игру или сайт надо создать» одно действие относится к обоим объектам."""
    bound = []
    following = {}
    for match in reversed(matches):
        start, end = match[2:4]
        candidates = bind(start, end) if bind else ()
        # У «разработать и продвигать» создание продукта и продвижение имеют общий объект.
        action = next((a for a in candidates if a.role in {"create", "change"}), next(iter(candidates), None))
        if not action and end < len(words) and words[end] in COORDINATORS:
            action = following.get(end + 1)
        if action and action.position >= end and action.role == "create":
            following[start] = action
        bound.append((match, action, candidates))
    yield from reversed(bound)


def _work_matches(words, starts, stems, field, contextual, language, sentence):
    _, activity_index, products = _indexes()
    actions, bind, evaluate = None, None, assess
    analysis = None
    if contextual:
        actions = sentence_actions(words, stems, stem)
        stems = _resolve_digital_object(words, stems)
        if language is None:
            def bind(start, end):
                local = nearest_action(words, starts, actions, start, end)
                return (local,) if local else ()
        else:
            analysis = language.analyze(words, starts, actions, stems, text=sentence)
            actions, bind, evaluate = analysis.actions, analysis.bindings, analysis.assess
    seen = set()
    for match, action in _activity_matches(words, starts, stems, activity_index, actions, bind):
        key = (match[0], match[2], match[3])
        if key in seen:
            continue
        seen.add(key)
        hit = evaluate(words, starts, match, field, "activity", contextual=contextual, action=action)
        # У «сделать презентацию либо курс» общий глагол не объединяет варианты.
        anchor = match[3] - 1 if action and action.position == match[2] else match[2]
        yield anchor, "activity", match[0], hit
    output_ends = set()
    named_products = set()
    matches = list(_product_matches(words, stems, products))
    names, roles = {}, ()
    if analysis and language.outcomes:
        from .outcomes import additional_candidates, expand_outcomes, mark_name
        names, roles = expand_outcomes(analysis, field, matches)
    for match, action, candidates in _product_actions(words, matches, bind):
        start, end = match[2:4]
        named_products.update(range(start, end))
        for candidate in dict.fromkeys((*_digital_actions(words, actions, match, action), *candidates)):
            operation = _digital_operation(words, match, candidate)
            if operation and (operation[0], operation[2], operation[3]) not in seen:
                seen.add((operation[0], operation[2], operation[3]))
                hit = evaluate(words, starts, operation, field, "activity", action=candidate)
                yield start, "activity", operation[0], hit
        # Общий глагол переносим только с подтверждённого соседнего результата.
        coordinated = start - 1 in output_ends and words[start - 1] in COORDINATORS
        hit = evaluate(words, starts, match, field, "product", contextual=contextual, coordinated=coordinated, action=action)
        if match in names:
            mark_name(hit, names[match])
        if hit["accepted"]:
            output_ends.add(end)
        yield start, "product", match[0], hit
    if analysis and language.patterns:
        yield from analysis.contextual_matches(field, named_products, seen)
    if analysis and language.outcomes:
        yield from additional_candidates(analysis, field, roles, seen)


class _WorkGroup(NamedTuple):
    """Фрагмент одного поручения. Соседние поля и варианты задания сохраняют свои границы."""
    position: int
    field: str
    text: str
    hits: list
    local: set[str]
    alternative: bool


def _work_groups(words, starts, stems, field, contextual, language, sentence):
    """Связанные части одного задания объединяются только внутри одного варианта."""
    boundaries = [pos for pos, word in enumerate(words) if word in ALTERNATIVES]
    # «К занятию сделать слайды, отдельно снять видео» сохраняет слайды в составе занятия.
    separate = []
    if contextual and language and language.clauses:
        separate = [pos for pos, word in enumerate(words) if word == "отдельно"]
    edges = [0, *separate, len(words)]
    branches = defaultdict(list)
    for start, kind, code, hit in _work_matches(words, starts, stems, field, contextual, language, sentence):
        branch = bisect_left(boundaries, start)
        part = bisect_left(separate, start)
        branches[branch, part].append((kind, code, hit))
    if not branches and contextual and language and language.outcomes:
        # Для уточнения состава отчёта доступно только соседнее предложение.
        yield " ".join(words), [], False
        return
    alternative = len({branch for branch, _ in branches}) > 1
    for (branch, part), hits in branches.items():
        left, right = edges[part:part + 2]
        if contextual and language and language.outcomes and boundaries:
            if branch:
                left = max(left, boundaries[branch - 1] + 1)
            if branch < len(boundaries):
                right = min(right, boundaries[branch])
        yield " ".join(words[left:right]), hits, alternative


def _mark_alternative_products(hits):
    """Явный выбор «сайт или приложение» сохраняется после объединения синонимов."""
    accepted = [(code, hit) for kind, code, hit in hits if kind == "product" and hit["accepted"]]
    phrases = defaultdict(list)
    for code, hit in accepted:
        phrases[code].append(hit["phrase"])
    labels = product_labels(phrases)
    for code, hit in accepted:
        if PRODUCT_PHRASES[code][hit["phrase"]] in labels:
            hit["alternative"] = True


def _text_decisions(project, diagnostics, terms, *, parts=None, contextual=True, merge=True, linked=True, language=DEFAULT_LANGUAGE):
    """Единственный разбор для выдачи, диагностики и сравнений по фрагментам."""
    if contextual and language is DEFAULT_LANGUAGE:
        from .language_index import default_analyzer
        language = default_analyzer()
    topics = _indexes()[0]
    pending, active = [], set()
    outcomes = bool(contextual and language and language.outcomes)
    for pos, source, field, sentence, words, starts, stems, scope in _sentences(project, parts, outcomes=outcomes):
        if terms is not None:
            collect_terms(terms, words, stems, starts, TOPIC_WEIGHTS[field])
        for match in _match_sentence(words, stems, topics):
            decision = _evaluate_topic(words, match, field, starts[match[2]])
            decision["source"] = source
            if diagnostics:
                decision.update(section=field, context=sentence, position=pos)
            yield "interest", match[0], decision
        # В кратком задании «сайт: наполнить» двоеточие связывает объект с действием.
        # Для тем сохраняются исходные границы признаков обученной модели.
        if ")" in sentence or ":" in sentence:
            _, starts = _sentence_tokens(sentence, work=True)
        groups = _work_groups(words, starts, stems, field, contextual, language, sentence)
        for text, hits, alternative in groups:
            if contextual and scope:
                for _, _, hit in hits:
                    if hit["accepted"]:
                        set_grade(hit, Grade.OTHER_ROLE, scope)
            for _, _, hit in hits:
                hit["source"] = source
                if diagnostics:
                    hit.update(section=field, context=sentence, position=pos)
            pending.append(_WorkGroup(pos, field, "" if scope and contextual else text, hits, set(), alternative))

    if outcomes:
        from .outcomes import confirm_group, confirm_reports
        confirm_reports(pending)
    for group in pending:
        group.local.update(h["activity"] for _, _, h in group.hits if h["accepted"])
        active.update(group.local)
    for group in pending:
        scope = group.local if group.alternative else active
        if outcomes:
            confirm_group(group, scope, merge=merge)
        if merge:
            group_components((hit for _, _, hit in group.hits), group.text, group.field, group.local, scope, linked=linked)
        if group.alternative:
            _mark_alternative_products(group.hits)
        yield from group.hits


def classify_project(project: Any, *, diagnostics: bool = False, use_topic_model: bool = True, language=DEFAULT_LANGUAGE) -> dict:
    """Получает объект ServiceLearningProject ИЛИ dict, возвращает JSON-совместимый профиль.

    По умолчанию используется локальный анализатор. Явное language=None оставляет базовые правила для сравнения.
    Не изменяет исходный объект и не делает запросов в БД. Предполагаемые
    компетенции/мотиваторы/ценности НЕ определяет по тексту проекта.
    """
    topic_scores: dict[str, float] = {}
    product_topics: dict[str, float] = {}
    activity_scores: dict[str, float] = {}
    product_scores: dict[str, float] = {}
    scores = {"interest": topic_scores, "activity": activity_scores, "product": product_scores}
    # Краткие подписи учитывают все результаты, даже если лимит примеров в evidence уже исчерпан.
    matched_phrases = {}
    work_phrases = defaultdict(set)
    product_phrases = defaultdict(dict)
    alternatives = set()
    evidence: dict[str, list[dict]] = defaultdict(list)
    per_source: dict[str, set[str]] = defaultdict(set)
    unknown_categories = []
    decisions = []

    def record(kind: str, code: str, strength: float, field: str, phrase: str, signal_class=None, matched=None) -> None:
        key = f"{kind}:{code}"
        dest = scores[kind]
        dest[code] = max(dest.get(code, 0.0), strength)
        per_source[key].add(field)
        item = {"source": field, "phrase": matched or phrase, "strength": round(strength, 3)}
        if signal_class is not None:
            item["signal_class"] = signal_class
        if field in FIELDS:
            matched_phrases[matched or phrase] = None
        elif field == "topic_model":
            # Объяснение модели содержит отдельные слова из разных мест текста.
            matched_phrases.update(dict.fromkeys(phrase.split()))
        if kind == "activity":
            work_phrases[code].add(phrase)
        elif kind == "product":
            product_phrases[code][phrase] = None
        if item not in evidence[key] and len(evidence[key]) < 8:
            evidence[key].append(item)

    for category in _categories(project):
        id_ = direction_id(category)
        if id_ is None:
            unknown_categories.append(str(category))
            continue
        for code, strength in CATEGORY_PRIORS[id_].items():
            record("interest", code, strength, "categories", DOBRO_DIRECTIONS[id_])

    terms = {} if use_topic_model else None
    for kind, code, decision in _text_decisions(project, diagnostics, terms, language=language):
        if diagnostics:
            decisions.append(decision)
        if not decision["accepted"]:
            if grade := decision.get("product_class"):
                record("product", code, grade / MAX_GRADE, decision["source"], decision["phrase"], grade,
                       decision.get("matched_text"))
            continue
        strength, field, phrase = decision["final_strength"], decision["source"], decision["phrase"]
        record(kind, code, strength, field, phrase, decision.get("signal_class"), decision.get("matched_text"))
        if kind == "product":
            if decision.get("alternative"):
                alternatives.add(PRODUCT_PHRASES[code][phrase])
            record("activity", decision["activity"], strength, field, phrase, decision["signal_class"], decision.get("matched_text"))
        elif kind == "interest" and decision["reason"] == "purpose_of_output":
            product_topics[code] = max(product_topics.get(code, 0), strength)

    # Для результата с явным назначением сохраняем отдельно темы до добавления интересов работы.
    subject_scores = topic_scores.copy()
    task_interests = {}
    for activity, score in activity_scores.items():
        if activity == "video_production" and work_phrases[activity] <= AUDIO_POSTPRODUCTION_PHRASES:
            # Audio adaptation of an existing film does not establish a camera-work interest.
            continue
        for interest in ACTIVITY_INTERESTS.get(activity, ()):
            s = round(score * .96, 3)
            task_interests[interest] = max(task_interests.get(interest, 0), s)
            record("interest", interest, s, f"activity:{activity}", activity)

    # Небольшой бонус за совпадение в НЕЗАВИСИМЫХ полях: max + 0.04 за поле, cap 0.98
    for code in subject_scores:
        sources = per_source[f"interest:{code}"]
        distinct = sources.intersection((*FIELDS, "categories"))
        if len(distinct) >= 2:
            bonus = .04 * (len(distinct) - 1)
            for target in (subject_scores, topic_scores):
                target[code] = min(.98, target[code] + bonus)

    if terms:
        for code, score, words in suggestions(terms, topic_scores):
            record("interest", code, score, "topic_model", words)
            subject_scores[code] = score
            if diagnostics:
                decisions.append({
                    "feature": f"interest:{code}", "phrase": words, "source": "topic_model",
                    "evidence_type": "inferred_topic", "raw_strength": score, "final_strength": score,
                    "accepted": True, "reason": "weighted_topic_terms", "context": words,
                })

    result = {
        "project_id": project.get("id") if isinstance(project, Mapping) else getattr(project, "id", None),
        "source_kind": _field(project, "source_kind") or "dobro",
        "interests": dict(sorted((k, round(v, 3)) for k, v in topic_scores.items())),
        "activities": dict(sorted((k, round(v, 3)) for k, v in activity_scores.items())),
        "products": dict(sorted((k, round(v, 3)) for k, v in product_scores.items())),
        "topic_classes": topic_classes(topic_scores, subject_scores, product_topics),
        "activity_labels": activity_labels(work_phrases),
        "product_labels": product_labels(product_phrases, alternatives),
        "matched_phrases": list(matched_phrases),
        "product_topics": dict(sorted(product_topics.items())),
        "task_interests": dict(sorted(task_interests.items())),
        "evidence": dict(sorted(evidence.items())),
        "unknown_categories": unknown_categories,
        "classifier_version": CLASSIFIER_VERSION,
    }

    if diagnostics:
        result["diagnostics"] = decisions
    return result
