"""Связь объекта с ближайшим действием в обе стороны от словарного совпадения."""
from functools import lru_cache
import re
from typing import NamedTuple

from .context import adjective_like
from .lexicon import (
    ACTION_BACKGROUND_WINDOW, ACTION_LINK_WORDS, ACTION_PERSON_PREFIXES, ACTION_WINDOW, ACTION_WORDS,
    DEPENDENT_ACTION_ENDINGS, EXTERNAL_AGENTS, EXTERNAL_SUBJECTS,
    MAX_PHRASE_MODIFIERS, READY_FORMS,
)


BACKGROUND = re.compile(r"\b(?:приходится|вынужден\w*|сталкива\w* с необходимостью|остается .{0,55}с необходимостью)\b")


class Action(NamedTuple):
    position: int
    role: str
    key: str


@lru_cache(maxsize=1)
def action_index(stem):
    """Те же основы, что и у словаря пар. Тематический словарь не меняется."""
    index = {}
    for role, families in ACTION_WORDS.items():
        for family in families:
            key = stem(family[0])
            for form in family:
                token = stem(form)
                if token in index and index[token] != (role, key):
                    raise ValueError(f"Действие {form} относится сразу к двум семействам")
                index[token] = (role, key)
    return index


def sentence_actions(words, stems, stem):
    index = action_index(stem)
    actions = [None] * len(words)
    for pos, (word, token) in enumerate(zip(words, stems)):
        if token not in index or word in READY_FORMS or adjective_like(word) or word.startswith(ACTION_PERSON_PREFIXES):
            continue
        actions[pos] = Action(pos, *index[token])
    return actions


def _scan(words, starts, actions, anchor, direction, connectors=()):
    modifiers = 0
    clause = starts[anchor]
    for distance in range(1, ACTION_WINDOW + 1):
        pos = anchor + distance * direction
        if not 0 <= pos < len(words):
            break
        word = words[pos]
        if starts[pos] != clause:
            break
        if actions[pos]:
            if direction > 0 and word.endswith(DEPENDENT_ACTION_ENDINGS):
                break  # «Регламент проведения занятий», «материалы разработки».
            return actions[pos]
        if word in ACTION_LINK_WORDS or pos in connectors:
            continue
        if adjective_like(word) and modifiers < MAX_PHRASE_MODIFIERS:
            modifiers += 1
            continue
        break
    return None


def _after_modifier(words, starts, actions, end):
    """В «сайт, созданный ранее, нужно наполнить» пропускаем короткое определение."""
    if end == len(words) or starts[end] != end or not adjective_like(words[end]):
        return None
    for pos in range(end + 1, min(len(words), end + MAX_PHRASE_MODIFIERS + 1)):
        if starts[pos] == pos:
            action = _scan(words, starts, actions, pos, 1) if words[pos] in ACTION_LINK_WORDS else actions[pos]
            return action if action and action.position - end < ACTION_WINDOW else None
        if words[pos] not in {"ранее", "уже"} | EXTERNAL_AGENTS and not adjective_like(words[pos]):
            break
    return None


def nearest_action(words, starts, actions, start, end, *, connectors=()):
    """При равном расстоянии выбираем обычный порядок «глагол + объект»."""
    if start and words[start - 1] in {"на", "в", "через", "из", "для", "по", "о", "об", "к"}:
        return None
    left = _scan(words, starts, actions, start, -1, connectors)
    right = _scan(words, starts, actions, end - 1, 1, connectors) or _after_modifier(words, starts, actions, end)
    if left and right:
        return left if start - left.position <= right.position - end + 1 else right
    return left or right


def action_exclusion(words, starts, action):
    """Отрицание между объектом и глаголом, внешний исполнитель или уже готовый результат."""
    pos = action.position
    left = words[max(starts[pos], pos - ACTION_WINDOW):pos]
    after = words[pos + 1] if pos + 1 < len(words) and starts[pos + 1] == starts[pos] else ""
    for word in reversed(left):
        if word in {"не", "нельзя", "запрещено", "вместо"}:
            return "negated"
        if word not in ACTION_LINK_WORDS and not adjective_like(word):
            break
    context = words[max(0, pos - ACTION_BACKGROUND_WINDOW):pos]
    if BACKGROUND.search(" ".join(context)) and not any(w.startswith(("студент", "команд", "обучающ")) for w in context):
        return "external_actor"
    if "уже" in left[-2:] or "ранее" in left[-2:] or after == "ранее":
        return "completed_action"
    if after in EXTERNAL_AGENTS:
        return "external_actor"
    if words[pos].endswith(("ет", "ют", "ит", "ят", "ут", "ат", "ал", "или", "али")):
        if after in EXTERNAL_SUBJECTS or any(w in EXTERNAL_SUBJECTS for w in left[-2:]):
            return "external_actor"
    return None
