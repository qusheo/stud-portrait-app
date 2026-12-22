"""Перевод зависимостей SyntaxNet и ролей FrameBank в позиции слов классификатора."""
from collections import defaultdict
from dataclasses import dataclass, field

from studportrait_classifier import core
from studportrait_classifier.operations import action_index, nearest_action

PREDICATES = {"VERB", "PRED"}
OBJECTS = {"obj", "dobj", "iobj", "obl", "nmod", "nsubjpass", "nsubj:pass"}
AGENTS = {"агенс", "агенс / каузатор", "каузатор", "эффектор", "говорящий"}
THEMES = {"результат", "тема", "содержание действия", "содержание высказывания", "содержание мысли"}


@dataclass
class Links:
    objects: dict = field(default_factory=lambda: defaultdict(set))
    actors: dict = field(default_factory=lambda: defaultdict(set))


def reference(text, item):
    """Проверяем существование каждого слова в оригинале, включая повторные вхождения."""
    positions = defaultdict(list)
    for i, match in enumerate(core.TOKEN.finditer(text)):
        positions[match[0].casefold()].append(i)

    def locate(label):
        word, _, number = label.partition("#")
        return positions[word.casefold()][int(number or 1) - 1]

    links = Links()
    nouns = set()
    for pair in item["links"]:
        pred = locate(pair.get("verb") or pair["noun"])
        if "noun" in pair:
            nouns.add(pred)
        links.objects[locate(pair["object"])].add(pred)
        links.actors[pred].update(locate(actor) for actor in pair.get("actors", ()))
    return links, nouns


def _positions(text, tokens):
    # Дефисные написания могут давать несколько слов на один токен MyStem.
    spans = list(core.TOKEN.finditer(text))
    pos = 0
    result = []
    for start, end, *_ in tokens:
        while pos < len(spans) and spans[pos].end() <= start:
            pos += 1
        matches = []
        i = pos
        while i < len(spans) and spans[i].start() < end:
            matches.append(i)
            i += 1
        result.append(matches)
    return result


def _governor(tokens, index):
    # Однородные объекты наследуют связь первого члена, не выходя из дерева предложения.
    seen = set()
    while index >= 0 and index not in seen and tokens[index][3] == "conj":
        seen.add(index)
        index = tokens[index][2]
    return index


def _dependency_links(tokens):
    for i, token in enumerate(tokens):
        if token[4] not in {"NOUN", "PROPN", "PRON", "ADJ"}:
            continue
        root = _governor(tokens, i)
        if root < 0:
            continue
        head, rel = tokens[root][2:4]
        if head < 0:
            continue
        if tokens[head][4] == "NOUN" and rel in {"dobj", "obj", "nmod"} and token[6] == "Gen":
            yield head, i, "noun"
        if tokens[head][4] not in PREDICATES:
            continue
        passive = tokens[head][5] == "Pass"
        if rel == "nsubj":
            yield head, i, "object" if passive else "actor"
        elif rel in {"agent", "obl:agent"} or (passive and token[6] == "Ins" and rel in OBJECTS):
            yield head, i, "actor"
        elif rel in OBJECTS:
            yield head, i, "object"


def _semantic_links(edges):
    for pred, arg, tag in edges:
        if not tag or tag == "non_rel":
            continue
        role = tag.casefold()
        if role in AGENTS or role.startswith("субъект "):
            yield pred, arg, "actor"
        elif "пациенс" in role or role in THEMES:
            yield pred, arg, "object"


def build_links(record, method):
    tokens = record["tokens"]
    offsets = _positions(record["text"], tokens)
    links = Links()
    if method in {"srl", "combined"}:
        for pred, arg, kind in _semantic_links(record["edges"]):
            _connect(links, offsets, pred, arg, kind)
    if method in {"syntax", "combined"}:
        stems = core.tokens(record["text"])
        actions = action_index(core.stem)
        semantic = set(links.objects)
        actors = set(links.actors)
        for pred, arg, kind in _dependency_links(tokens):
            if kind == "noun" and (method != "combined" or not any(stems[i] in actions for i in offsets[pred])):
                continue
            if kind == "actor" and actors.intersection(offsets[pred]):
                continue
            if kind != "actor" and semantic.intersection(offsets[arg]):
                continue
            _connect(links, offsets, pred, arg, kind)
    return links


def _connect(links, offsets, pred, arg, kind):
    for p in offsets[pred]:
        for a in offsets[arg]:
            if p != a:
                if kind == "actor":
                    links.actors[p].add(a)
                else:
                    links.objects[a].add(p)


def resolve(links, method, words, starts, actions, start, end):
    """Для классификации допускаем только действия из общего словаря."""
    if links is None or method == "rules":
        return nearest_action(words, starts, actions, start, end)
    candidates = {p for obj in range(start, end) for p in links.objects.get(obj, ())
                  if actions[p] and not start <= p < end}
    if candidates:
        index = min(candidates, key=lambda p: (min(abs(start - p), abs(end - 1 - p)), p))
        return actions[index]
    if method == "combined":
        return nearest_action(words, starts, actions, start, end)
    return None
