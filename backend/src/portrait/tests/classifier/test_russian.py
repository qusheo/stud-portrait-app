"""Проверки подключаемого морфологического и семантического анализа."""
from io import BytesIO, StringIO
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from studportrait_classifier import core
from studportrait_classifier.validation.framebank import sample


@pytest.fixture(scope="module")
def toolkit():
    for package in ("pymorphy3", "yargy", "ruwordnet"):
        pytest.importorskip(package)
    from studportrait_classifier import russian
    return russian


@pytest.fixture(scope="module")
def resources(toolkit):
    path = Path(__file__).resolve().parents[4] / ".venv" / "srl100"
    if not all((path / filename).exists() for filename in ("ruwordnet-2021.db", "constructicon.csv", "rusemcor.zip")):
        pytest.skip("Не установлены базы для интеграционного теста")
    return toolkit.RussianResources(path)


def test_annotations_are_from_frozen_sample(toolkit):
    from studportrait_classifier.validation.libraries import examples

    rows, _ = sample()
    readings = toolkit.morphology(toolkit.MorphAnalyzer())
    items = list(examples(rows, SimpleNamespace(read=readings)))
    assert len(items) == 149
    assert len({key[0] for key, *_ in items}) == 65
    assert len({term for _, term, *_ in items}) == 13


def test_grammar_is_derived_from_supplied_table(toolkit):
    table = ("ID Number,Name UD,Root modality,Prohibition,Caritive\n"
             "custom,(NP-Dat) полагается VP-Inf,Necessity: External,,\n")
    source = SimpleNamespace(open=lambda **kwargs: StringIO(table))
    grammar = toolkit.ConstructionGrammar(source, toolkit.MorphAnalyzer())
    frames = grammar.match(("полагается", "создать"), (0, 0), ("полагаться", "создать"), ("VERB", "INFN"))
    assert [f.source for f in frames] == ["custom"]
    assert not grammar.match(("полагается", "создать"), (0, 1), ("полагаться", "создать"), ("VERB", "INFN"))
    assert not grammar.match(("полагается", "премия"), (0, 0), ("полагаться", "премия"), ("VERB", "NOUN"))


def test_context_masks_target_and_abstains_without_overlap(toolkit):
    from studportrait_classifier.senses import neighbors

    file = BytesIO()
    rows = [
        "SentenceId\tSentence\tTokenNumber\tTokenText\tLemma\tRwnSynsetId",
        "1\tПрограмма работает на компьютере\t0\tПрограмма\tпрограмма\t1-N",
        "2\tПрограмма обучения языкам\t0\tПрограмма\tпрограмма\t2-N",
    ]
    with ZipFile(file, "w") as archive:
        archive.writestr("data/opencorpora-rwn.tsv", "\n".join(rows))
    read = toolkit.morphology(toolkit.MorphAnalyzer())
    model = toolkit.SenseModel(file, read)
    tokens = tuple(map(read, ("новые", "программы", "обучения", "программа")))
    context = neighbors(tokens, 1)
    assert "программа_NOUN" not in context
    assert model.select(tokens[1].key, context, "tfidf") == ("2-N", "tfidf")
    assert model.select(tokens[1].key, (), "tfidf")[1] == "fallback"
    assert model.select(("нет", "N"), context, "tfidf") == (None, "absent")


@pytest.mark.parametrize(("text", "activities"), [
    ("Сайт надлежит создать", {"software_development"}),
    ("Сайт надлежит наполнить", {"content_creation"}),
    ("Сайт надлежит проанализировать", {"data_analysis"}),
    ("Сайт надлежит использовать", set()),
    ("Не следует создавать сайт", set()),
    ("Создать сайт нельзя", set()),
    ("Сайт нельзя обновлять", set()),
    ("Нельзя не создать сайт", {"software_development"}),
    ("Создать сайт без проведения опроса", {"software_development"}),
    ("Фонд планирует создать сайт", set()),
    ("Провести не менее пяти занятий", {"teaching"}),
    ("Студенты организуют досуговые мероприятия", {"event_organization"}),
    ("Для жителей организуются досуговые мероприятия силами сотрудников", set()),
    ("Разработанный и протестированный веб-тренажер", {"software_development"}),
    ("Устроить семинар", {"teaching"}),
    ("Использовать готовое приложение", set()),
    ("Организовать встречу или подготовить памятку", {"event_organization", "content_creation"}),
])
def test_library_profile(toolkit, resources, text, activities):
    language = toolkit.RussianAnalyzer(resources)
    result = core.classify_project({"description": text}, language=language)
    assert set(result["activities"]) == activities


def test_expansion_keeps_actual_phrase_and_does_not_change_default(toolkit, resources):
    project = {"description": "Устроить опрос"}
    baseline = core.classify_project(project)
    result = core.classify_project(project, language=toolkit.RussianAnalyzer(resources), diagnostics=True)
    assert "устроить опрос" in result["matched_phrases"]
    assert "research_methods" in result["activities"]
    assert any(hit.get("action_source") == "ruwordnet" and hit["accepted"] for hit in result["diagnostics"])
    assert core.classify_project(project) == baseline


def test_source_id_and_grade_are_auditable(toolkit, resources):
    analyzer = toolkit.RussianAnalyzer(resources)
    profile = core.classify_project({"description": "Сайт надлежит создать"}, language=analyzer, diagnostics=True)
    assert any(d.get("construction") == ("2123", "required") and d["signal_class"] == 3
               for d in profile["diagnostics"])
    planned = core.classify_project({"description": "Сайт планируется создать"}, language=analyzer)
    assert planned["activities"]["software_development"] == 0.667
    with pytest.raises(ValueError):
        toolkit.RussianAnalyzer(resources, sense="vectors")
