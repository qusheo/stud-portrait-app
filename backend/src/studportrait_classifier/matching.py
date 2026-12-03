"""Чистые функции сопоставления профиля проекта и интересов/специальности студента.

М–Ц–К не здесь: требования к ним поступают из редактируемого пресета формы.
"""
from __future__ import annotations

from .catalog import ALL_INTERESTS
from .specialties import specialty_activities


def interest_match(
    profile: dict,
    student_interests: list[str] | tuple[str, ...] | set[str] | None,
    *,
    mode: str = "recommendation",
) -> dict:
    """Оценивает совпадение интересов; mode=selection/recommendation.

    Режим selection сильнее учитывает интересы, связанные с реальными задачами.
    Неизвестные/незаполненные интересы возвращают score=None.
    """
    if mode not in ("selection", "recommendation"):
        raise ValueError("mode должен быть selection или recommendation")
    if not student_interests:
        return {"score": None, "matches": [], "reason": "student_interests_missing"}
    selected = set(student_interests) & ALL_INTERESTS
    if not selected:
        return {"score": None, "matches": [], "reason": "no_known_interest_codes"}

    topic = profile.get("interests") or {}
    tasks = profile.get("task_interests") or {}
    if not topic and not tasks:
        return {"score": None, "matches": [], "reason": "project_topics_not_detected"}
    topic_score = max((topic.get(code, 0) for code in selected), default=0)
    task_score = max((tasks.get(code, 0) for code in selected), default=0)

    if not tasks:
        value = topic_score
    elif mode == "selection":
        value = .45 * topic_score + .55 * task_score
    else:
        value = .80 * topic_score + .20 * task_score

    matched = [
        {"interest": code, "topic": topic.get(code, 0), "task": tasks.get(code, 0)}
        for code in selected if topic.get(code, 0) or tasks.get(code, 0)
    ]
    matched.sort(key=lambda x: (x["task"], x["topic"]), reverse=True)
    return {"score": round(value, 3), "matches": matched, "reason": None}


def specialty_match(profile: dict, student_specialty: str | None) -> dict:
    """Сопоставление задачи и вероятной подготовки по специальности, не оценка реальных навыков."""
    possible = specialty_activities(student_specialty)
    if possible is None:
        return {"score": None, "matches": [], "reason": "unknown_specialty"}
    activities = profile.get("activities") or {}
    if not activities:
        return {"score": None, "matches": [], "reason": "project_activities_not_detected"}
    matched = [
        {"activity": a, "project": activities[a], "specialty": prepared, "fit": round(activities[a] * prepared, 3)}
        for a, prepared in possible.items() if a in activities
    ]
    matched.sort(key=lambda x: x["fit"], reverse=True)
    return {"score": matched[0]["fit"] if matched else 0.0, "matches": matched, "reason": None}
