"""Переносимый индекс. Классификация не читает исходные корпуса и не обращается в сеть."""
from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import json
from math import log
from pathlib import Path

from pymorphy3 import MorphAnalyzer

from .construction_grammar import ConstructionGrammar
from .russian import RussianAnalyzer, _seeds
from .senses import morphology

INDEX_PATH = Path(__file__).with_name("russian_index.json.gz")


class ContextIndex:
    """Согласие двух моделей на словах, встречавшихся в контекстах проверяемой леммы."""
    def __init__(self, rows):
        self.rows = {(lemma, pos): (ids, context) for lemma, pos, ids, context in rows}
        self.counts = {key: ids for key, (ids, _) in self.rows.items()}

    @staticmethod
    def _winner(scores):
        best = max(scores)
        return scores.index(best) if best > 0 and scores.count(best) == 1 else None

    def select(self, key, context, mode):
        if mode != "consensus":
            raise ValueError("Компактный индекс поддерживает только согласие двух моделей")
        if key not in self.rows:
            return None, "absent"
        ids, terms = self.rows[key]
        lexical, dense = [0.] * len(ids), [0.] * len(ids)
        for word, count in Counter(context).items():
            if word not in terms:
                continue
            weights, projections = terms[word]
            for i in range(len(ids)):
                lexical[i] += weights[i] * (1 + log(count))
                dense[i] += projections[i] * count
        index = self._winner(lexical)
        if index is None or index != self._winner(dense):
            return None, "abstain"
        return ids[index], "consensus"


class LanguageIndex:
    def __init__(self, path):
        with gzip.open(path, "rt", encoding="utf-8") as file:
            data = json.load(file)
        morph = MorphAnalyzer()
        self.read = morphology(morph)
        self.seeds = _seeds(self.read)
        self.synonyms = {
            (lemma, pos): {(role, stem): ids for role, stem, ids in families}
            for lemma, pos, families in data["synonyms"]
        }
        self.grammar = ConstructionGrammar(None, morph, entries=data["constructions"])
        self.concepts = {(lemma, pos): groups for lemma, pos, groups in data["concepts"]}
        self.names = defaultdict(list)
        for words, group, source in data["names"]:
            self.names[words[0]].append((tuple(words), group, source))
        for entries in self.names.values():
            entries.sort(key=lambda row: -len(row[0]))
        self.senses = ContextIndex(data["senses"])


@lru_cache(maxsize=1)
def default_analyzer():
    return RussianAnalyzer(LanguageIndex(INDEX_PATH), sense="consensus", patterns=True, clauses=True, outcomes=True)
