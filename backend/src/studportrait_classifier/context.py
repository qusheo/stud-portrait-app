"""Разметка локального контекста. Отказ по одной фразе не отменяет другую задачу."""
import re

from .lexicon import (
    CONTEXT_MARKERS, CONTEXT_WINDOW, CONTEXT_FOLLOWING_WINDOW,
    DIGITAL_OPERATIONS, EXISTING_MODIFIER_WINDOW, RESPONSIBILITY_WINDOW, GENERIC_ORGANIZATION_PHRASES,
    EXTERNAL_AGENTS, EXTERNAL_SUBJECTS, OUTPUT_PLANS, PURPOSE_LINKS, SECTION_LABELS,
    OBJECT_NOUNS, PHRASE_MODIFIERS, SOURCE_ASSET_PHRASES, SUBSEQUENT_USE_MARKERS, WORK_MEDIA,
)

# Формы «готовят» и «готовить» обозначают работу, в отличие от «готовый сайт».
READY_ATTRIBUTE = re.compile(r"готов(?:а|о|ы|ый|ое|ая|ые|ого|ой|ому|ую|ым|ом|ых|ыми)?")
SPECIFICATION = re.compile(r"\b(?:(?:визуальн|кликабельн)\w* прототип|техническ\w* задани\w*|тз на|обуч\w* работ\w* с|работ\w* с)\b")
EXPLAINED_ACTION = re.compile(
    r"\b(?:урок|заняти|видео|ролик|мастер класс|презентаци|памятк|сценари|инструкци|стать[яиюе])\w*"
    r"(?: \w+){0,4} (?:о том |про то )?как\b"
)
ALTERNATIVES = frozenset({"или", "либо"})
COORDINATORS = ALTERNATIVES | {"и"}
CLAUSE_LINKS = COORDINATORS | {"а", "но"}
NON_CREATION_PREFIXES = ("подготовительн", "разработчик", "создател")
OTHER_DIGITAL_OPERATION = tuple(prefix for group in DIGITAL_OPERATIONS.values() for prefix in group)
LEARNED_ACTION = re.compile(r"\b(?:научить|обучить|учить|научат|обучат|научатся|обучение)\b(?: \w+){0,3}$")
SHARED_OUTPUT_ACTIONS = ("запуст", "внедр", "опубликов", "апробир", "сда", "переда", "протестир", "реализ")
_SECTIONS = {label: section for section, labels in SECTION_LABELS.items() for label in labels}
_HEADING = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, _SECTIONS)) + r")\s*:", re.I)


def sections(field, text):
    """В описании карточки могут быть собственные явно подписанные поля."""
    start = 0
    if field == "description":
        for heading in _HEADING.finditer(text):
            yield field, text[start:heading.start()]
            field = _SECTIONS[heading[1].casefold()]
            start = heading.end()
    yield field, text[start:]


# Перечни тем и функций описывают содержание одного результата. Указание на
# исполнителя или отдельную задачу возвращает разбор к обычным правилам.
_SUBJECT_LIST = re.compile(
    r"\b(?:(?:материал\w*|презентаци\w*|урок\w*|заняти\w*|курс\w*|памятк\w*) "
    r"(?:\w+ ){0,3}(?:охватыва\w*|освеща\w*|раскрыва\w*)|темы (?:курса|занятия|урока|лекции))\s*:", re.I
)
_FEATURE_LIST = re.compile(r"\b(?:функци[ия]|возможности|функционал) (?:сайта|платформы|бота|сервиса|приложения)\s*:", re.I)
_DIGITAL_HEADER = re.compile(r"\b(?:приложени\w*|сайт\w*|платформ\w*|бот\w*|сервис\w*|интерфейс\w*)\b.*:\s*$", re.I)
_TASK_INTRO = re.compile(r"^(?:студент\w*|команд\w*|обучающ\w*|необходимо|требуется|предстоит|задачи|результат)\b", re.I)


_FUNCTION_HEADING = re.compile(
    r"(?:(?:что (?:умеет|позволяет|делает)|как работает) (?:сайт|платформа|бот|сервис|приложение)|"
    r"(?:функции|возможности|функционал) (?:сайта|платформы|бота|сервиса|приложения))\s*:?$", re.I,
)
_LABELED_FEATURE = re.compile(r"^[-–—•\s]*(?:\w+[-/ ]+){0,5}\w+\s*:\s*\S")
_NEW_ASSIGNMENT = re.compile(r"^(?:отдельно|подготовить|создать|разработать|провести|задание|итог|продукт)\b", re.I)


def work_sections(text, boundary, *, outcomes=False):
    """Удерживаем назначение списка до новой задачи или конца однородных пунктов."""
    scope = None
    feature_list = False
    digital_header = False
    start = 0
    for delimiter in boundary.finditer(text + "."):
        sentence = text[start:delimiter.start()].strip()
        start = delimiter.end()
        if _TASK_INTRO.search(sentence) or (feature_list and _NEW_ASSIGNMENT.search(sentence)):
            scope, feature_list = None, False
        if outcomes and _FUNCTION_HEADING.fullmatch(sentence):
            scope, feature_list = "automated_function", True
        elif feature_list and _LABELED_FEATURE.match(sentence):
            scope = "automated_function"
        elif feature_list and sentence and not scope:
            feature_list = False
        if _SUBJECT_LIST.search(sentence):
            scope = "subject_of_lesson"
        elif _FEATURE_LIST.search(sentence) or (
            digital_header and sentence.casefold().startswith("для ") and sentence.endswith(":")
        ):
            scope = "automated_function"
        if sentence:
            yield sentence, scope
        if _DIGITAL_HEADER.search(sentence):
            digital_header = True
        paragraph_end = "\n\n" in delimiter[0]
        if paragraph_end:
            feature_list = False
        if paragraph_end or any(c in delimiter[0] for c in ".!?"):
            scope = None
            if paragraph_end or _TASK_INTRO.search(sentence):
                digital_header = False


def adjective_like(token: str) -> bool:
    """Recognize bounded modifiers; this is not a morphological POS tagger."""
    if token in OBJECT_NOUNS:
        return False
    return token in PHRASE_MODIFIERS or token.endswith(("ого", "его", "щей", "шей", "ему", "ому", "ых", "их", "ыми", "ими", "ый", "ий", "ой", "ую", "ая", "ое", "ые", "яя", "ее"))


def _marker(word, group):
    if group == "creation" and word.startswith(NON_CREATION_PREFIXES):
        return False
    return word.startswith(CONTEXT_MARKERS[group])


def shared_output_action(words, pos):
    """Два действия с одним объектом, например «создать и наполнить сайт»."""
    return (pos >= 2 and words[pos - 1] == "и" and _marker(words[pos - 2], "creation")
            and words[pos].startswith(SHARED_OUTPUT_ACTIONS + OTHER_DIGITAL_OPERATION))


def _new_task(words, pos, *, work=True):
    """Отличаем «и провести опрос» от «для занятий и проведения опроса»."""
    word = words[pos]
    if not work and word in ALTERNATIVES:
        return False  # Сохраняем разбиение, на котором обучена тематическая модель.
    if word not in COORDINATORS or pos + 1 == len(words):
        return word in {"а", "но", "затем"}
    following = words[pos + 1]
    if any(w in SUBSEQUENT_USE_MARKERS or w == "чтобы" for w in words[max(0, pos - CONTEXT_WINDOW):pos]):
        return False  # «позволит пользователям подать заявку и провести опрос»
    if work and shared_output_action(words, pos + 1):
        return False
    if work and following.endswith(("ют", "ут", "ят", "ат")):
        # «Чат» и «плакат» тоже оканчиваются на «ат».
        return any(_marker(following, group) for group in ("creation", "action", "reuse", "study"))
    return (following.endswith(("ть", "ти", "ют", "ут", "ят", "ат"))
            or following in {"проведение", "создание", "организация", "разработка", "подготовка"})


def purpose_start(words, start, clause_start=0, *, work=False):
    """Найти начало назначения результата в пределах текущей части предложения."""
    left = max(clause_start, start - CONTEXT_WINDOW)
    for pos in range(start - 1, left - 1, -1):
        if _new_task(words, pos, work=work):
            break
        if words[pos] not in PURPOSE_LINKS and words[pos] not in SUBSEQUENT_USE_MARKERS:
            continue
        if words[pos] == "по" and pos and words[pos - 1].startswith("проект"):
            continue  # «проект по созданию сайта»
        for head in range(pos - 1, max(-1, pos - CONTEXT_WINDOW - 1), -1):
            if _new_task(words, head, work=work):
                break
            if _marker(words[head], "medium") or (work and words[head].startswith(WORK_MEDIA)):
                return pos + 1
    return None


def _planned_object(before, code):
    """Сценарий фильма, макет бота и техническое задание не подтверждают реализацию."""
    if code not in OUTPUT_PLANS:
        return False
    for word in reversed(before):
        if word in CLAUSE_LINKS or _marker(word, "creation"):
            break
        if word.startswith(OUTPUT_PLANS[code]):
            return True
    prefix = " ".join(before)
    return code == "software_development" and bool(SPECIFICATION.search(prefix))


def _object_context(words, start, end, code, phrase):
    before = words[max(0, start - CONTEXT_FOLLOWING_WINDOW):start]
    if "невозможным" in before or "невозможен" in before:
        return "organizational_context", "unavailable_action"
    if code == "software_development":
        if any(w.startswith("прототип") for w in before) and "figma" in words[end:end + 4]:
            return "topic_context", "object_of_specification"
        if phrase == "написание кода" and any(w in {"станция", "упражнение"} for w in before):
            return "topic_context", "exercise_for_participants"
        if words[end - 1].startswith("приложени") and end < len(words) and (
            words[end] == "к" or words[end].isdigit()
        ):
            return "ambiguous", "document_appendix"
        if phrase in {"разработка раздела", "создание раздела"} and not any(
            word.startswith(("сайт", "портал", "веб")) for word in words[end:end + CONTEXT_WINDOW]
        ):
            return "ambiguous", "unspecified_section"
        if before and before[-1] in {"из", "в", "на", "через", "использования", "помощью", "поддержку"}:
            return "reused_asset", "existing_channel"
        if words[end:end + 1] == ["бренда"] or before[-1:] == ["бренд"]:
            return "ambiguous", "brand_platform"
        if phrase == "цифровой продукт" and not any(
            word.startswith(("протестир", "работающ", "функционир", "программн")) for word in words
        ):
            return "ambiguous", "unspecified_digital_output"
    if code == "graphic_design" and any(
        word.startswith(("предоставлен", "согласн", "соответству")) for word in words[max(0, start - 3):start]
    ):
        return "reused_asset", "provided_design"
    return None


def _governing_role(before):
    """Use the nearest governing action, without crossing a new purpose clause."""
    for pos in range(len(before) - 1, -1, -1):
        word = before[pos]
        if word == "для":
            break
        if _marker(word, "reuse"):
            return "reused_asset", "existing_object"
        if _marker(word, "study") or word in {"о", "об", "про", "аудит", "аудита"}:
            return "topic_context", "subject_of_learning_or_information"
        if _marker(word, "creation") or _marker(word, "action"):
            # «изучить разработку сайта»: зависимый объект наследует роль действия.
            if pos and (_marker(before[pos - 1], "study") or before[pos - 1] in {"о", "об", "про"}):
                return "topic_context", "subject_of_learning_or_information"
            break
    return None


def _external_action(words, start, end, before):
    """«Сотрудники фонда проводят опрос» и «проведение занятий педагогом»."""
    if any(w.startswith(("студент", "обучающ", "команд")) for w in before):
        return False
    if end < len(words) and words[end] in EXTERNAL_AGENTS:
        return True
    if not any(w in EXTERNAL_SUBJECTS for w in before):
        return False
    return words[start].endswith(("ет", "ют", "ит", "ат", "ят", "ут")) or (
        "будет" in before or "будут" in before
    )


def _external_asset(words, start, end, code):
    if code != "video_production":
        return False
    if any(_marker(word, "creation") for word in words[max(0, start - 3):start]):
        return False
    nearby = " ".join(words[max(0, start - 3):end + CONTEXT_WINDOW])
    return any(phrase in nearby for phrase in SOURCE_ASSET_PHRASES)


def _learning_outcome(words, start):
    before = words[:start]
    if before and before[0].startswith(("навык", "компетенц")):
        return True
    return (any(word.startswith("компетенц") for word in before)
            and any(word.startswith(("формир", "развит", "развив")) for word in before))


def task_start(words, start):
    left = max(0, start - CONTEXT_WINDOW)
    for pos in range(start - 1, left - 1, -1):
        if _new_task(words, pos):
            return pos + 1
    return left


def _organization_context(words, start, end, code, phrase, before, local, field):
    if any(_marker(word, "history") for word in before):
        return "organizational_context", "organization_background"
    if phrase in {"организация квеста", "проведение конкурса", "организация конкурса"}:
        if any(w.startswith(("обучающ", "образовательн", "просветительск")) for w in words[start:end]):
            return "organizational_context", "instruction_not_event_management"
        if "как" in before or "для" in before:
            return "topic_context", "example_or_handoff"
        if field == "description" and not words[start].endswith(("ть", "ти")) and not any(
            _marker(word, "responsibility") for word in local
        ):
            return "organizational_context", "unassigned_event"
    if phrase not in GENERIC_ORGANIZATION_PHRASES:
        return None
    if (words[start] == "организацией" or "от" in before
            or any(word.startswith(("эффективност", "подспорь", "деятельност")) for word in before)):
        return "organizational_context", "organization_background"
    teaching_event = any(word.startswith(("просветительск", "учебн", "образовательн")) for word in words[start:end])
    if "в" in words[end:end + 2] and any(word.startswith("школ") for word in words[end:end + 3]):
        teaching_event |= any(word.startswith("интерактивн") for word in words[start:end])
    if teaching_event and not any(word.startswith(("организац", "организов")) for word in local):
        return "organizational_context", "instruction_not_event_management"
    responsibility = any(_marker(word, "responsibility") for word in local + words[end:end + RESPONSIBILITY_WINDOW])
    concrete_event = code == "event_organization" and end - start > len(phrase.split())
    if not responsibility and not concrete_event:
        return "organizational_context", "generic_project_stage"
    return None


def evidence_role(words, start, end, *, field, kind, code, phrase, clause_start=0):
    """Return role and reason before field weights are aggregated."""
    left = task_start(words, start)
    before = words[max(clause_start, left):start]
    local = words[left:end]
    if field in {"target_audience", "problem_statement"}:
        return "topic_context", "background_field"
    if _learning_outcome(words, start):
        return "organizational_context", "learning_outcome_not_task"
    if kind != "interest" and code != "teaching" and LEARNED_ACTION.search(" ".join(before)):
        return "topic_context", "subject_of_lesson"
    if (EXPLAINED_ACTION.search(" ".join(words[left:start]))
            or purpose_start(words, start, clause_start, work=kind != "interest") is not None):
        return "topic_context", "purpose_of_output"
    if (before and before[-1].startswith(("модул", "платформ", "сервис", "систем", "алгоритм"))
            and code not in {"software_development", "programming"}):
        return "topic_context", "purpose_of_output"
    if kind != "interest" and _external_action(words, start, end, before):
        return "organizational_context", "external_actor"
    if code == "software_development" and words[start].startswith("прототип") and (
        (before and before[-1].startswith(("визуальн", "кликабельн"))) or "figma" in words[end:end + 4]
    ):
        return "topic_context", "object_of_specification"
    if _planned_object(words[left:start], code):
        return "topic_context", "object_of_specification"
    context = _object_context(words, start, end, code, phrase)
    if context:
        return context
    if any(word in SUBSEQUENT_USE_MARKERS or word.startswith("желающ") for word in words[left:start]) and not any(
        word.startswith(("студент", "обучающ")) for word in before
    ):
        return "organizational_context", "subsequent_use_of_output"
    if _external_asset(words, start, end, code):
        return "reused_asset", "referenced_external_asset"
    governing = _governing_role(words[left:start])
    if governing:
        return governing
    if code in {"event_organization", "project_management"}:
        organization = _organization_context(words, start, end, code, phrase, before, local, field)
        if organization:
            return organization
    # Создание после объекта проверяется через ближайшее действие в operations.py.
    for word in words[end:end + CONTEXT_FOLLOWING_WINDOW]:
        if word in CLAUSE_LINKS or word in PURPOSE_LINKS or words[end - 1] in PURPOSE_LINKS:
            break
        if _marker(word, "reuse"):
            return "reused_asset", "existing_object"
    # Product modifiers can occur inside the match or after the object.
    modifiers = words[max(0, start - EXISTING_MODIFIER_WINDOW):end + EXISTING_MODIFIER_WINDOW]
    created = any(_marker(word, "creation") for word in local)
    if kind == "product" and not created:
        # В длинном перечне на левой границе окна может остаться второй глагол пары.
        created = shared_output_action(words, left)
    existing = any(word.startswith("существующ") for word in modifiers)
    ready = any(READY_ATTRIBUTE.fullmatch(word) for word in modifiers)
    named_output = kind == "product" and field == "desired_product"
    if (existing or (ready and not named_output)) and not created:
        return "reused_asset", "existing_object"
    if kind == "product":
        if created:
            return "deliverable", "creation_of_object"
        if field in {"title", "desired_product"}:
            return "deliverable", "named_project_output"
        return "ambiguous", "object_without_creation"
    return "direct_task", "action_phrase"
