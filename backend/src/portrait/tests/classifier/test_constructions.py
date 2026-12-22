"""Контрольные пары фраз для локальной привязки и области действия маркеров."""
import pytest

from studportrait_classifier import core
from studportrait_classifier.validation import constructions
from studportrait_classifier.validation.framebank import _parse_links, dictionary_coverage, experiment
from studportrait_classifier.validation.framebank_links import Links


def classify(text, method="patterns"):
    project = {"description": text}
    parsed = {row[3]: None for row in core._sentences(project)}
    with experiment(method, parsed):
        # Изолируем вариант эксперимента так же, как при сравнении с SRL в framebank.compare.
        return core.classify_project(project, diagnostics=True, use_topic_model=False, language=None)


@pytest.mark.parametrize(("text", "activities"), [
    ("Сайт команда намерена разработать", {"software_development"}),
    ("Сайт следует наполнить", {"content_creation"}),
    ("Сайт необходимо продвигать", {"marketing_pr"}),
    ("Сайт необходимо проанализировать", {"data_analysis"}),
    ("Студентам предстоит использовать готовое приложение", set()),
    ("Не только разработать сайт, но и наполнить его", {"software_development", "content_creation"}),
    ("Нельзя не разработать сайт", {"software_development"}),
    ("Разработка сайта не предусматривается", set()),
    ("Без разработки сайта провести опрос", {"research_methods"}),
    ("Вместо того чтобы создать сайт, провести опрос", {"research_methods"}),
    ("Провести не менее 3 занятий", {"teaching"}),
    ("Разработать сайт, который позволит пользователям проводить опросы", {"software_development"}),
    ("Студентам не нужно разрабатывать сайт, но необходимо подготовить памятку", {"content_creation"}),
    ("Сайт был создан ранее", set()),
    ("Можно подготовить серию коротких видеороликов", set()),
    ("Создать сайт можно при необходимости", set()),
    ("Фонд намерен разработать сайт", set()),
    ("Фонд планирует, что студенты будут разрабатывать сайт", {"software_development"}),
    ("Партнерам нужно подготовить материалы", set()),
    ("Обучить работе с готовой программой", {"teaching"}),
])
def test_local_context(text, activities):
    assert set(classify(text)["activities"]) == activities
    assert set(core.classify_project({"description": text})["activities"]) == activities


def test_modality_changes_grade_only_for_eligible_work():
    required = classify("Студентам предстоит создать сайт")
    intended = classify("Предполагается создание сайта")
    assert required["activities"]["software_development"] == 1
    assert intended["activities"]["software_development"] == 0.667
    assert not classify("Студентам нужно использовать готовый сайт")["products"]
    assert not classify("Должно быть, информация на сайте")["activities"]


def test_alternatives_stay_distinct():
    profile = classify("Приложение или карточную игру нужно создать")
    assert set(profile["activities"]) == {"software_development", "content_creation"}
    assert set(profile["products"]) == {"software_development", "teaching"}


def test_bridge_and_context_can_be_switched_independently():
    text = "Можно провести 3 занятия"
    assert "teaching" in classify(text, "bridges")["activities"]
    assert "teaching" not in classify(text, "patterns")["activities"]
    assert "teaching" not in classify("Провести 3 занятия", "scope")["activities"]


@pytest.mark.parametrize(("text", "verb", "expected"), [
    ("Создать сайт", 0, "создать"),
    ("Подготовить план для сайта", 0, None),
    ("Создать сервис, затем использовать сайт", 0, "использовать"),
    ("Создать сервис, на котором сайт", 0, None),
    ("Создать сервис и сайт", 0, "создать"),
    ("Создать подробное описание объекта и сайт", 0, None),
])
def test_syntax_is_a_fallback_inside_a_clause(text, verb, expected):
    words, starts = core._sentence_tokens(text, work=True)
    actions = core.sentence_actions(words, core.tokens(text), core.stem)
    obj = len(words) - 1
    links = Links()
    links.objects[obj].add(verb)
    action = constructions.bind(links, "local_syntax", words, starts, actions, obj, obj + 1)
    assert (words[action.position] if action else None) == expected


def test_constructions_ignore_srl_and_keep_valid_syntax():
    text = "Сайт нужно создать"
    record = {
        "text": text, "edges": [[1, 0, "пациенс"]],
        "tokens": [[0, 4, 2, "dobj", "NOUN", None, "Acc"], [5, 10, 2, "advmod", "ADV", None, None],
                   [11, 18, -1, "ROOT", "VERB", None, None]],
    }
    for method in constructions.SYNTAX:
        assert _parse_links({text: record}, method)[text].objects == {0: {2}}
    for method in constructions.LEXICAL:
        assert _parse_links({text: record}, method)[text] is None
    assert record["edges"] == [[1, 0, "пациенс"]]


def test_coverage_counts_links_including_repeated_predicates():
    item = {"links": [{"verb": "Создать", "object": "сайт"}, {"verb": "Создать", "object": "приложение"}]}
    background = {"links": [{"verb": "Светит", "object": "солнце"}]}
    notes = [
        ((1, 0), "Создать сайт или приложение", item, "task"),
        ((1, 1), "Светит солнце", background, "context"),
    ]
    coverage = dictionary_coverage(notes)
    assert coverage["total"] == {"eligible": 2, "unknown": 1}
    assert coverage["task"] == {"eligible": 2}
    assert coverage["context"] == {"unknown": 1}
