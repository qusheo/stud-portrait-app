"""Область действия поручения, намерения, отрицания и указания исполнителя."""
import re

from . import core
from .activity import Grade
from .context import adjective_like, task_start
from .lexicon import ACTION_LINK_WORDS, ACTION_WINDOW, EXTERNAL_AGENTS, EXTERNAL_SUBJECTS

# Семейства Русского Конструктикона. Формы и границы контекста заданы для эксперимента.
# 1216, 1217, 2118, 2119. У 115 «должно быть, …» запятая отделяет предположение.
OBLIGATION = r"(?:надо|нужно|необходимо|долж(?:ен|на|но|ны)|обязан[аоы]?|следует)"
# 481, 1266, 278, 819. Возможность сама по себе не подтверждает поручение.
OPTIONAL = re.compile(r"\b(?:можно|при (?:необходимости|желании|возможности|условии)|в случае если)\b")
# 970, 1311, 1312 и проектные формулировки назначения результата.
PURPOSE = re.compile(r"\b(?:с целью|в целях|для того чтобы|позвол\w+|предназначен\w*|даст возможность)\b")
FUTURE = re.compile(r"\bв (?:дальнейшем|будущем|последующем)\b")  # 797
# Остальные модальные формы и роли добавлены по смыслу полей проекта.
ASSIGNMENT = r"(?:требуется|требуются|предстоит|поручено|потребуется)"
PLAN = r"(?:планиру\w+|предполага\w+|намерен[аоы]?|предусмотр\w+|предусматрива\w+|включа\w+(?: в себя)?)"
REQUIRED = re.compile(rf"\b(?:{OBLIGATION}|{ASSIGNMENT})\b")
INTENDED = re.compile(rf"\b{PLAN}\b")
# 1218, 1244, 1245, 2029, 864, 2112. У 21 и 410 особая область отрицания.
NEGATIVE = re.compile(rf"\b(?:не (?:{OBLIGATION}|{ASSIGNMENT}|{PLAN}|будет|будут)|нельзя|запрещено|без$|вместо)\b")
NEGATIVE_TAIL = re.compile(r"^(?:(?:в проекте|в задачи|в планах) )?(?:не (?:входит|нуж\w+)|исключ\w+)\b")
COMPLETE = re.compile(r"\b(?:уже|ранее)\b")
EXTERNAL = EXTERNAL_SUBJECTS | EXTERNAL_AGENTS | {
    "заказчик", "партнеры", "заказчику", "партнеру", "заказчикам", "партнерам", "педагогам", "пользователям",
    "сотрудникам", "учителям", "организации", "фонду", "библиотеке", "школе",
}
TEAM = {"студент", "студенты", "студентам", "студентами", "команда", "команде", "исполнителю", "исполнители"}
COLLECTION = re.compile(r"(?:сери[яиюй]|цикл[аы]?|набор[аы]?|комплект[аы]?|пакет[аы]?|несколько|пару)")
BOUNDARY = {"а", "но", "затем", "однако", "зато", "который", "которая", "которые", "которое"}
PREPOSITIONS = {"о", "об", "из", "в", "на", "за", "для", "с", "от", "по", "при", "у", "к", "через", "без", "вместо"}
LINKS = ACTION_LINK_WORDS | {"вправе", "намерены", "намерена", "намерен", "предполагается", "обязан", "обязаны"}


def _context(words, starts, start, end, boundary):
    left = max(boundary, starts[start], start - ACTION_WINDOW, task_start(words, start))
    actions = core.action_index(core.stem)
    for i in range(start - 1, left - 1, -1):
        other = words[i] not in EXTERNAL and core.stem(words[i]) in actions and not adjective_like(words[i])
        if words[i] in BOUNDARY or other:
            left = i + 1
            break
    right = end
    while right < min(len(words), end + ACTION_WINDOW) and starts[right] == starts[end - 1]:
        if words[right] in BOUNDARY or words[right] in {"и", "или", "либо"}:
            break
        right += 1
    return words[left:start], words[end:right]


def cue(words, starts, match, action, *, boundary=0):
    """Маркер относится к паре целиком. В обратном порядке модальность бывает внутри пары."""
    start, end = match[2:4]
    pos = action.position if action else start
    if starts[start] != starts[pos]:
        # Уточнение «сайт, созданный ранее, потребуется наполнить» описывает только объект.
        start = pos
    before, after = _context(words, starts, min(start, pos), max(end, pos + 1), boundary)
    prefix = " ".join(before + words[start:pos])
    suffix = " ".join(after)
    if NEGATIVE.search(prefix) or (suffix.startswith("не ") and NEGATIVE.match(suffix)) or NEGATIVE_TAIL.match(suffix):
        return Grade.EXCLUDED, "negated"
    if OPTIONAL.search(prefix) or OPTIONAL.match(suffix):
        return Grade.AUXILIARY, "optional_task"
    if PURPOSE.search(prefix):
        return Grade.OTHER_ROLE, "purpose_of_output"
    if not action:
        return None
    if COMPLETE.search(prefix) or COMPLETE.match(suffix):
        return Grade.OTHER_ROLE, "completed_action"
    if action.role == "reuse" and (FUTURE.search(prefix) or FUTURE.match(suffix)):
        return Grade.OTHER_ROLE, "future_use"
    required = REQUIRED.search(prefix) or REQUIRED.match(suffix)
    intended = INTENDED.search(prefix) or INTENDED.match(suffix)
    if required or intended:
        actors = {word for i, word in enumerate(before) if not i or before[i - 1] not in PREPOSITIONS}
        if actors & EXTERNAL and not actors & TEAM:
            return Grade.OTHER_ROLE, "external_actor"
        return (Grade.DIRECT, "required_task") if required else (Grade.SUPPORTED, "intended_task")
    return None
