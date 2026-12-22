"""Локальный разбор действий, их объектов, значений и модальности."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pymorphy3 import MorphAnalyzer

from . import core
from .activity import Grade, assess, set_grade
from .clauses import ClauseRoles
from .construction_grammar import ConstructionGrammar
from .dependencies import SentenceLinks
from .lexicon import ACTION_WORDS, CONTEXT_MARKERS, EXTERNAL_SUBJECTS
from .modality import COLLECTION, LINKS, TEAM, cue
from .operations import Action, nearest_action
from .senses import SenseModel, WordVectors, morphology, neighbors

if TYPE_CHECKING:
    from .language_index import LanguageIndex

# Семантические ограничения относятся к значениям RuWordNet, а не к написанию слова.
NON_WORK = {
    "106560-N",  # организация как учреждение
    "115153-V",  # провести время
    "120410-V",  # создать условия
}
DIGITAL = {"148785-N", "154276-N", "513-N"}  # приложение, платформа, программа
FRAME_GRADE = {
    "excluded": Grade.EXCLUDED, "purpose": Grade.OTHER_ROLE, "future": Grade.OTHER_ROLE,
    "optional": Grade.AUXILIARY, "intent": Grade.SUPPORTED, "required": Grade.DIRECT,
}
VERBAL = {"NOUN", "INFN", "VERB", "PRTF", "PRTS", "GRND"}
NEIGHBORS = 5


def _seeds(read):
    groups = defaultdict(set)
    for role, families in ACTION_WORDS.items():
        for family in families:
            for word in family:
                token = read(word)
                if token.pos in VERBAL:
                    groups[token.key].add((role, core.stem(family[0])))
    return groups


def _synonyms(seeds, path):
    """Только члены того же синсета и явные межчастеречные эквиваленты, один переход."""
    from ruwordnet import RuWordNet
    from ruwordnet.models import Sense, Synset
    from sqlalchemy.orm import selectinload

    if not path.is_file():
        raise FileNotFoundError(path)
    wn = RuWordNet(str(path.resolve()))
    index = defaultdict(lambda: defaultdict(set))
    try:
        rows = wn.session.query(Sense).filter(Sense.lemma.in_([lemma.upper() for lemma, _ in seeds])).options(
            selectinload(Sense.synset).selectinload(Synset.senses),
            selectinload(Sense.synset).selectinload(Synset.pos_synonyms).selectinload(Synset.senses),
        )
        for seed in rows:
            sense = seed.synset
            families = seeds.get((seed.lemma.casefold().replace("ё", "е"), sense.part_of_speech))
            if not families:
                continue
            for group in [sense, *sense.pos_synonyms]:
                if group.part_of_speech not in {"V", "N"}:
                    continue
                for entry in group.senses:
                    term = entry.lemma.casefold().replace("ё", "е")
                    key = term, group.part_of_speech
                    if term.isalpha() and key not in seeds:
                        for family in families:
                            index[key][family].add(group.id)
    finally:
        wn.session.close()
    return dict(index)


def _similar(seeds, vectors):
    """Диагностическая альтернатива RuWordNet. Близость по теме не доказывает синонимию."""
    import numpy as np

    result = defaultdict(set)
    for pos, suffix in (("N", "_NOUN"), ("V", "_VERB")):
        terms = [(word[:-len(suffix)], i) for word, i in vectors.index.items()
                 if word.endswith(suffix) and word[:-len(suffix)].isalpha()]
        known = [(key, vectors.index[key[0] + suffix]) for key in seeds
                 if key[1] == pos and key[0] + suffix in vectors.index]
        matrix = vectors.matrix[[i for _, i in terms]]
        for start in range(0, len(known), 32):
            batch = known[start:start + 32]
            scores = vectors.matrix[[i for _, i in batch]] @ matrix.T
            for (key, _), row in zip(batch, scores):
                top = np.argpartition(-row, NEIGHBORS)[:NEIGHBORS + 1]
                for i in sorted(top, key=lambda x: -row[x]):
                    proposed = terms[i][0], pos
                    if proposed not in seeds and row[i] > 0:
                        result[proposed].update(seeds[key])
    return dict(result)


class RussianResources:
    """Создаётся один раз. В память переходят индексы, разбор карточек не обращается в сеть или SQLite."""
    def __init__(self, directory, *, with_vectors=False):
        directory = Path(directory)
        morph = MorphAnalyzer()
        self.read = morphology(morph)
        self.seeds = _seeds(self.read)
        self.synonyms = _synonyms(self.seeds, directory / "ruwordnet-2021.db")
        self.grammar = ConstructionGrammar(directory / "constructicon.csv", morph)
        vectors = WordVectors(directory / "220.zip") if with_vectors else None
        self.similar = _similar(self.seeds, vectors) if vectors else {}
        self.senses = SenseModel(directory / "rusemcor.zip", self.read, vectors)


@dataclass(frozen=True)
class RussianAnalyzer:
    resources: "RussianResources | LanguageIndex"
    expansion: str = "wordnet"
    grammar: str = "all"
    sense: str | None = None
    cautious: bool = True
    patterns: bool = False
    clauses: bool = False
    outcomes: bool = False

    def __post_init__(self):
        if self.expansion not in {"none", "morphology", "broad", "wordnet", "similar"}:
            raise ValueError(self.expansion)
        if self.grammar not in {"off", "all", "constructicon", "project"}:
            raise ValueError(self.grammar)
        if self.sense not in {None, "frequent", "tfidf", "vectors", "consensus"}:
            raise ValueError(self.sense)
        if self.patterns and not hasattr(self.resources, "concepts"):
            raise ValueError("Для предметных конструкций нужен индекс понятий")
        if not isinstance(self.resources.senses, SenseModel):
            if self.sense not in {None, "consensus"} or self.expansion == "similar":
                raise ValueError("Этот вариант эксперимента требует полных лингвистических ресурсов")
        elif (self.sense in {"vectors", "consensus"} or self.expansion == "similar") and self.resources.senses.vectors is None:
            raise ValueError("Для выбранного метода нужна модель RusVectōrēs")

    def candidates(self, token):
        if self.expansion == "none" or token.pos not in VERBAL:
            return None, ()
        if families := self.resources.seeds.get(token.key):
            return "pymorphy3", families
        if self.expansion == "similar":
            return "rusvectores", self.resources.similar.get(token.key, ())
        if self.expansion in {"wordnet", "broad"}:
            return "ruwordnet", self.resources.synonyms.get(token.key, ())
        return None, ()

    def analyze(self, words, starts, actions, stems, *, text=""):
        return Sentence(self, words, starts, actions, stems, text)


class Sentence:
    def __init__(self, analyzer, words, starts, actions, stems, text):
        self.analyzer, self.words, self.starts, self.stems = analyzer, words, starts, stems
        self.actions, self.positions, self.extra = actions, list(actions), {}
        self.tokens = tuple(map(analyzer.resources.read, words))
        self.frames = ()
        if analyzer.grammar != "off":
            frames = analyzer.resources.grammar.match(
                tuple(words), tuple(starts), tuple(t.lemma for t in self.tokens), tuple(t.pos for t in self.tokens)
            )
            self.frames = tuple(f for f in frames if analyzer.grammar == "all" or
                                (f.source == "yargy") == (analyzer.grammar == "project"))
        self.connectors = {i for frame in self.frames for i in range(frame.start, frame.end)}
        if analyzer.patterns:
            self.connectors.update(i for i, word in enumerate(words) if word in LINKS or COLLECTION.fullmatch(word))
        for pos, token in enumerate(self.tokens):
            if actions[pos] or pos in self.connectors:
                continue
            source, families = analyzer.candidates(token)
            if families:
                self.extra[pos] = source, families
                # Временная позиция для поиска. Выбор семейства происходит только с известным объектом.
                self.positions[pos] = Action(pos, "", "")
        self.links = SentenceLinks(self, text) if analyzer.clauses else None
        self.clauses = ClauseRoles(self.links, outcomes=analyzer.outcomes) if self.links else None

    def reading(self, pos):
        if not self.analyzer.sense:
            return None, "off"
        model = self.analyzer.resources.senses
        return model.select(self.tokens[pos].key, neighbors(self.tokens, pos), self.analyzer.sense)

    def _select(self, pos, start, end, allowed=None):
        token = self.tokens[pos]
        if (self.analyzer.patterns and pos >= end and token.pos == "NOUN"
                and token.case in {"gent", "datv", "loct", "ablt"}):
            # «Макеты публикаций» содержат зависимое имя, а не поручение опубликовать макеты.
            return None
        source, families = self.extra[pos]
        choices = set(families)
        if source == "ruwordnet" and self.analyzer.sense:
            sense, _ = self.reading(pos)
            if sense:
                choices = {pair for pair in choices if sense in families[pair]}
        if allowed is None:
            allowed = {key for pattern, _, _, key in core._object_index().get(self.stems[start], ())
                       if core._phrase_end(self.words, self.stems, start, pattern, True) == end}
        direct = {pair for pair in choices if pair[1] in allowed}
        if direct or (source != "pymorphy3" and self.analyzer.expansion != "broad"):
            choices = direct
        if len({role for role, _ in choices}) != 1:
            return None
        return Action(pos, *min(choices))

    def _local(self, start, end, allowed):
        local = nearest_action(self.words, self.starts, self.actions, start, end)
        if local:
            return local
        action = nearest_action(self.words, self.starts, self.positions, start, end, connectors=self.connectors)
        if action and action.position in self.extra:
            return self._select(action.position, start, end, allowed)
        return action

    def bindings(self, start, end, *, allowed=None):
        local = self._local(start, end, allowed)
        if self.links:
            return self.links.bindings(start, end, local)
        return (local,) if local else ()

    def bind(self, start, end, *, allowed=None):
        choices = self.bindings(start, end, allowed=allowed)
        if allowed:
            return next((a for a in choices if a.key in allowed), next(iter(choices), None))
        return next(iter(choices), None)

    def contextual_matches(self, field, named_products, activities):
        from .object_patterns import contextual_matches
        yield from contextual_matches(self, field, named_products, activities)

    def _sense_check(self, result, match, action):
        positions = {action.position} if action else set()
        if match[0] == "software_development":
            for i in range(match[2], match[3]):
                senses = self.analyzer.resources.senses.counts.get(self.tokens[i].key, {})
                if DIGITAL.intersection(senses):
                    positions.add(i)
        for pos in sorted(positions):
            sense, source = self.reading(pos)
            if not sense:
                continue
            result.setdefault("senses", []).append((self.words[pos], sense, source))
            if (self.links and self.tokens[pos].lemma == "приложение" and action
                    and action.role in {"create", "change"}):
                # Сохраняем мнение RuSemCor, но учитываем явную функцию приложения.
                if self.links.data_operation(pos):
                    result["object_context"] = "data_processing"
                    continue
                if self.links.service_operation(pos):
                    result["object_context"] = "digital_service"
                    continue
            predicate = action and pos == action.position
            adjacent = self.links and (pos + 1 == match[2] or pos == match[3])
            explicit = match[3] - match[2] > 1 or result.get("binding") or adjacent
            if self.analyzer.patterns and predicate and pos not in self.extra and explicit:
                # У «организации конференции» уже есть явное дополнение. Сохраняем мнение модели в диагностике.
                continue
            if (predicate and sense in NON_WORK) or (not predicate and sense not in DIGITAL):
                set_grade(result, Grade.OTHER_ROLE, "incompatible_sense")
                return

    def _background(self, pos, field, frame):
        """В описании настоящее время может относиться к регулярной работе заказчика."""
        token = self.tokens[pos]
        if token.pos in {"PRTF", "GRND"} or (token.pos == "VERB" and token.tense == "past"):
            return "described_or_completed"
        if self.analyzer.patterns and token.pos == "INFN":
            # В перечне после «это поможет ...» выгодоприобретатель сохраняется через запятые.
            for i in range(pos - 1, -1, -1):
                if self.words[i] in TEAM or self.words[i] in {"но", "затем"}:
                    break
                if self.tokens[i].lemma in {"помочь", "позволить", "позволять"}:
                    return "purpose_of_output"
        if not self.analyzer.cautious or field != "description" or token.pos == "INFN" or frame:
            return None
        before = self.words[self.starts[pos]:pos]
        if not any(w.startswith(CONTEXT_MARKERS["responsibility"]) for w in before):
            return "unassigned_activity"
        return None

    def _frame(self, pos, end):
        if self.analyzer.grammar in {"all", "constructicon"} and self.tokens[pos].pos == "INFN":
            tail = self.analyzer.resources.grammar.after_object(self.words, self.starts, max(pos + 1, end))
            if tail:
                return tail
        return next((f for f in self.frames if f.end == pos and f.kind != "quantity"), None)

    def _check_extra(self, result, pos, frame, match, field, kind, kwargs):
        result["action_source"] = self.extra[pos][0]
        result["action_lemma"] = self.tokens[pos].lemma
        if rejection := self._background(pos, field, frame):
            if self.analyzer.cautious and kind == "product":
                # Слабая дополнительная связь не должна перечеркнуть независимое название результата.
                fallback = assess(self.words, self.starts, match, field, kind, **dict(kwargs, action=None))
                if fallback["accepted"]:
                    fallback["ignored_action"] = self.words[pos]
                    return fallback
            if result["accepted"]:
                set_grade(result, Grade.OTHER_ROLE, rejection)
        return result

    def _apply_modality(self, result, words, pos, frame, match, action):
        if frame:
            result["construction"] = frame.source, frame.kind
            if result["accepted"] and action and (frame.kind != "future" or action.role == "reuse"):
                if self.starts[pos] < frame.start < pos and self.words[frame.start - 1] in EXTERNAL_SUBJECTS:
                    set_grade(result, Grade.OTHER_ROLE, "external_actor")
                else:
                    set_grade(result, FRAME_GRADE[frame.kind], frame.kind)
        if self.analyzer.patterns and result["accepted"]:
            signal = cue(words, self.starts, match, action, boundary=self.clauses.boundaries[pos] if self.clauses else 0)
            if signal and (signal[0] < 0 or not frame):
                set_grade(result, *signal)
            if action and self.tokens[pos].pos == "INFN" and pos and self.words[pos - 1] == "как":
                set_grade(result, Grade.OTHER_ROLE, "explained_action")

    def _assess_span(self, words, starts, match, field, kind, action, options):
        """Не переносим контекст законченного оборота на возобновившееся задание."""
        pos = action.position if action else match[2]
        boundary = self.clauses.boundaries[pos] if self.clauses else 0
        after = max(match[3], pos + 1)
        if self.clauses and after < len(words) and starts[after] == after and words[after] == "не":
            # «Разработать сайт, не предусматривающий регистрацию» — ограничение на свойство.
            words, starts = words[:after], starts[:after]
        if not boundary or boundary > match[2]:
            return assess(words, starts, match, field, kind, **options)
        code, phrase, start, end, negative = match
        local = code, phrase, start - boundary, end - boundary, negative
        if action:
            options = dict(options, action=action._replace(position=pos - boundary))
        return assess(words[boundary:], [max(0, i - boundary) for i in starts[boundary:]],
                      local, field, kind, **options)

    def assess(self, words, starts, match, field, kind, **kwargs):
        action = kwargs.get("action")
        pos = action.position if action else match[2]
        frame = self._frame(pos, match[3])
        original = words
        if frame and frame.kind == "required" and words[pos - 1] == "не":
            words = words[:frame.start] + ["нужно"] * (pos - frame.start) + words[pos:]
        result = self._assess_span(words, starts, match, field, kind, action, kwargs)
        if action and pos in self.extra:
            result = self._check_extra(result, pos, frame, match, field, kind, kwargs)
            if "ignored_action" in result:
                return result
        if action:
            first, last = min(match[2], pos), max(match[3], pos + 1)
            if self.links and (link := self.links.reasons.get((match[2], match[3], pos))):
                result["binding"] = link
                result["matched_text"] = " ".join(original[first:last])
            if pos in self.extra or (kind == "activity" and match[2] <= pos < match[3]):
                result["matched_text"] = " ".join(original[first:last])
            if any(f.kind == "quantity" and first < f.start and f.end < last for f in self.frames):
                result["quantity"] = True
        self._apply_modality(result, words, pos, frame, match, action)
        if self.clauses:
            self.clauses.check(result, match, action)
        if self.analyzer.outcomes and result["accepted"]:
            from .outcomes import check_use
            check_use(self, result, match, action)
        if result["accepted"] and self.analyzer.sense:
            self._sense_check(result, match, action)
        return result
