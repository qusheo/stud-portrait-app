"""Области действия отрицания, чужого поручения и назначения продукта внутри предложения."""
from .activity import Grade, set_grade
from .dependencies import MAX_DEPENDENCY
from .lexicon import (
    ASSIGNMENT_WORDS, CAPABILITY_LEMMAS, DIGITAL_MEDIA, EVENT_HEADS, OUTPUT_HEADS, PARTNER_SUBJECTS,
    RELATIVE_HEADS, SUBSEQUENT_USE_MARKERS, TEAM_SUBJECTS,
)

# Слова-связки ограничены текущей частью предложения. Область сохраняется через перечень.
DENIAL = ("предусматр", "предусмотр", "предполага", "планиру", "требу", "включа", "вход", "нуж", "долж")
RESET = {"но", "однако", "затем", "отдельно", "далее"}
ASSIGNED_ELSEWHERE = {"выполнить", "выполнять", "провести", "подготовить", "осуществить", "взять"}
NOMINAL_ROLES = {"source_material", "object_of_specification", "listed_subject"}
SUBJECT_WINDOW = 6


class ClauseRoles:
    def __init__(self, links, *, outcomes=False):
        self.outcomes = outcomes
        self.words, self.starts = links.words, links.starts
        self.tokens, self.lemmas = links.tokens, links.lemmas
        self.actions = links.actions
        self.list_start = links.list_start
        self.parentheses, self.closing = links.parentheses, links.closing
        self.roles, self.boundaries = self._roles()

    def _subject(self, i):
        """Получатель с предлогом («для фонда») не является исполнителем."""
        token, lemma = self.tokens[i], self.lemmas[i]
        specialist = self.outcomes and lemma in {"врач", "психолог", "лектор", "экскурсовод", "инструктор"}
        if not specialist and lemma not in TEAM_SUBJECTS and lemma not in PARTNER_SUBJECTS:
            return None
        if token.case not in {"nomn", "datv"} or (i and self.tokens[i - 1].pos == "PREP"):
            return None
        for j in range(i + 1, min(len(self.words), i + SUBJECT_WINDOW + 1)):
            if self.starts[j] != self.starts[i]:
                break
            if self.words[j] in ASSIGNMENT_WORDS or self.tokens[j].pos == "VERB":
                if self.tokens[j].pos == "VERB" and self.lemmas[j] in {"просить", "предложить", "поручить", "приглашать"}:
                    return None
                if lemma == "организация" and j > i + 1 and self.tokens[i + 1].case == "gent":
                    return None  # «Организация встречи входит в задачи».
                return "team" if lemma in TEAM_SUBJECTS else "external_actor"
        return None

    def _at_event(self, i):
        """«На встрече, где проведут опрос» описывает ход работы с тем же исполнителем."""
        start = self.starts[i]
        if self.words[start] not in {"на", "где", "во", "в"}:
            return False
        head = max(self.starts[start - 1], start - SUBJECT_WINDOW - 2)
        return any(lemma in EVENT_HEADS for lemma in self.lemmas[head:start])

    def _passive_output(self, i):
        """Отличаем «который будет создан» от «который будет собирать заявки»."""
        if self.tokens[i].pos != "PRTS" or self.words[i - 1] not in {"будет", "будут"}:
            return False
        return bool(self.actions[i] and self.actions[i].role in {"create", "change"})

    def _role_start(self, i):
        word, lemma = self.words[i], self.lemmas[i]
        previous = self.lemmas[i - 1] if i else ""
        following = self.words[i + 1] if i + 1 < len(self.words) else ""
        if (word == "без" and i + 1 < len(self.words) and self.actions[i + 1]
                and self.tokens[i + 1].pos == "NOUN"):
            return "without_action"
        if word == "не" and following.startswith(DENIAL) and previous != "нельзя":
            return "negated"
        if word == "как" and (self.starts[i] == i or previous in {"то", "про", "о"}):
            return "explained_action"
        if word in SUBSEQUENT_USE_MARKERS or lemma in CAPABILITY_LEMMAS:
            return "purpose_of_output"
        if (i and self.starts[i] == i and self.tokens[i].pos == "PRTF"
                and previous in PARTNER_SUBJECTS):
            return "relative_clause"
        if lemma in RELATIVE_HEADS and i - self.starts[i] <= 2 and self.starts[i] > 0:
            return None if self._at_event(i) else "relative_clause"
        if lemma == "возможность" or (lemma == "необходимость" and previous in {"снимать", "снять", "устранить", "исключить"}):
            return "purpose_of_output"
        if word == "чтобы" and self.words[max(0, i - 2):i] != ["вместо", "того"]:
            if self.outcomes and i + 1 < len(self.tokens) and self.tokens[i + 1].pos == "INFN":
                # «Использовать данные, чтобы создать сайт» задаёт работу тому же исполнителю.
                verb = next((t for t in reversed(self.tokens[max(0, i - MAX_DEPENDENCY):i])
                             if t.pos in {"INFN", "VERB"}), None)
                if verb and verb.pos == "INFN" and verb.lemma in {"использовать", "применить", "взять"}:
                    return None
            return "purpose_of_output"
        if lemma == "функция" and following.startswith(("котор", "сайт", "приложен", "сервис", "бот", "платформ")):
            return "automated_function"
        if i and previous in {"описание", "план", "график", "схема", "инструкция", "концепция"} and (
                self.tokens[i].case == "gent" or word in {"для", "по", "о"}):
            if self.actions[i] or word in {"для", "по", "о"} or lemma in DIGITAL_MEDIA or lemma == "проект":
                return "object_of_specification"
        if i >= 2 and self.words[i - 2:i] in (["на", "основе"], ["по", "результатам"]):
            if self.actions[i] or (self.starts[i - 2] == i - 2 and lemma in {"опрос", "интервью", "исследование", "анкетирование"}):
                return "source_material"
        if word in {"для", "о", "об"} and previous in {"инструмент", "инструкция", "памятка", "справочник"}:
            return "subject_of_material" if self.outcomes else "purpose_of_output"
        if lemma in {"список", "перечень", "каталог"} and i + 1 < len(self.words) and self.tokens[i + 1].case == "gent":
            return "listed_subject"
        return None

    def _resumes_main_task(self, i):
        """Сверяем инфинитив после запятой с главным поручением и с глаголами внутри оборота."""
        if not i or self.starts[i] != i:
            return False
        pos = i
        if self.words[i] in {"и", "а"}:
            pos += 1
            if pos < len(self.words) and self.words[pos] == "также":
                pos += 1
        if pos >= len(self.words) or self.tokens[pos].pos != "INFN":
            return False
        limit = max(0, i - MAX_DEPENDENCY)
        head = next((j for j in range(i - 1, limit - 1, -1)
                     if j - self.starts[j] <= 2 and (self.lemmas[j] in RELATIVE_HEADS
                     or self.words[j] == "как" or self.tokens[j].pos == "PRTF")), None)
        if head is None or not self.starts[head]:
            return False
        inner = [t for t in self.tokens[head:i] if t.pos == "INFN"]
        if pos == i:
            return not inner and (self.tokens[head].pos == "PRTF" or any(t.tense == "past" for t in self.tokens[head:i]))
        # «Будет собирать, проверять, а также проводить» продолжает перечисление функций.
        if inner and self.tokens[pos].aspect == inner[-1].aspect and self.words[i] == "а":
            return False
        return True

    def _restart(self, i, current):
        word = self.words[i]
        if word == "но" and self.words[i + 1:i + 2] == ["и"]:
            return False  # «Не только …, но и …» сохраняет исполнителя и назначение.
        if current == "without_action":
            if self.tokens[i].pos in {"VERB", "INFN", "PRTS"}:
                return True
            if self.actions[i] and self.tokens[i].pos == "NOUN" and "gent" not in self.tokens[i].cases:
                return True
        if (current == "subject_of_material" and self.tokens[i].pos == "INFN"
                and i and self.words[i - 1] in {"и", "или", "либо"}):
            return True
        if current == "relative_clause" and self._passive_output(i):
            return True
        if word in {"затем", "далее", "отдельно"} and current == "external_actor":
            return False
        if word in RESET or (word == "а" and self.words[i + 1:i + 2] != ["также"]):
            return True
        if (word in ASSIGNMENT_WORDS or word == "достаточно") and i == self.starts[i]:
            return True
        if word in ASSIGNMENT_WORDS and current in {"relative_clause", "listed_subject", "object_of_specification"}:
            return True
        if current in NOMINAL_ROLES:
            if self.tokens[i].pos in {"VERB", "INFN", "PRTS"} and self.actions[i]:
                return True
            return i == self.starts[i] and current != "listed_subject"
        if current == "negated" and i and self.starts[i] == i:
            prev = self.starts[i - 1]
            return prev + 1 < i and self.words[prev] == "не" and self.tokens[prev + 1].pos == "PRTF"
        if current in {"relative_clause", "purpose_of_output", "external_actor", "explained_action", "subject_of_material"}:
            return self._resumes_main_task(i)
        return False

    def _closing_role(self, i):
        """«Разработка … не предусмотрена», «обработку … возьмёт на себя партнёр»."""
        if not i or self.tokens[i - 1].pos not in {"NOUN", "NPRO", "ADJF"}:
            return None
        if self.words[i] == "не" and i + 1 < len(self.words) and self.words[i + 1].startswith(DENIAL):
            return None if self.starts[i] == i else "negated"
        if self.lemmas[i] in ASSIGNED_ELSEWHERE and self.tokens[i].pos == "VERB":
            start = i + 3 if self.words[i + 1:i + 3] == ["на", "себя"] else i + 1
            for j in range(start, min(i + SUBJECT_WINDOW, len(self.words))):
                if self.starts[j] != self.starts[i] or self.tokens[j].pos not in {"NOUN", "ADJF"}:
                    break
                if self.tokens[j].pos == "NOUN":
                    if self.lemmas[j] in PARTNER_SUBJECTS and self.tokens[j].case == "nomn":
                        return "external_actor"
                    break
        return None

    def _roles(self):
        roles, boundaries = [], []
        current, boundary = None, 0
        outer = []
        for i in range(len(self.words)):
            if i in self.closing and outer:
                current, boundary = outer.pop()
            elif i in self.parentheses:
                outer.append((current, boundary))
            if (current and self._restart(i, current)) or (not current and self.words[i] == "отдельно"):
                current, boundary = None, i
            subject = self._subject(i)
            if subject == "team":
                if current:
                    boundary = i
                current = None
            elif subject == "external_actor" and current not in {"negated", "explained_action"}:
                current = subject
            marker = self._role_start(i)
            if marker and (not current or marker == "negated" or current == "subject_of_material"):
                current = marker
            if closing := self._closing_role(i):
                for j in range(i - 1, max(boundary, i - MAX_DEPENDENCY) - 1, -1):
                    if self.words[j] in RESET | {"а"} or self.tokens[j].pos in {"VERB", "INFN"}:
                        break
                    roles[j] = closing
            roles.append(current)
            boundaries.append(boundary)
        return roles, boundaries

    def _content_list(self, start):
        """Перечень форматов уточняет явно заказанный комплект контента."""
        first = self.list_start
        if first is None or start < first or not {"контент", "медиаматериал"}.intersection(self.lemmas[:first]):
            return False
        if {"пример", "ссылка", "чужой", "готовый", "источник", "существующий", "использование"}.intersection(
                self.lemmas[:start]):
            return False
        return not any(t.pos in {"INFN", "VERB"} for t in self.tokens[:start])

    def _named_output(self, start, role, field):
        """Серия как результат проекта и публикация в рамках события."""
        left = max(self.starts[start], start - SUBJECT_WINDOW)
        words, lemmas = self.words[left:start], self.lemmas[left:start]
        if any(w in {"готовый", "готовых", "существующих", "не", "без", "уже"} for w in words):
            return False
        if self.outcomes and not role and field == "desired_product" and self._content_list(start):
            return True
        if not role and OUTPUT_HEADS.intersection(lemmas) and "стать" in lemmas:
            return True
        if role not in {None, "relative_clause"}:
            return False
        # «В рамках которого будет представлен ряд постов» обозначает результат.
        # «На котором будут опубликованы посты» сообщает лишь канал публикации.
        if role and self.words[self.starts[start]:self.starts[start] + 2] != ["в", "рамках"]:
            return False
        return any(self.words[j - 1] in {"будет", "будут"} and self.tokens[j].pos == "PRTS"
                   and self.lemmas[j] in {"представить", "опубликовать", "выпустить"}
                   for j in range(max(left, 1), start))

    def check(self, hit, match, action):
        start, end = match[2:4]
        pos = action.position if action else start
        role = self.roles[pos]
        product = hit["feature"].startswith("product:")
        if (product and hit["activity"] in {"content_creation", "video_production", "graphic_design"}
                and (hit["reason"] == "object_without_creation" or (hit["accepted"] and role == "relative_clause"))
                and self._named_output(start, role, hit["source"])):
            hit["evidence_type"] = "deliverable"
            set_grade(hit, Grade.SUPPORTED, "named_project_output")
            return
        if not hit["accepted"]:
            return
        if (product and not action and start >= 2 and self.words[start - 1] == "с"
                and self.lemmas[start - 2] in DIGITAL_MEDIA):
            role = "content_of_output"
        if (action and pos < end and hit.get("binding") != "corrected_object"
                and self.words[pos + 1:pos + 2] == ["не"] and pos + 2 < len(self.words)
                and self.words[pos + 2] not in {"только", "менее", "более", "меньше", "больше"}):
            role = "negated"
        if role:
            hit["clause_role"] = role
            excluded = role in {"negated", "without_action"}
            set_grade(hit, Grade.EXCLUDED if excluded else Grade.OTHER_ROLE, "negated" if excluded else role)
        elif (action and not product and hit.get("binding") == "shared_predicate"
              and self.tokens[pos].pos == "NOUN" and action.role not in {"create", "change"}
              and hit["reason"] in {"described_activity", "action_phrase"}):
            # При втором зависимом имени нет самостоятельного поручения. Сохраняем
            # пару, для нового класса требуется ещё одно свидетельство или модальность.
            set_grade(hit, Grade.UNCERTAIN, "inferred_nominal_action")
