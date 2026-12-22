"""Компиляция поддерживаемых схем Русского Конструктикона в правила Yargy."""
import csv
from collections import defaultdict
from functools import lru_cache
import re
from typing import NamedTuple

from yargy import Parser, and_, or_, rule
from yargy.morph import MorphAnalyzer
from yargy.pipelines import caseless_pipeline
from yargy.predicates import dictionary, eq, gram, type as token_type
from yargy.tokenizer import MorphTokenizer


class Frame(NamedTuple):
    start: int
    end: int
    kind: str
    source: str


# Поддерживаем непрерывный якорь перед одним слотом. Не сводим сложные схемы к набору слов.
SCHEME = re.compile(
    r"(?:(?:\(?NP(?:-\w+)?\)?|VP|Cl|Cop) )*"
    r"(?P<anchor>[а-яёА-ЯЁ /-]+(?:-Short(?:/[а-яёА-ЯЁ]+-Short)?)?) "
    r"(?P<slot>VP-(?:\w+\.)?Inf|NP-Gen|VP)$"
)
# Для намерения в карточке есть отдельный проектный шаблон, без перечисления словоформ.
INTENT_LEMMAS = {"планировать", "планироваться", "предполагать", "предполагаться", "намереваться"}


def _meaning(row):
    modality = row["Root modality"]
    if row["Prohibition"] or row["Caritive"]:
        return "excluded"
    if modality.startswith("Necessity"):
        return "required"
    if modality.startswith(("Possibility", "Permission")) or row["Condition"]:
        return "optional"
    if row["Purpose"]:
        return "purpose"
    if row["Timeline"] == "Future":
        return "future"
    return None


def _entries(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            kind = _meaning(row)
            if not kind:
                continue
            scheme = SCHEME.fullmatch(row["Name UD"].replace(" Cop ", " ").strip())
            if not scheme:
                continue
            anchor, slot = scheme.groups()
            if "-Short" in anchor:
                options = row["Anchor words"].split(",")
            elif "/" in anchor and " " in anchor:
                continue  # Не угадываем, какие слова общие у нескольких альтернатив.
            else:
                options = anchor.split("/")
            for value in options:
                phrase = value.strip().casefold().replace("ё", "е")
                if phrase and all(word.isalpha() for word in phrase.split()):
                    yield phrase, slot, kind, row["ID Number"]


class _Morph(MorphAnalyzer):
    __call__ = lru_cache(maxsize=30000)(MorphAnalyzer.__call__)


class ConstructionGrammar:
    def __init__(self, path, morph, *, entries=None):
        slots = defaultdict(set)
        self.rules = defaultdict(set)
        for anchor, slot, kind, number in (_entries(path) if entries is None else entries):
            form = "inf" if slot.endswith("Inf") else "gen" if slot == "NP-Gen" else "verb"
            slots[form].add(anchor)
            self.rules[anchor, form].add((kind, number))
        if not self.rules:
            raise ValueError("Нет поддерживаемых схем в базе Русского Конструктикона")
        self.starts = {anchor.split()[0] for anchor, _ in self.rules}
        predicates = {
            "inf": gram("INFN"),
            "gen": and_(gram("NOUN"), gram("gent")),
            "verb": or_(gram("VERB"), gram("INFN")),
        }
        patterns = [rule(caseless_pipeline(sorted(anchors)), predicates[form]) for form, anchors in slots.items()]
        intent = rule(dictionary(INTENT_LEMMAS), or_(gram("INFN"), gram("NOUN")))
        quantity = rule(rule(eq("не"), or_(gram("ADVB"), gram("COMP"))).optional(),
                        or_(token_type("INT"), gram("NUMR")))
        tokenizer = MorphTokenizer(morph=_Morph(raw=morph))
        self.parser = Parser(or_(*patterns, intent, quantity), tokenizer=tokenizer)
        self.match = lru_cache(maxsize=4096)(self._match)

    def after_object(self, words, starts, end):
        """Перестановка в пределах одной части предложения, например «создать сайт нельзя»."""
        if end >= len(words) or starts[end] != starts[end - 1] or words[end] not in self.starts:
            return None
        last = end + 1
        while last < len(words) and starts[last] == starts[end]:
            last += 1
        choices = self.rules.get((" ".join(words[end:last]), "inf"), ())
        if len(choices) == 1:
            kind, source = next(iter(choices))
            if kind in {"excluded", "optional"}:
                return Frame(end, last, kind, source)
        return None

    def _match(self, words, starts, lemmas, tags):
        """Индексы в исходном предложении. Конец рамки указывает на слово действия или объект."""
        if (self.starts.isdisjoint(words) and INTENT_LEMMAS.isdisjoint(lemmas)
                and "NUMR" not in tags and not any(w.isdigit() for w in words)):
            return ()
        text = " ".join(words)
        offsets, cursor = {}, 0
        for i, word in enumerate(words):
            offsets[cursor] = i
            cursor += len(word) + 1
        frames = []
        for match in self.parser.findall(text):
            start = offsets.get(match.span.start)
            last = offsets.get(match.tokens[-1].span.start)
            if start is None or last is None or starts[start] != starts[last]:
                continue
            if words[last].isdigit() or tags[last] == "NUMR":
                frames.append(Frame(start, last + 1, "quantity", "yargy"))
                continue
            if lemmas[start] in INTENT_LEMMAS:
                frames.append(Frame(start, last, "intent", "yargy"))
                continue
            anchor = " ".join(words[start:last])
            slot = "gen" if tags[last] == "NOUN" else "inf" if tags[last] == "INFN" else "verb"
            choices = self.rules.get((anchor, slot))
            if not choices and slot == "inf":
                choices = self.rules.get((anchor, "verb"))
            if choices and len({kind for kind, _ in choices}) == 1:
                kind, number = min(choices)
                frames.append(Frame(start, last, kind, number))
        return tuple(frames)
