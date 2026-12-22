"""Сравнение правил по размеченным фрагментам. Разбор действий общий с приложением."""
from collections import defaultdict

import numpy as np

from studportrait_classifier import core
from studportrait_classifier.activity import Grade, MAX_GRADE, MIN_ACTION_GRADE
from studportrait_classifier.lexicon import ACTIVITY_INTERESTS
from .corpus import CODES, LABEL_CODES, fragments

ABSENT = -MAX_GRADE - 1  # Служебное значение матрицы. В профиль и шкалу не входит.
INDEX = {pair: j for j, pair in enumerate(CODES)}
TOPIC = "interests"
ACTION = "activities"


def action_grades(rows, **options):
    """Максимальные классы на целых полях, включая отсеянных кандидатов."""
    columns = {code: j for j, code in enumerate(LABEL_CODES[ACTION])}
    result = np.full((len(rows), len(columns)), ABSENT, dtype=np.int8)
    for i, row in enumerate(rows):
        for kind, _, hit in core._text_decisions(row["project"], False, None, **options):
            if kind != "interest":
                j = columns[hit["activity"]]
                result[i, j] = max(result[i, j], hit["signal_class"])
    return result


def _topic_grade(hit):
    """Только для сравнения порядковых методов. В приложении сохраняется оценка модели."""
    if hit["accepted"]:
        return round(hit["final_strength"] * MAX_GRADE)
    return Grade.EXCLUDED if hit["reason"] == "negated" else Grade.OTHER_ROLE


def ordinal(project, *, context=True, merge=True, linked=True, language=core.DEFAULT_LANGUAGE):
    """Максимум по свидетельствам. Повторы проверяются отдельным экспериментом."""
    chunks = list(fragments(project))
    by_fragment = np.full((len(chunks), len(CODES)), ABSENT, dtype=np.int8)
    unique = defaultdict(set)
    decisions = core._text_decisions(project, True, None, parts=chunks, contextual=context, merge=merge,
                                     linked=linked, language=language)
    for kind, code, hit in decisions:
        pos = hit["position"]
        if kind == "interest":
            col = INDEX[TOPIC, code]
            grade = _topic_grade(hit)
        else:
            action = hit["activity"]
            col = INDEX[ACTION, action]
            grade = hit["signal_class"]
            if grade >= MIN_ACTION_GRADE:
                for topic in ACTIVITY_INTERESTS[action]:
                    j = INDEX[TOPIC, topic]
                    by_fragment[pos, j] = max(by_fragment[pos, j], grade - 1)
        by_fragment[pos, col] = max(by_fragment[pos, col], grade)
        if grade >= MIN_ACTION_GRADE:
            unique[col].add(core.tokens(hit["context"]))

    strongest = by_fragment.max(axis=0, initial=ABSENT)
    corroborated = strongest.copy()
    for col, distinct in unique.items():
        if len(distinct) >= 2:
            corroborated[col] = min(MAX_GRADE, strongest[col] + 1)
    return strongest, corroborated, by_fragment
