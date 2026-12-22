"""Дополнительные связи внутри именной группы, однородного ряда и обособленного оборота."""
from . import core
from .context import COORDINATORS
from .lexicon import (
    ACTION_COMPANIONS, ACTION_LINK_WORDS, ASSIGNMENT_WORDS, CONCEPT_LEMMAS, DATA_OPERATIONS,
    COMPUTATION_VERBS, COMPUTED_MEASURES, INSERTED_PREPOSITIONS, PARTNER_SUBJECTS, RELATIVE_HEADS,
    SERVICE_OPERATIONS, TEAM_SUBJECTS,
)
from .modality import COLLECTION

# Расширенный поиск разрешён только для распознанной конструкции.
MAX_DEPENDENCY = 20
MAX_MODIFIERS = 6
MAX_PREDICATES = 4
MODIFIERS = {"ADJF", "PRTF", "NUMR", "ADVB"}
PREPOSITIONAL_CASES = {"gent", "datv", "loct", "ablt"}


class SentenceLinks:
    def __init__(self, sentence, text):
        self.words, self.starts = sentence.words, sentence.starts
        self.tokens, self.actions = sentence.tokens, sentence.actions
        self.connectors = sentence.connectors
        self.outcomes = sentence.analyzer.outcomes
        self.lemmas = tuple(t.lemma for t in self.tokens)
        self.list_start = None
        self.reasons = {}
        self.parentheses = set()
        self.closing = set()
        if "(" in text or ")" in text or (self.outcomes and ":" in text):
            previous = 0
            for i, match in enumerate(core.TOKEN.finditer(text)):
                gap = text[previous:match.start()]
                if ":" in gap and self.list_start is None:
                    self.list_start = i
                if "(" in gap or ")" in gap:
                    self.parentheses.add(i)
                if ")" in gap:
                    self.closing.add(i)
                previous = match.end()

    def data_operation(self, pos):
        """Ищем операцию именно в определении объекта, не в следующем задании команды."""
        start = pos + 1
        limit = min(len(self.words), start + MAX_DEPENDENCY)
        if start >= limit or self.starts[start] != start or not self._relative(start, limit):
            return None
        if self.lemmas[start] != "который" and self.tokens[start].pos != "PRTF":
            return None
        predicate = None
        for i in range(start, limit):
            if self.words[i] in {"не", "без", "но", "а", "затем"} or self.lemmas[i] in TEAM_SUBJECTS:
                return None
            computation = self.outcomes and self.lemmas[i] in COMPUTATION_VERBS
            if self.starts[i] == i and i != start and not computation and self.lemmas[i] not in DATA_OPERATIONS:
                return None
            if self.tokens[i].case == "nomn" and self.lemmas[i] in PARTNER_SUBJECTS:
                return None
            if computation or self.lemmas[i] in DATA_OPERATIONS:
                predicate = i
            elif predicate and self._modifiers(predicate + 1, i):
                if self.lemmas[predicate] in COMPUTATION_VERBS:
                    if self.lemmas[i] in COMPUTED_MEASURES:
                        return predicate, i
                elif self.words[i] in {"данные", "данных"} or self.lemmas[i] in CONCEPT_LEMMAS["data"]:
                    return predicate, i
        return None

    def service_operation(self, pos):
        """«Приложение, в котором можно записаться» содержит признак цифрового сервиса."""
        start = pos + 1
        if self.words[start:start + 2] not in (["в", "котором"], ["на", "котором"]) or self.starts[start] != start:
            return False
        for i in range(start + 2, min(len(self.words), start + MAX_DEPENDENCY)):
            if self.starts[i] != start or self.words[i] in {"не", "без"}:
                break
            if self.lemmas[i] in SERVICE_OPERATIONS and self.tokens[i].pos in {"INFN", "VERB"}:
                return True
        return False

    def _predicate(self, pos):
        if self.lemmas[pos] in PARTNER_SUBJECTS and self.tokens[pos].case in PREPOSITIONAL_CASES:
            return False
        return bool(self.actions[pos]) or self.lemmas[pos] in ACTION_COMPANIONS

    def _attribute(self, pos):
        return (self.tokens[pos].pos in MODIFIERS or pos in self.connectors or self.lemmas[pos] == "комплекс"
                or self.words[pos].isdigit() or self.words[pos] in {"веб", "онлайн", "офлайн"})

    def _modifiers(self, start, end):
        """«Доступных и наглядных», «цикла из трёх коротких»."""
        if end - start > MAX_MODIFIERS:
            return False
        for i in range(start, end):
            if self.words[i] in COORDINATORS:
                if i == start or i + 1 == end or not (self._attribute(i - 1) and self._attribute(i + 1)):
                    return False
            elif self.words[i] == "из" and i > start and COLLECTION.fullmatch(self.words[i - 1]):
                continue
            elif self.tokens[i].pos == "NPRO" and self.tokens[i].case == "datv" and i > start:
                continue
            elif not self._attribute(i):
                return False
        return True

    def _inserted(self, start, end):
        """Не пропускаем целевые инфинитивы или произвольную последовательность существительных."""
        if start >= end or self.words[start] not in INSERTED_PREPOSITIONS:
            return False
        if self.words[start:start + 2] in (["в", "рамках"], ["на", "основе"], ["по", "результатам"]):
            if end - start <= 2 or self.tokens[end - 1].case == "gent":
                return False
        noun = False
        for i in range(start + 1, end):
            token = self.tokens[i]
            if token.pos in {"NOUN", "NPRO"}:
                if self._predicate(i) or (not token.cases & PREPOSITIONAL_CASES and not self._attribute(i)):
                    return False
                noun = True
            elif token.pos == "PREP":
                if noun and self.words[i] == "для" and self.tokens[i - 1].pos in {"ADJF", "PRTF"}:
                    noun = False  # «для музея доступный для посетителей сайт»
                elif noun or self.words[start] not in {"вместе", "совместно"}:
                    return False
            elif not (self._attribute(i) or self.words[i] in COORDINATORS):
                return False
        return noun

    def _left(self, start):
        limit = max(0, start - MAX_DEPENDENCY)
        edge = self.starts[start]
        # У «для школы, в которой учатся дети, новый сайт» согласованные определения
        # относятся к сайту, а вся вставка — к получателю.
        if edge > limit and self._modifiers(edge, start):
            relative = self.starts[edge - 1]
            if relative > limit and self._relative(relative, edge):
                start = relative
            elif (relative > limit and self._inserted(relative, edge)
                  and self._predicate(relative - 1) and not self.parentheses.intersection({relative, edge})):
                return relative - 1, "inserted_group"
        if self.starts[start] == start and start == edge:
            return None
        for pos in range(start - 1, limit - 1, -1):
            if not self._predicate(pos):
                if self.tokens[pos].pos in {"VERB", "INFN", "GRND"} and pos not in self.connectors:
                    break
                continue
            if self.starts[pos] != self.starts[start - 1] or start in self.parentheses:
                break
            if self._modifiers(pos + 1, start):
                return pos, "modifiers"
            if self._inserted(pos + 1, start):
                return pos, "inserted_group"
            if (self.actions[pos] and self.actions[pos].role == "content" and pos + 1 < start
                    and self.tokens[pos + 1].case == "ablt" and self._modifiers(pos + 2, start)):
                return pos, "instrument"
            if (start > pos + 2 and self.tokens[pos + 1].case == "datv"
                    and self._modifiers(pos + 2, start)):
                return pos, "recipient"
            break
        return None

    def _relative(self, start, end):
        return (self.tokens[start].pos == "PRTF"
                or any(lemma in RELATIVE_HEADS for lemma in self.lemmas[start:min(end, start + 3)]))

    def _after_object(self, end):
        """«Сайт, которым пользуются …, нужно доработать» и «сайт для заявок нужно создать»."""
        if end >= len(self.words):
            return None
        limit = min(len(self.words), end + MAX_DEPENDENCY)
        pos = end
        relative = self.starts[pos] == pos and self._relative(pos, limit)
        if relative:
            # «Сайт, который студенты должны наполнить» — объект глагола внутри оборота.
            if (self.lemmas[pos] == "который" and self.tokens[pos].case in {"nomn", "accs"}
                    and pos + 1 < limit and self.tokens[pos + 1].tense != "past"
                    and self.words[pos + 1] not in {"уже", "ранее"}):
                pos += 1
            else:
                while pos < limit and self.starts[pos] == end:
                    pos += 1
                if pos == limit or not (self.words[pos] in ASSIGNMENT_WORDS or self.lemmas[pos] in TEAM_SUBJECTS):
                    return None
        elif self.words[pos] in {"для", "по", "с"}:
            while pos < limit and self.starts[pos] == self.starts[end - 1] and self.words[pos] not in ASSIGNMENT_WORDS:
                if self.tokens[pos].pos in {"INFN", "VERB"}:
                    return None
                pos += 1
            if pos == limit or self.words[pos] not in ASSIGNMENT_WORDS:
                return None
        else:
            return None
        first = pos
        while pos < limit and self.starts[pos] == self.starts[first]:
            if self.actions[pos]:
                if self.tokens[pos].pos in {"INFN", "PRTS", "VERB"}:
                    return pos, "relative_clause" if relative else "object_purpose"
                break
            if self.words[pos] not in ACTION_LINK_WORDS and self.lemmas[pos] not in TEAM_SUBJECTS:
                break
            pos += 1
        return None

    def _coordinated(self, pos, direction):
        """Предикаты разделены союзом или запятой. Переход через чужое дополнение запрещён."""
        for _ in range(MAX_PREDICATES - 1):
            other = pos + direction
            if not 0 <= other < len(self.words):
                break
            if self.words[other] in COORDINATORS:
                other += direction
                if direction < 0 and other > 1 and self.tokens[other].case in PREPOSITIONAL_CASES:
                    # «Разработать, согласовать с заказчиком и передать ему комплект».
                    head = self.starts[other]
                    if self.lemmas[head] in ACTION_COMPANIONS and self._inserted(head + 1, other + 1):
                        other = head
            elif self.starts[pos] == self.starts[other]:
                break
            if not 0 <= other < len(self.words) or not self._predicate(other):
                break
            if self.tokens[pos].pos != self.tokens[other].pos:
                break
            if self.tokens[other].pos == "NOUN" and not self._same_case(pos, other):
                break
            if other and self.words[other - 1] in {"не", "без", "вместо"}:
                break
            yield other
            pos = other

    def _same_case(self, first, second):
        a, b = self.tokens[first], self.tokens[second]
        return bool(a.cases & b.cases) or a.case == b.case

    def _object_list(self, start):
        """Общий глагол у «собрать тексты и фото» при совпадающем падеже дополнений."""
        if self.starts[start] in self.parentheses:
            return None
        i = start - 1
        while i > 0 and self._attribute(i) and self.starts[i] == self.starts[start]:
            i -= 1
        if i < 1:
            return None
        if self.words[i] in COORDINATORS:
            i -= 1
        elif self.starts[i] == self.starts[start]:
            return None
        if i < 0:
            return None
        if self.tokens[i].pos != "NOUN" or self._predicate(i):
            return None
        if not self._same_case(start, i):
            return None
        previous = self._left(i)
        if not previous or not self.actions[previous[0]]:
            return None
        pos = previous[0]
        if self.tokens[pos].pos == "NOUN" and "gent" not in self.tokens[start].cases:
            return None  # «Программа подготовки координатора, шаблоны…» — перечислены продукты.
        return pos, "shared_predicate"

    def _find(self, start, end):
        before = self.words[start - 1] if start else ""
        if start > 1 and before == "а" and self.starts[start - 1] == start - 1:
            clause = self.starts[start - 2]
            for i in range(start - 2, clause, -1):
                if self.words[i] == "не" and self.actions[i - 1] and self.actions[i - 1].role == "create":
                    return i - 1, "corrected_object"
        if before in {"на", "в", "через", "из", "для", "по", "о", "об", "к", "с", "со", "среди"}:
            if before != "из" or start < 2 or not COLLECTION.fullmatch(self.words[start - 2]):
                return None
        return self._after_object(end) or self._left(start) or self._object_list(start)

    def _record(self, start, end, pos, reason):
        # Для действия в индексе хранится вся пара, для продукта — только именная группа.
        self.reasons[start, end, pos] = reason
        self.reasons[min(start, pos), max(end, pos + 1), pos] = reason
        return self.actions[pos]

    def bindings(self, start, end, local):
        if local and local.position < start and self.lemmas[local.position] in PARTNER_SUBJECTS:
            if self.tokens[local.position].case in PREPOSITIONAL_CASES:
                local = None
        found = (local.position, None) if local else self._find(start, end)
        if not found:
            return ()
        pos, reason = found
        linked = [local] if local else []
        if not local and self.actions[pos]:
            linked.append(self._record(start, end, pos, reason))
        if reason != "shared_predicate":
            for other in self._coordinated(pos, -1 if pos < start else 1):
                if self.actions[other]:
                    linked.append(self._record(start, end, other, "shared_object"))
        # У готового сайта возможны две связи: его передаёт партнёр, а наполняют студенты.
        if local and local.position < start and (right := self._after_object(end)):
            other, reason = right
            linked.append(self._record(start, end, other, reason))
            linked.extend(self._record(start, end, i, "shared_object")
                          for i in self._coordinated(other, 1) if self.actions[i])
        return tuple(linked)
