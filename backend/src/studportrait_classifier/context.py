"""Local, deterministic evidence roles; no document-wide exclusions."""
from .lexicon import (
    CONTEXT_MARKERS, CONTEXT_WINDOW, CONTEXT_FOLLOWING_WINDOW,
    EXISTING_MODIFIER_WINDOW, RESPONSIBILITY_WINDOW, GENERIC_ORGANIZATION_PHRASES,
)


def _marker(word, group):
    return word.startswith(CONTEXT_MARKERS[group])


def evidence_role(raw, start, end, *, field, kind, code, phrase):
    """Return role and reason before field weights are aggregated."""
    words = [word.casefold().replace("ё", "е") for word in raw]
    before = words[max(0, start - CONTEXT_WINDOW):start]
    local = words[max(0, start - CONTEXT_WINDOW):end]
    if field in {"target_audience", "problem_statement"}:
        return "topic_context", "background_field"
    # The nearest governing marker wins: reuse of one object cannot veto creation of another.
    for word in reversed(before):
        if _marker(word, "reuse"):
            return "reused_asset", "existing_object"
        if _marker(word, "study") or word in {"о", "об", "про"}:
            return "topic_context", "subject_of_learning_or_information"
        if _marker(word, "creation") or _marker(word, "action"):
            break
    # Inverted predicates: «логотип партнёра разместить», «видеоролик использовать».
    for word in words[end:end + CONTEXT_FOLLOWING_WINDOW]:
        if word in {"и", "а", "но"}:
            break
        if _marker(word, "reuse"):
            return "reused_asset", "existing_object"
        if _marker(word, "creation"):
            return "deliverable", "creation_of_object"
    # Product modifiers can occur inside the match or after the object.
    modifiers = words[max(0, start - EXISTING_MODIFIER_WINDOW):end + EXISTING_MODIFIER_WINDOW]
    if any(_marker(word, "existing") for word in modifiers):
        return "reused_asset", "existing_object"
    if code in {"event_organization", "project_management"}:
        if phrase in GENERIC_ORGANIZATION_PHRASES:
            responsibility = any(
                _marker(word, "responsibility") for word in local + words[end:end + RESPONSIBILITY_WINDOW]
            )
            # A modifier inside the matched event phrase names a concrete kind of event.
            concrete_event = code == "event_organization" and end - start > len(phrase.split())
            if not responsibility and not concrete_event:
                return "organizational_context", "generic_project_stage"
        if "для" in before and any(_marker(word, "material") for word in before):
            return "organizational_context", "purpose_of_materials"
        if any(_marker(word, "history") for word in before):
            return "organizational_context", "organization_background"
    if kind == "product":
        if any(_marker(word, "creation") for word in local):
            return "deliverable", "creation_of_object"
        if field in {"title", "desired_product"}:
            return "deliverable", "named_project_output"
        return "ambiguous", "object_without_creation"
    return "direct_task", "action_phrase"
