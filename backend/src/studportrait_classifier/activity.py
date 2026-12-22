"""Порядковая оценка словарного свидетельства о работе исполнителя."""
from enum import IntEnum
import re

from .context import (
    CLAUSE_LINKS, COORDINATORS, NON_CREATION_PREFIXES, OTHER_DIGITAL_OPERATION, SHARED_OUTPUT_ACTIONS,
    adjective_like, evidence_role, shared_output_action, task_start,
)
from .lexicon import CONTEXT_MARKERS, DIGITAL_ACTIONS, DOCUMENT_PHRASES, PRODUCT_GROUPS, SOFTWARE_OBJECTS
from .operations import action_exclusion

SOFTWARE = "software_development"
TEACHING = "teaching"
CONTENT = "content_creation"
VIDEO = "video_production"
NON_TASK = {"target_audience", "problem_statement"}


class Grade(IntEnum):
    EXCLUDED = -3
    OTHER_ROLE = -2
    AUXILIARY = -1
    NEUTRAL = 0
    UNCERTAIN = 1
    SUPPORTED = 2
    DIRECT = 3


MAX_GRADE = int(Grade.DIRECT)
MIN_ACTION_GRADE = int(Grade.SUPPORTED)
NEGATION_WINDOW = 7
ACTOR_WINDOW = 10
OPERATION_WINDOW = 5
EXISTING_OBJECT_ACTIONS = frozenset(DIGITAL_ACTIONS) | {"process"}
NEGATED_ACTION = ("дела", "будет", "включа") + CONTEXT_MARKERS["creation"] + CONTEXT_MARKERS["action"] + ("проводить",)
NEGATIVE_PREDICATES = (
    "включа", "предусмотр", "предусматр", "предсматр", "предполага", "требу", "планир", "вход", "нуж", "надо", "следует", "буд", "должн", "явля",
)
MODIFIERS = ("нов", "отдельн", "самостоятельн", "дополнительн", "собственн", "готов", "существующ")
CHANGE = ("доработ", "изменит", "изменени", "модифиц", "сдать")
SOFTWARE_REFERENCE = ("загруз", "установк", "установит", "протестир", "обсужд", "обзор", "проверк", "проверить", "тестирован", "демонстрац", "освоен", "воспольз", "применен")
RUN_ACTIVITY = ("провест", "провед", "организ", "сыграт", "играт", "проход", "участв")
OPTIONAL = re.compile(r"при возможности|по желанию|факультатив|при необходимости|желательно|может включать|по выбору")
LESSON_SUBJECT = re.compile(r"\b(?:урок|заняти|семинар|тренинг|мастер класс|воркшоп|лекци|курс)\w* (?:по|о|об|про|на тему)\b")
DELIVERY = re.compile(r"\b(?:провест|провед|проводи|обучить|препода|апроб|научить|обучать)")
SEPARATE = re.compile(r"отдельн|самостоятельн\w* (?:продукт|материал)|для распростран|для публикац|тираж|отчуждаем|"
                      r"для (?:других|повторного|дальнейшего) (?:учител|педагог|тренер|использования)|"
                      r"для (?:родител|заказчик|партнер|педагог|учител)|переда\w* (?:партнер|педагог|учител|тренер)")
LESSON_HANDOUTS = {
    "презентация", "интерактивная презентация", "раздаточные материалы", "раздатка", "раздаточные листы",
    "учебные материалы", "материалы",
}
LESSON_SUPPORT = re.compile(r"слайд|презентац|раздат|памятк|рекомендац|сценари|рабоч\w* лист|материал|конспект|программ\w* занят|методич")
LESSON_LINK = re.compile(r"\b(?:(?:к|для|в рамках) (?:эт\w+ |сво\w+ )?|сценари\w*(?: \w+){0,4} )"
                         r"(?:урок|заняти|курс|мастер класс|тренинг|лекци)|\b(?:для (?:него|нее|них)|к (?:нему|ней|ним))\b")
LESSON_HANDOFF = re.compile(r"(?:переда\w*|учител\w*|педагог\w*|материал\w*|слайд\w*) .*?\bдля$")
TEACHING_PURPOSE = re.compile(r"\b(?:путем|посредством) (?:создания|разработки)\b")
FILM_SCRIPT = re.compile(r"\bсценари\w* (?:фильм|видеоролик|ролик)")
AUTOMATED_ANALYSIS = re.compile(r"\b(?:автоматическ\w*|автоматизированн\w*|функци\w*)$")
FEEDBACK = {"сбор обратной связи", "получение обратной связи"}
FORMAL_METHOD = re.compile(r"\b(?:опрос|анкет|интервью|фокус групп|тестирован|исследован|выборк|респондент|шкал)")
TECHNICAL_DOCS = PRODUCT_GROUPS[CONTENT]["Техническая документация"]
DOCUMENT_OUTPUTS = DOCUMENT_PHRASES | set(PRODUCT_GROUPS["legal_work"]["Правовые документы"])
GENERAL_OUTPUTS = {"документы", "документация", "договор", "отчет", "регламент", "материалы", "рекомендации"}
GENERIC_DOCUMENTS = {"документы", "пакет документов", "комплект документов"}
STANDALONE_OUTPUTS = {
    "инструкция", "урок", "занятие", "курс", "лекция", "мастер класс", "видео", "квест", "викторина", "квиз", "подкаст", "смета",
    "телеграм канал", "telegram канал", "сообщество вконтакте", "группа вконтакте",
}
COLLECTION_HEADS = ("сери", "цикл", "набор", "комплект", "пакет", "прототип", "нескольк", "пару", "формат")
PASSIVE_VERBS = ("долж", "быть", "будет", "будут", "необходим", "планиру", "требуется", "следует", "предстоит")
QUALIFIED_OUTPUTS = GENERAL_OUTPUTS | STANDALONE_OUTPUTS | {"ролик", "опрос", "макет"}
OUTPUT_VERBS = CONTEXT_MARKERS["creation"] + ("сформир", "готовить", "выпуст", "оформля")
LIST_LINKS = COORDINATORS | {"также", "отдельно"}
NOUN_COMPLEMENTS = COORDINATORS | {"для", "о", "об", "к", "по", "на", "с"}
REUSED_DOCUMENT = re.compile(
    r"\b(?:провер|поиск|изуч|анализ|проанализир|сбор|собра|ознаком|предоставл|наличи|подач|загруз|получ|"
    r"переч|заполн|согласно|соответстви|копи|скан)\w*(?: \w+){0,2}$"
)
DOCUMENT_SUBJECT = re.compile(
    r"\b(?:памятк|инструкци|буклет|брошюр|рекомендаци|пособи)\w*(?: \w+){0,3} "
    r"(?:как|переч\w*|оформлен\w*|подач\w*|заполн\w*|получен\w*|работ\w* с)(?: \w+){0,2}$"
)
PHYSICAL_MATERIALS = ("строительн", "расходн", "сырьев", "горюч", "отделочн", "упаковочн", "вторичн")
PHYSICAL_ROLLERS = ("массажн", "коньк", "катани", "катать", "подшипник", "покрасочн", "принтер", "механизм")
METRIC_DEFINITION = re.compile(r"\b(?:критери|индикатор|методик|инструмент|шкал)\w*$")
REPORT_PART = re.compile(r"\b(?:отчет|записк|вывод)\w*\b")
SURVEY_SOURCE = re.compile(r"\b(?:анализ|проанализир|обработ|использ|изуч|исследова|сопостав|обобщ)\w*(?: \w+){0,2}$")
MEDIA_SCRIPT = {"сценарий фильма", "сценарий видеоролика", "сценарий ролика", "раскадровка"}
GAME_PRODUCTS = {
    *PRODUCT_GROUPS[TEACHING]["Настольная игра"], *PRODUCT_GROUPS[TEACHING]["Обучающая игра"],
    *PRODUCT_GROUPS["event_organization"]["Интерактивное мероприятие"],
}
LESSON_PRODUCTS = {*PRODUCT_GROUPS[TEACHING]["Курс"], *PRODUCT_GROUPS[TEACHING]["Занятие"]}
TEACHING_RESOURCES = {
    *PRODUCT_GROUPS[TEACHING]["Настольная игра"], *PRODUCT_GROUPS[TEACHING]["Обучающая игра"],
    "учебное пособие", "материалы для урока",
    "дидактический комплект", "учебно методический комплект", "сценарий занятия",
}


def _negated(words, start, end, clause_start):
    left = max(clause_start, start - NEGATION_WINDOW)
    before = words[left:start]
    for i in range(len(before) - 1, -1, -1):
        token = before[i]
        if token in {"а", "но", "затем"}:
            break
        if token not in {"не", "без", "исключается", "отсутствие"}:
            continue
        rest = before[i + 1:]
        if rest[:1] in (["только"], ["менее"], ["более"]):
            continue
        if not COORDINATORS.isdisjoint(rest) and words[start].endswith(("ть", "ти")):
            break
        if (rest and rest[0].startswith(NEGATED_ACTION) and not COORDINATORS.isdisjoint(rest)
                and left + i >= task_start(words, start)):
            return True
        if token == "не" and rest and rest[0].startswith(NEGATIVE_PREDICATES):
            return True
        if all(w.startswith(MODIFIERS + NEGATED_ACTION + CHANGE) or w == "веб" for w in rest):
            return True
    after = words[end:end + NEGATION_WINDOW]
    if after and after[0] in COORDINATORS and "не" in after:
        # «Создание сайта или мобильного приложения не предусмотрено».
        last = after.index("не")
        if last > 1 and not any(w.startswith(NEGATED_ACTION) or w.endswith(("ть", "ти")) for w in after[1:last]):
            after = after[last:]
    if after and after[0].startswith(NEGATED_ACTION) and after[1:2] == ["не"]:
        after = after[1:]
    if after[:1] == ["в"] and len(after) > 1 and after[1] in {"задачи", "проекте", "планах"}:
        after = after[2:]
    return bool(after and (after[0].startswith(("исключа", "отсутству", "необязательн"))
                           or (after[0] == "не" and len(after) > 1 and after[1].startswith(NEGATIVE_PREDICATES))))


def _direct_output(words, start, end):
    """Есть ли рядом действие именно над этим объектом, включая «сайт должен быть создан»."""
    for pos in range(start - 1, max(-1, start - OPERATION_WINDOW - 1), -1):
        word = words[pos]
        if word == "и" and pos == start - 1:
            break  # У соседних продуктов общий глагол проверяется по первому результату.
        if word.startswith(OUTPUT_VERBS + CHANGE) and not word.startswith(NON_CREATION_PREFIXES):
            return True
        if not (adjective_like(word) or word.isdigit() or word.startswith(COLLECTION_HEADS + SHARED_OUTPUT_ACTIONS) or word == "и"):
            break
    for word in words[end:end + OPERATION_WINDOW]:
        if word.startswith(OUTPUT_VERBS + CHANGE):
            return True
        if not word.startswith(PASSIVE_VERBS):
            break
    return False


def _digital_grade(words, start, end, phrase, reason, field, clause, direct):
    left = words[max(clause, start - OPERATION_WINDOW):start]
    if reason in {"document_appendix", "brand_platform", "unspecified_section"}:
        return Grade.OTHER_ROLE, reason
    if re.match(r"без (?:написания кода|программирования|разработки по)\b", " ".join(words[end:end + 5]).casefold()):
        return Grade.EXCLUDED, "negated"
    if phrase == "работа с готовой программой" or (phrase in SOFTWARE_OBJECTS and any(
            word.startswith(("готов", "существующ")) for word in left[-2:]) and reason != "creation_of_object"):
        return Grade.OTHER_ROLE, "existing_channel"
    for pos in range(start - 1, start - len(left) - 1, -1):
        word = words[pos]
        if shared_output_action(words, pos):
            if any(w.startswith(CONTEXT_MARKERS["existing"]) for w in words[pos + 1:start]):
                return Grade.OTHER_ROLE, "existing_channel"
            return Grade.DIRECT, "coordinated_creation"
        if direct and reason == "creation_of_object" and word.startswith("организаци") and "для" in words[max(clause, pos - 4):pos]:
            continue  # «Создать для общественной организации сайт».
        if word.startswith(OTHER_DIGITAL_OPERATION + SOFTWARE_REFERENCE + RUN_ACTIVITY):
            return Grade.OTHER_ROLE, "other_operation"
        if word in CLAUSE_LINKS or word.startswith(CONTEXT_MARKERS["creation"] + CHANGE):
            break
    if end < len(words) and words[end].startswith(("долж", "нужно", "следует", "предстоит")):
        if any(w.startswith(OTHER_DIGITAL_OPERATION + ("провер", "протестир", "установ", "использ", "загруж", "скача")) for w in words[end + 1:end + 4]):
            return Grade.OTHER_ROLE, "other_operation"
    following = [] if words[end - 1] == "для" else words[end:end + 1]
    if any(w.startswith(CONTEXT_MARKERS["reuse"]) for w in left[-3:] + following):
        return Grade.OTHER_ROLE, "existing_channel"
    if words[start].startswith(CHANGE) and reason in {"existing_object", "action_phrase"}:
        return Grade.DIRECT, "change_or_delivery"
    if phrase in {"реализация функционала", "реализовать функционал"}:
        return Grade.SUPPORTED, "implementation"
    if phrase in SOFTWARE_OBJECTS or phrase == "ПО":
        if left and left[-1] in {"на", "через", "в", "для", "из", "к", "по", "с"}:
            return Grade.NEUTRAL, "channel_only"
        named = field == "desired_product" and (start == 0 or (
            words[start] in SOFTWARE_OBJECTS and (start == clause or words[start - 1] in COORDINATORS)
        ))
        if not named and not (reason == "creation_of_object" and direct):
            return Grade.NEUTRAL, "object_only"
    if phrase == "цифровая платформа" and reason != "creation_of_object":
        return Grade.UNCERTAIN, "ambiguous_platform"
    return None


def _output_role(phrase, words, starts, start, end, before, reason, direct):
    """Ссылка на источник или часть другого документа не подтверждает самостоятельный результат."""
    if phrase in STANDALONE_OUTPUTS:
        if phrase == "курс" and any(w.startswith(("валют", "лечени", "реабилитаци")) for w in words[end:end + 2]):
            return Grade.OTHER_ROLE, "non_educational_course"
        # «Подготовить курс» даёт продукт, «провести курс» подтверждает только работу.
        if reason != "creation_of_object" or not direct:
            if start and words[start - 1].startswith(("провед", "провес", "проводи", "обучен")):
                return Grade.OTHER_ROLE, "delivery_not_creation"
            if start or end != len(words):
                return Grade.UNCERTAIN, "object_without_creation"
    if phrase in {"видеолекция", "видеоурок", "видео урок"} and before.startswith(("проведен", "просмотр", "показ")):
        return Grade.OTHER_ROLE, "show_existing_video"
    if phrase == "ролик" and any(w.startswith(PHYSICAL_ROLLERS) for w in words[max(0, start - 3):start]):
        return Grade.OTHER_ROLE, "physical_object"
    if phrase == "опрос":
        # У «опросить» и «опроса» общая основа. Поручение относится к действию.
        if words[start] not in {"опрос", "опросы"} or starts[start] != start:
            return Grade.NEUTRAL, "survey_mention"
    if phrase in DOCUMENT_OUTPUTS:
        if re.search(r"\bприложени\w* к$", before):
            return Grade.OTHER_ROLE, "document_as_source"
        prefix = " ".join(words[task_start(words, start):start])
        if REUSED_DOCUMENT.search(before) or DOCUMENT_SUBJECT.search(prefix):
            return Grade.OTHER_ROLE, "document_as_source"
    if phrase in GENERAL_OUTPUTS:
        # «Документ содержит…» и «материалы будут использоваться…» ссылаются на уже названный результат.
        leading = words[starts[start]:start]
        named = (not leading or all(word.startswith(MODIFIERS) or word.isdigit() for word in leading)) and (
            end == len(words) or starts[end] == end or words[end] in NOUN_COMPLEMENTS or phrase == "регламент"
        )
        directed = any(w.startswith(OUTPUT_VERBS) for w in words[max(0, start - 3):start])
        if not (named or directed or (direct and reason == "creation_of_object") or (start and words[start - 1] in LIST_LINKS)):
            return Grade.UNCERTAIN, "unspecified_output"
    return None


def _phrase_grade(phrase, reason, words, start, end, before):
    if phrase == "создание контента" and end < len(words) and words[end].startswith("план"):
        return Grade.OTHER_ROLE, "editorial_planning"
    if phrase in FEEDBACK and not FORMAL_METHOD.search(" ".join(words)):
        return Grade.UNCERTAIN, "informal_feedback"
    if phrase == "иллюстрации" and before and reason != "creation_of_object":
        return Grade.UNCERTAIN, "unspecified_authorship"
    if (phrase == "презентация" and reason != "creation_of_object" and start
            and words[start - 1] in {"для", "на", "в"}):
        return Grade.NEUTRAL, "channel_only"
    if phrase == "программный модуль":
        return Grade.DIRECT, "software_component"
    return None


def _bound_product(words, start, end, code, action, role, reason):
    """Ближайшая операция уточняет объект только после проверки его роли в тексте."""
    if role in {"organizational_context", "topic_context"} or reason in {
        "document_appendix", "brand_platform", "unspecified_section", "unspecified_digital_output", "existing_channel",
    }:
        return role, reason
    if shared_output_action(words, action.position):
        return "deliverable", "creation_of_object"
    if action.role in {"create", "change"} or (action.role == "design" and code != SOFTWARE):
        return "deliverable", "creation_of_object"
    if action.role in DIGITAL_ACTIONS and code == SOFTWARE:
        return "reused_asset", "other_operation"
    if action.role == "content" and words[start].endswith(("ами", "ями")):
        return "reused_asset", "operation_without_creation"
    if action.role in {"reuse", "study", "analysis", "process", "conduct"}:
        if (action.position >= end or code == SOFTWARE
                or (action.role == "conduct" and code in {"event_organization", "research_methods"})
                or words[action.position].startswith(("показ", "разда", "просмотр", "изуч", "обсужд"))):
            return "reused_asset", "operation_without_creation"
    return role, reason


def _grade(words, start, end, starts, field, kind, code, phrase, role, reason, coordinated, action):
    clause = starts[start]
    if action and (exclusion := action_exclusion(words, starts, action)):
        return (Grade.EXCLUDED if exclusion == "negated" else Grade.OTHER_ROLE), exclusion
    if _negated(words, start, end, clause):
        return Grade.EXCLUDED, "negated"
    if field in NON_TASK or role in {"organizational_context", "topic_context"}:
        return Grade.OTHER_ROLE, reason
    clause = max(clause, task_start(words, start))
    before = " ".join(words[clause:start])
    if OPTIONAL.search(before) or "по возможности" in " ".join(words[max(0, start - 4):start]):
        return Grade.AUXILIARY, "optional_task"
    if reason in {"other_operation", "operation_without_creation"}:
        return Grade.OTHER_ROLE, reason
    direct = kind == "product" and (
        coordinated or (action is not None and reason == "creation_of_object")
        or (phrase not in GENERAL_OUTPUTS and _direct_output(words, start, end))
    )
    if phrase == "интерактивное мероприятие" and field == "title" and not direct:
        return Grade.UNCERTAIN, "unspecified_event_role"
    if kind == "product" and (phrase in GAME_PRODUCTS or phrase in LESSON_PRODUCTS):
        if any(word.startswith(RUN_ACTIVITY) for word in words[clause:start]) and not direct:
            return Grade.OTHER_ROLE, "delivery_not_creation"
    if code == "event_organization" and kind == "activity" and reason == "existing_object":
        if words[action.position if action else start].startswith(RUN_ACTIVITY) and any(w.startswith("игр") for w in words[start:end]):
            return Grade.DIRECT, "run_existing_game"
    if code == TEACHING and kind == "activity":
        if LESSON_HANDOFF.search(before) or TEACHING_PURPOSE.search(" ".join(words[end:])):
            return Grade.OTHER_ROLE, "purpose_of_material"
        if reason == "existing_object" and DELIVERY.match(words[action.position if action else start]):
            return Grade.DIRECT, "teach_with_existing_material"
    if code == CONTENT:
        if "материал" in phrase and any(w.startswith(PHYSICAL_MATERIALS) for w in words[max(0, start - 1):end]):
            return Grade.OTHER_ROLE, "physical_object"
        if "рекомендац" in phrase and REPORT_PART.search(before) and not SEPARATE.search(before):
            return Grade.AUXILIARY, "part_of_research_report"
    if code == "research_methods":
        if SURVEY_SOURCE.search(before):
            return Grade.OTHER_ROLE, "research_as_source"
        if (reason == "existing_object" and phrase == "проведение опроса"
                and words[end:end + 1] == ["по"]):
            return Grade.DIRECT, "survey_with_existing_form"
    if code == "data_analysis" and METRIC_DEFINITION.search(before):
        return Grade.OTHER_ROLE, "metric_definition"
    if code == "data_analysis" and AUTOMATED_ANALYSIS.search(before):
        return Grade.OTHER_ROLE, "automated_function"
    if code != TEACHING and LESSON_SUBJECT.search(before):
        return Grade.OTHER_ROLE, "subject_of_lesson"
    if code == SOFTWARE:
        decision = _digital_grade(words, start, end, phrase, reason, field, clause, direct)
        if decision:
            return decision
    if role == "reused_asset":
        if kind == "activity" and reason == "existing_object" and (
                words[start].startswith(OTHER_DIGITAL_OPERATION) or (action and action.role in EXISTING_OBJECT_ACTIONS)):
            return Grade.DIRECT, "operation_on_existing_object"
        return Grade.OTHER_ROLE, reason
    if kind == "product" and (output := _output_role(phrase, words, starts, start, end, before, reason, direct)):
        return output
    if specific := _phrase_grade(phrase, reason, words, start, end, before):
        return specific
    if role == "ambiguous":
        return Grade.UNCERTAIN, reason
    actors = words[max(0, start - ACTOR_WINDOW):start]
    if (field == "description" and kind == "activity" and not words[start].endswith(("ть", "ти"))
            and not any(w.startswith(CONTEXT_MARKERS["responsibility"]) for w in actors)):
        return Grade.SUPPORTED, "described_activity"
    if kind == "activity" or reason == "creation_of_object":
        return Grade.DIRECT, reason
    return Grade.SUPPORTED, reason


def set_grade(decision, grade, reason):
    decision.update(signal_class=int(grade), accepted=grade >= MIN_ACTION_GRADE, reason=reason,
                    final_strength=round(max(0, grade) / MAX_GRADE, 3) if grade >= MIN_ACTION_GRADE else 0)


def assess(words, starts, match, field, kind, *, contextual=True, coordinated=False, action=None):
    code, phrase, start, end, _ = match
    clause = start if coordinated else starts[start]
    role, reason = evidence_role(words, start, end, field=field, kind=kind, code=code, phrase=phrase, clause_start=clause)
    if contextual and action and kind == "product":
        role, reason = _bound_product(words, start, end, code, action, role, reason)
    base = Grade.DIRECT if kind == "activity" else Grade.SUPPORTED
    grade, reason = (_grade(words, start, end, starts, field, kind, code, phrase, role, reason, coordinated, action)
                     if contextual else (base, "dictionary_match"))
    decision = {"feature": f"{kind}:{code}", "phrase": phrase, "source": field,
                "evidence_type": role, "raw_strength": round(base / MAX_GRADE, 3), "activity": code}
    if action:
        decision.update(action_word=words[action.position], action_role=action.role)
    if contextual and kind == "product" and code == TEACHING and phrase in TEACHING_RESOURCES and grade > 0:
        decision["activity"] = CONTENT
        reason = "educational_resource"
    if (contextual and kind == "product" and code == "event_organization" and grade > 0
            and start and words[start - 1].startswith(("комплект", "материал", "набор"))):
        decision["activity"] = CONTENT
        reason = "game_materials"
    set_grade(decision, grade, reason)
    return decision


def mark_component(hit, reason, *, keep_product):
    """Вспомогательная работа может оставаться самостоятельным результатом в выдаче."""
    if keep_product and hit["feature"].startswith("product:"):
        hit["product_class"] = hit["signal_class"]
    set_grade(hit, Grade.AUXILIARY, reason)


def group_components(decisions, text, field, local, active, *, linked=True):
    """Связываем материал с конкретной работой. У отдельного результата сохраняется своя метка."""
    if SEPARATE.search(text):
        return
    scope = local if linked else active
    lesson = TEACHING in scope or (TEACHING in active and LESSON_LINK.search(text))
    for hit in decisions:
        if hit["activity"] != CONTENT or not hit["accepted"]:
            continue
        phrase = hit["phrase"]
        handout = TEACHING in active and field == "desired_product" and phrase in LESSON_HANDOUTS
        script = phrase in MEDIA_SCRIPT or ("сценари" in phrase and FILM_SCRIPT.search(text))
        if (handout or (lesson and LESSON_SUPPORT.search(phrase))
                or (SOFTWARE in active and phrase in TECHNICAL_DOCS)
                or (VIDEO in scope and script)):
            mark_component(hit, "part_of_task", keep_product=field == "desired_product")
