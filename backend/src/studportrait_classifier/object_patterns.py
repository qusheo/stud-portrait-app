"""Определение значения объекта по зависимым словам внутри одной задачи."""
from collections import defaultdict
from functools import lru_cache

from . import core
from .activity import Grade, SOFTWARE, set_grade
from .lexicon import ACTION_LINK_WORDS, CONCEPT_LEMMAS, MAX_PHRASE_MODIFIERS, OBJECT_PATTERNS
from .senses import WINDOW


@lru_cache(maxsize=1)
def _patterns():
    concepts, patterns = defaultdict(set), defaultdict(list)
    for group, lemmas in CONCEPT_LEMMAS.items():
        for lemma in lemmas:
            concepts[lemma].add(group)
    for pattern in OBJECT_PATTERNS:
        patterns[pattern.group].append(pattern._replace(actions=tuple(map(core.stem, pattern.actions))))
    return dict(concepts), dict(patterns)


def _concepts(sentence, pos):
    token = sentence.tokens[pos]
    markers, _ = _patterns()
    result = {key: "lexicon" for key in markers.get(token.lemma, ())}
    external = sentence.analyzer.resources.concepts.get(token.key)
    if external:
        sense, _ = sentence.reading(pos)
        for key, ids in external.items():
            if not sense or sense in ids:
                result[key] = sense or "|".join(ids)
    return result


def _context(sentence, pos):
    """Определения слева и именная группа справа. Новый предикат, союз или запятая завершает группу."""
    left = pos
    while left > max(sentence.starts[pos], pos - MAX_PHRASE_MODIFIERS):
        if sentence.tokens[left - 1].pos not in {"ADJF", "PRTF"} or sentence.actions[left - 1]:
            break
        left -= 1
    end = pos + 1
    markers, _ = _patterns()
    for i in range(end, min(len(sentence.words), pos + WINDOW + 1)):
        token, word = sentence.tokens[i], sentence.words[i]
        if sentence.starts[i] != sentence.starts[pos] or word in ACTION_LINK_WORDS or word in {"без", "вместо"}:
            break
        if token.pos not in {"NOUN", "ADJF", "PRTF", "PREP"} and token.lemma not in markers:
            break
        if (token.pos == "NOUN" and token.lemma not in {"база", "основа"} and token.lemma not in markers
                and token.key not in sentence.analyzer.resources.concepts):
            # В «программе школы компьютерной грамотности» определение относится к вложенной группе.
            break
        end = i + 1
    return left, end


def _evidence(sentence, start, end, action):
    positions = list(range(start, end))
    if action and action.position < start:
        # Вынесенное назначение «для управления дроном необходимо разработать алгоритм».
        left = sentence.starts[action.position]
        prefix = sentence.words[left:action.position]
        if (prefix[:1] == ["для"] and len(prefix) <= WINDOW + 2
                and all(t.pos not in {"VERB", "INFN", "CONJ"} for t in sentence.tokens[left:action.position])):
            positions = list(range(left, action.position)) + positions
    facts = [(i, group, source) for i in positions for group, source in _concepts(sentence, i).items()]
    if sentence.links and action and action.role in {"create", "change"} and any(
            key in {"software_object", "component"} for _, key, _ in facts):
        operation = sentence.links.data_operation(end - 1)
        if operation:
            predicate, obj = operation
            facts.extend(((predicate, "processing", "relative_clause"), (obj, "data", "relative_clause")))
    return facts


def _decide(hit, pattern, domains, required):
    if not hit["accepted"]:
        return
    if pattern.conflicts.intersection(domains):
        set_grade(hit, Grade.OTHER_ROLE, "incompatible_object_context")
    elif required is None:
        set_grade(hit, Grade.UNCERTAIN, "unspecified_object_context")
    elif pattern.kind == "product":
        set_grade(hit, Grade.SUPPORTED, "object_context")


def _match(sentence, field, pos, pattern, *, name=None):
    product = pattern.kind == "product"
    start, end = _context(sentence, pos) if any(pattern.alternatives) else (pos, pos + 1)
    if name:
        end = pos + len(name[0])
    action = sentence.bind(start, end, allowed=pattern.actions)
    if action is None and not (product and field == "desired_product" and start == sentence.starts[start]):
        return None
    wrong_action = action and action.key not in pattern.actions
    if wrong_action and not product:
        return None
    facts = [(end - 1, pattern.group, name[1])] if name else _evidence(sentence, start, end, action)
    domains = {key for _, key, _ in facts}
    required = next((keys for keys in pattern.alternatives if keys <= domains), None)
    if required is None and (pattern.code != SOFTWARE or wrong_action):
        return None
    relevant = {pattern.group} | pattern.conflicts.intersection(domains) | (required or set())
    clues = [(i, key, src) for i, key, src in facts if key in relevant]
    end = max(i for i, _, _ in clues) + 1
    first = min(start, clues[0][0], action.position if action else start)
    last = max(end, action.position + 1 if action else end)
    span = (start, end) if product else (first, last)
    match = (pattern.code, pattern.phrase, *span, False)
    hit = sentence.assess(sentence.words, sentence.starts, match, field, pattern.kind, action=action)
    label = " ".join(sentence.words[pos:end]) if name else sentence.words[pos]
    hit.update(object_group=pattern.group, object_word=label,
               concepts=[(label if name else sentence.words[i], key, src) for i, key, src in clues],
               matched_text=" ".join(sentence.words[first:last]))
    _decide(hit, pattern, domains, required)
    if hit["accepted"] and (wrong_action or "ignored_action" in hit):
        set_grade(hit, Grade.OTHER_ROLE, "operation_without_creation")
    if hit["accepted"] and not action and name and len(name[0]) == 1:
        # Одиночный синоним в перечне может быть инструментом или ресурсом заказчика.
        set_grade(hit, Grade.UNCERTAIN, "unbound_synonym")
    return first, pattern.kind, pattern.code, hit


def _names(sentence, field, named_products, patterns):
    """Приоритет у явного продукта, затем у наиболее полного синонима из RuWordNet."""
    lemmas = tuple(t.lemma for t in sentence.tokens)
    names = sentence.analyzer.resources.names
    for pos, lemma in enumerate(lemmas):
        for words, group, source in names.get(lemma, ()):
            end = pos + len(words)
            if lemmas[pos:end] != words or sentence.starts[pos] != sentence.starts[end - 1]:
                continue
            if not named_products.isdisjoint(range(pos, end)):
                continue
            pattern, = patterns[group]
            if result := _match(sentence, field, pos, pattern, name=(words, source)):
                named_products.update(range(pos, end))
                yield result


def contextual_matches(sentence, field, named_products, activities):
    _, patterns = _patterns()
    yield from _names(sentence, field, named_products, patterns)
    for pos, token in enumerate(sentence.tokens):
        if token.pos != "NOUN":
            continue
        for group in sorted(_concepts(sentence, pos).keys() & patterns.keys()):
            for pattern in patterns[group]:
                if pattern.kind == "product" and pos in named_products:
                    continue
                if pattern.kind == "activity" and any(c == pattern.code and a <= pos < b for c, a, b in activities):
                    continue
                if result := _match(sentence, field, pos, pattern):
                    yield result
