"""Варианты для сравнения конструкций с синтаксической привязкой и без неё."""
from studportrait_classifier.activity import Grade, set_grade
from studportrait_classifier.context import adjective_like
from studportrait_classifier.lexicon import ACTION_WINDOW, DEPENDENT_ACTION_ENDINGS, MAX_PHRASE_MODIFIERS
from studportrait_classifier.modality import BOUNDARY, COLLECTION, EXTERNAL, LINKS, PREPOSITIONS, TEAM, cue
from studportrait_classifier.operations import nearest_action

SYNTAX = {"local_syntax", "patterns_syntax"}
BRIDGES = {"bridges", "patterns", "patterns_syntax"}
CONTEXT = {"scope", "patterns", "patterns_syntax"}
LOCAL = SYNTAX | BRIDGES | CONTEXT
LEXICAL = LOCAL - SYNTAX
VARIANTS = ("rules", "combined_no_srl", "local_syntax", "bridges", "scope", "patterns", "patterns_syntax")

def _bridge(gap):
    """Одно количественное слово и ограниченное число определений, без произвольных существительных."""
    collections = modifiers = 0
    for word in gap:
        if word in LINKS or word in {"менее", "более"}:
            continue
        if word.isdigit() or COLLECTION.fullmatch(word):
            collections += 1
        elif adjective_like(word):
            modifiers += 1
        else:
            return False
    return collections <= 1 and modifiers <= MAX_PHRASE_MODIFIERS


def bind(links, method, words, starts, actions, start, end):
    """Сначала действующее правило. Уточнения разрешены только внутри одной конструкции."""
    local = nearest_action(words, starts, actions, start, end)
    if local or method == "scope" or (start and words[start - 1] in PREPOSITIONS):
        return local
    syntax = {p for obj in range(start, end) for p in links.objects.get(obj, ())} if links else set()
    candidates = []
    for anchor, direction in ((start, -1), (end - 1, 1)):
        for distance in range(1, ACTION_WINDOW + 1):
            p = anchor + distance * direction
            if not 0 <= p < len(words) or starts[p] != starts[anchor]:
                break
            if words[p] in BOUNDARY or words[p] in PREPOSITIONS:
                break
            if not actions[p]:
                continue
            if direction > 0 and words[p].endswith(DEPENDENT_ACTION_ENDINGS):
                break
            gap = words[min(p, anchor) + 1:max(p, anchor)]
            if (method in BRIDGES and _bridge(gap)) or (method in SYNTAX and p in syntax):
                candidates.append((distance, p))
            break  # Нельзя перескочить через другую операцию к более удобному глаголу.
    return actions[min(candidates)[1]] if candidates else None


def assess(original, links, method, counts, words, starts, match, field, kind, **kwargs):
    action = kwargs.get("action")
    if method in CONTEXT and action:
        pos = action.position
        if pos >= 2 and starts[pos] <= pos - 2 and words[pos - 2:pos] == ["нельзя", "не"]:
            # Сохраняем позиции и повторно применяем все обычные ограничения, включая роль объекта.
            words = words[:pos - 2] + ["обязательно", "нужно"] + words[pos:]
            counts["double_negative"] += 1
    result = original(words, starts, match, field, kind, **kwargs)
    if not result["accepted"]:
        return result
    if action and links and method in SYNTAX:
        actors = {words[i] for i in links.actors.get(action.position, ()) if starts[i] == starts[action.position]}
        if actors & EXTERNAL and not actors & TEAM:
            counts["syntax_external_actor"] += 1
            set_grade(result, Grade.OTHER_ROLE, "external_actor")
            return result
    if method in CONTEXT and (signal := cue(words, starts, match, action)):
        grade, reason = signal
        counts[reason] += 1
        if grade != result["signal_class"]:
            set_grade(result, grade, reason)
    return result
