"""Связь вида работы с результатом и его назначением. Классы берём из общего словаря."""
from collections import defaultdict
from functools import lru_cache
import re

from .activity import CONTENT, NON_TASK, SEPARATE, TEACHING, VIDEO, Grade, mark_component, set_grade
from .lexicon import (
    COMPARISON_OBJECTS, COMPARISON_OPERATIONS, HEALTH_TOPICS, OUTCOME_NAMES, PILOT_AUDIENCES, PILOT_OPERATIONS,
    PRODUCT_PHRASES, STATISTICAL_OUTPUTS,
)

# В пределах одной части предложения допускаются определения, адресат и краткое указание способа.
AUDIENCE_WINDOW = 14
OBJECT_WINDOW = 4
PURPOSE_WINDOW = 12
INFORMATION_WORK = {CONTENT, TEACHING, VIDEO, "graphic_design"}
HEALTH_MESSAGE = {
    "просвещение", "информирование", "информировать", "разъяснять", "разъяснение", "популяризация",
    "грамотность", "осведомленность", "информированность", "знание",
}
EDUCATIONAL_OUTPUT = {
    "буклет", "листовка", "памятка", "лекция", "урок", "занятие", "брошюра", "пособие", "видеоролик",
    "ролик", "слайд", "календарь", "карточка", "семинар", "курс", "видеолекция", "видеоинструкция", "презентация",
}
EDUCATIONAL_ATTRIBUTE = {"информационный", "просветительский", "учебный", "методический", "образовательный"}
EDUCATIONAL_FORMAT = {"материал", "ресурс", "комплект", "контент", "проект", "кампания", "программа"}


@lru_cache(maxsize=2)
def _index(read):
    """Точное совпадение лемм восстанавливает, например, «несколько карточек для соцсетей»."""
    from .core import TOKEN

    index = defaultdict(dict)

    def add(phrase, kind, code=None, canonical=None):
        words = tuple(read(w.lower()).lemma for w in TOKEN.findall(phrase))
        if len(words) >= 2:
            index[words[0]].setdefault((words, kind, code), canonical or phrase)

    for code, names in PRODUCT_PHRASES.items():
        for name in names:
            add(name, "product", code)
    for (code, canonical), phrases in OUTCOME_NAMES.items():
        for phrase in phrases:
            add(phrase, "product", code, canonical)
    for kind, phrases in (("audience", PILOT_AUDIENCES), ("health", HEALTH_TOPICS), ("analysis", STATISTICAL_OUTPUTS)):
        for phrase in phrases:
            add(phrase, kind)
    return dict(index)


def _matches(sentence):
    index = _index(sentence.analyzer.resources.read)
    lemmas = sentence.links.lemmas
    for start, lemma in enumerate(lemmas):
        if lemma not in index:
            continue
        for (pattern, kind, code), canonical in index[lemma].items():
            end = start + len(pattern)
            if lemmas[start:end] == pattern and sentence.starts[start] == sentence.starts[end - 1]:
                yield start, end, kind, code, canonical


def _operation(sentence, start, allowed, distance):
    for pos in range(start - 1, max(sentence.starts[start], start - distance) - 1, -1):
        token = sentence.tokens[pos]
        if token.lemma in allowed:
            return pos
        if token.pos in {"INFN", "VERB"} or sentence.words[pos] in {"без", "но", "чтобы"}:
            break
    return None


def _message(sentence, start):
    """Тема должна быть содержанием сообщения, а не характеристикой его получателя."""
    lemmas, words = sentence.links.lemmas, sentence.words
    for pos in range(start - 1, max(sentence.starts[start], start - PURPOSE_WINDOW) - 1, -1):
        if words[pos] in {"не", "без", "но", "вместо"} or sentence.tokens[pos].pos in {"VERB", "INFN"}:
            break
        if lemmas[pos] in {"сайт", "приложение", "анализ", "опрос", "интервью", "исследование"}:
            break
        if lemmas[pos] in HEALTH_MESSAGE:
            return pos, "education_goal"
        if lemmas[pos] in EDUCATIONAL_OUTPUT:
            return pos, "educational_output"
        if lemmas[pos] in EDUCATIONAL_FORMAT and pos and lemmas[pos - 1] in EDUCATIONAL_ATTRIBUTE:
            return pos - 1, "educational_output"
    return None


def _candidate(sentence, field, kind, code, phrase, start, end, rule, *, action=None):
    matched = " ".join(sentence.words[start:end])
    match = (code, phrase or matched, start, end, False)
    hit = sentence.assess(sentence.words, sentence.starts, match, field, kind, action=action)
    hit.update(outcome_rule=rule, matched_text=matched)
    if hit["accepted"]:
        set_grade(hit, Grade.SUPPORTED, rule)
    return start, kind, code, hit


def _audience_takes_part(sentence, pos, start):
    """Тестирование с людьми отличается от технической проверки продукта для аудитории."""
    words = sentence.words[pos + 1:start]
    if sentence.tokens[pos].pos == "PRTS" and sentence.tokens[pos].tense == "past" and "должны" not in sentence.words[:pos]:
        return False
    if "для" in words[-3:]:
        return False
    return sentence.words[start] == "фокус" or any(w in {"на", "с", "со", "среди", "при"} for w in words[-6:])


def _role_candidates(sentence, field, start, end, kind):
    if kind == "audience":
        pos = _operation(sentence, start, PILOT_OPERATIONS, AUDIENCE_WINDOW)
        if pos is not None and _audience_takes_part(sentence, pos, start):
            yield _candidate(sentence, field, "activity", "research_methods", None, pos, end,
                             "audience_test", action=sentence.actions[pos])
    elif kind == "analysis":
        yield _candidate(sentence, field, "activity", "data_analysis", None, start, end,
                         "quantitative_result", action=sentence.actions[start])
    elif kind == "health" and (message := _message(sentence, start)):
        pos, rule = message
        yield _candidate(sentence, field, "activity", "health_education", None, pos, end, rule)


def expand_outcomes(sentence, field, products):
    """Включаем варианты названий в общий список до привязки глаголов и разбора перечислений."""
    names, roles = {}, []
    if field in NON_TASK or not sentence.links:
        return names, roles
    occupied = {i for _, _, start, end, _ in products for i in range(start, end)}
    for start, end, kind, code, phrase in _matches(sentence):
        if kind != "product":
            roles.append((start, end, kind))
        elif not all(i in occupied for i in range(start, end)):
            names[code, phrase, start, end, False] = " ".join(sentence.words[start:end])
    if names:
        products.extend(names)
        products.sort(key=lambda m: m[2])
    return names, roles


def mark_name(hit, matched):
    hit.update(outcome_rule="output_name", matched_text=matched)
    if hit["accepted"]:
        set_grade(hit, Grade.SUPPORTED, "output_name")


def additional_candidates(sentence, field, roles, activities):
    """Новые пары проходят ту же проверку исполнителя, времени и отрицания, что прямые совпадения."""
    if field in NON_TASK or not sentence.links:
        return
    for start, end, kind in roles:
        yield from _role_candidates(sentence, field, start, end, kind)
    for obj, lemma in enumerate(sentence.links.lemmas):
        if lemma in {"лекция", "доклад", "беседа"} and sentence.words[obj - 1:obj] == ["с"]:
            pos = _operation(sentence, obj, {"выступить", "выступать"}, OBJECT_WINDOW)
            if pos is not None:
                yield _candidate(sentence, field, "activity", TEACHING, None, pos, obj + 1, "public_lecture")
        if lemma not in COMPARISON_OBJECTS and sentence.words[obj] not in {"данные", "данных", "данными"}:
            continue
        pos = _operation(sentence, obj, COMPARISON_OPERATIONS, OBJECT_WINDOW)
        if pos is None or any(t.pos in {"NOUN", "CONJ", "PREP"} for t in sentence.tokens[pos + 1:obj]):
            continue
        if ("data_analysis", pos, obj + 1) not in activities:
            yield _candidate(sentence, field, "activity", "data_analysis", None, pos, obj + 1,
                             "comparison", action=sentence.actions[pos])


SOURCE = re.compile(r"\b(?:на основе|на основании|с помощью|на базе|из готов\w*|используя)\b")
USE_LATER = re.compile(r"\b(?:использ\w*|применя\w*|пригод\w*|размещ\w*)(?: \w+){0,5} (?:для|в|на)$")
REPORT_DATA = re.compile(r"\b(?:статистик\w*|диаграмм\w*|расчет\w*|график\w*|таблиц\w*|"
                         r"(?:собранн\w*|конкретн\w*|количественн\w*|полученн\w*) данн\w*|"
                         r"(?:результат\w*|итог\w*) (?:\w+ )?(?:опрос\w*|анкетир\w*|измерен\w*))\b")
REPORT_CONTINUATION = re.compile(r"^(?:статистик|документ содержит|отчет содержит|в нем |в отчете )")
SURVEY_SUMMARY = re.compile(r"\b(?:статистик|вывод|итог|таблиц)\w*")
UNAVAILABLE_DATA = re.compile(
    r"\b(?:не (?!менее\b|более\b|только\b)|без\b|готов\w*|существующ\w*|предостав\w*|"
    r"для котор\w*|для (?:сбор|загруз|размещ)\w*|(?:рекомендаци|инструкци)\w* по)\b"
)
SECONDARY_ANALYSIS = re.compile(
    r"\bанализ\w* (?:данн\w* (?:партнер\w*|заказчик\w*|организаци\w*|из открыт\w* источни\w*)|"
    r"(?:открыт\w*|предоставленн\w*|опубликованн\w*) данн\w*)\b"
)
DISTINCT_REPORT = re.compile(r"\b(?:отдельн\w*|друг\w*|втор\w*|самостоятельн\w*) (?:аналитическ\w* |отчет\w*)")
REPORT_NAMES = {"аналитический отчет", "аналитическая записка", "аналитическая справка", "отчет об исследовании"}
STUDY_OUTPUTS = {"результаты опроса", "итоги опроса", "результаты анкетирования", "итоги анкетирования"}
LESSON_KIT = re.compile(r"\b(?:комплект|пакет|набор) (?:\w+ ){0,2}(?:дидактическ|методическ|учебн)\w*")
LESSON_PART = re.compile(r"\b(?:материал|сценари|пособи|раздат|карточ|задани|разработк|презентаци)")
BRAND_GUIDE = re.compile(r"\b(?:фирменн\w+ стил\w*|айдентик\w*|брендбук\w*)\b")
DIRECTIVE = re.compile(r"\b(?:составить|создать|подготовить|разработать|написать|выпустить)\b")


def _is_source(sentence, start, before):
    """Ищем ближайший маркер источника. Новый глагол после него открывает работу команды."""
    marker = next(reversed(list(SOURCE.finditer(before))), None)
    if not marker:
        return False
    tail = before[marker.end():].split()
    return not any(t.pos in {"INFN", "VERB", "PRTS"} for t in sentence.tokens[start - len(tail):start])


def check_use(sentence, hit, match, action):
    """Ограничения относятся к самому объекту, в том числе при глаголе справа."""
    code, phrase, start, end, _ = match
    before = " ".join(sentence.words[max(sentence.starts[start], start - PURPOSE_WINDOW):start])
    if hit["feature"].startswith("product:"):
        if _is_source(sentence, start, before) or USE_LATER.search(before):
            set_grade(hit, Grade.OTHER_ROLE, "source_material")
        elif (phrase in STUDY_OUTPUTS and before.endswith(" по")
              and not (hit["source"] == "desired_product" and SURVEY_SUMMARY.search(before))):
            set_grade(hit, Grade.OTHER_ROLE, "report_source")
        elif action is None and start and sentence.words[start - 1] == "для":
            set_grade(hit, Grade.OTHER_ROLE, "purpose_of_output")
    elif code == "data_analysis" and phrase.startswith("оценка") and before.endswith(("для", "с целью")):
        set_grade(hit, Grade.OTHER_ROLE, "metric_definition")


def _group_components(text, field, hits, active):
    if SEPARATE.search(text):
        return
    lesson_kit = TEACHING in active and LESSON_KIT.search(text)
    for _, _, hit in hits:
        if not hit["accepted"] or hit["activity"] != CONTENT:
            continue
        phrase = hit["phrase"]
        if lesson_kit and LESSON_PART.search(phrase):
            mark_component(hit, "lesson_kit", keep_product=True)
        elif phrase == "руководство по использованию" and BRAND_GUIDE.search(text) and "graphic_design" in active:
            mark_component(hit, "brand_guide", keep_product=True)
        elif (field == "desired_product" and "research_methods" in active and phrase in {"отчет", "рекомендации"}
              and "отчет" in text and "вывод" in text and not DIRECTIVE.search(text)):
            mark_component(hit, "research_report", keep_product=True)


def _analysis_from_report(text, hits, next_text):
    """Само название отчёта не доказывает обработку данных. Ищем состав результата."""
    report = next((h for kind, _, h in hits if kind == "product" and h["accepted"]
                   and h["phrase"] in REPORT_NAMES), None)
    if not report:
        return
    secondary = None if re.search(r"\b(?:без|не)\b", text) else SECONDARY_ANALYSIS.search(text)
    if secondary:
        mark_component(report, "secondary_analysis", keep_product=True)
    if any(h["accepted"] and h["activity"] == "data_analysis" for _, _, h in hits):
        return
    evidence = secondary or (None if UNAVAILABLE_DATA.search(text) else REPORT_DATA.search(text))
    if not evidence and REPORT_CONTINUATION.match(next_text) and not UNAVAILABLE_DATA.search(next_text):
        evidence = REPORT_DATA.search(next_text)
    if evidence:
        code = "data_analysis"
        phrase = report.get("matched_text", report["phrase"])
        hit = dict(feature=f"activity:{code}", activity=code, phrase=phrase, source=report["source"],
                   evidence_type="direct_task", raw_strength=report["raw_strength"], outcome_rule="report_data",
                   supporting_text=evidence.group(), matched_text=evidence.group())
        for key in ("position", "context", "section"):
            if key in report:
                hit[key] = report[key]
        set_grade(hit, Grade.SUPPORTED, "report_data")
        hits.append(("activity", code, hit))


def confirm_reports(pending):
    """Уточнение заказанного результата относится и к краткому повтору его названия."""
    secondary, repeated = set(), []
    for i, group in enumerate(pending):
        following = ""
        if not group.alternative and i + 1 < len(pending):
            other = pending[i + 1]
            if other.position == group.position and other.field == group.field and not other.alternative:
                following = other.text
        _analysis_from_report(group.text, group.hits, following)
        if group.alternative or DISTINCT_REPORT.search(group.text) or "отдельно" in group.text:
            continue
        for kind, _, hit in group.hits:
            if kind != "product" or hit["phrase"] not in REPORT_NAMES:
                continue
            if group.field == "desired_product" and hit["reason"] == "secondary_analysis":
                secondary.add(hit["phrase"])
            elif group.field in {"title", "description", "goal"} and hit["accepted"]:
                repeated.append(hit)
    for hit in repeated:
        if hit["phrase"] in secondary:
            mark_component(hit, "specified_in_result", keep_product=True)


def confirm_group(group, scope, *, merge):
    """Проверяем назначение по принятой работе и по составу заказанного результата."""
    if merge:
        _group_components(group.text, group.field, group.hits, scope)
    for _, _, hit in group.hits:
        if not hit["accepted"]:
            continue
        rule = hit.get("outcome_rule")
        if rule in {"education_goal", "educational_output"}:
            support = scope if rule == "education_goal" else group.local
            if not INFORMATION_WORK.intersection(support):
                set_grade(hit, Grade.UNCERTAIN, "unconfirmed_education")
