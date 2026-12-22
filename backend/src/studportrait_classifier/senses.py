"""Различение значений по размеченным контекстам RuSemCor. Ни один текст проекта не участвует в обучении."""
from collections import Counter, defaultdict
import csv
from functools import lru_cache
import io
import re
from typing import NamedTuple
from zipfile import ZipFile

from . import core

WINDOW = 6
UPOS = {
    "NOUN": "NOUN", "INFN": "VERB", "VERB": "VERB", "PRTF": "VERB", "PRTS": "VERB", "GRND": "VERB",
    "ADJF": "ADJ", "ADJS": "ADJ", "ADVB": "ADV",
}


class Reading(NamedTuple):
    lemma: str
    pos: str
    tense: str | None
    case: str | None = None
    cases: frozenset[str] = frozenset()
    aspect: str | None = None

    @property
    def key(self):
        return self.lemma, UPOS.get(self.pos, "")[:1]

    @property
    def token(self):
        return self.lemma + "_" + UPOS[self.pos] if self.pos in UPOS else ""


def morphology(morph):
    @lru_cache(maxsize=50000)
    def read(word):
        parses = morph.parse(word)
        first = parses[0]
        # «Координаторов» может быть и дополнением, и получателем с предлогом «для».
        cases = frozenset(p.tag.case for p in parses if p.tag.case and p.tag.POS == first.tag.POS
                          and p.normal_form == first.normal_form)
        return Reading(first.normal_form.replace("ё", "е"), first.tag.POS, first.tag.tense, first.tag.case, cases, first.tag.aspect)
    return read


def neighbors(tokens, pos):
    """Маскируем целевую лемму, включая её повторы, сохраняя порядок соседей."""
    return tuple(t.token for t in tokens[max(0, pos - WINDOW):pos + WINDOW + 1]
                 if t.lemma != tokens[pos].lemma and t.token)


def _contexts(path, read):
    with ZipFile(path) as archive:
        file = next(n for n in archive.namelist() if n.endswith("/opencorpora-rwn.tsv"))
        with archive.open(file) as data:
            rows = csv.DictReader(io.TextIOWrapper(data, encoding="utf-8-sig"), delimiter="\t", quoting=csv.QUOTE_NONE)
            previous = None
            for row in rows:
                if row["SentenceId"] != previous:
                    previous = row["SentenceId"]
                    # TokenNumber включает пунктуацию, а классификатор нумерует только слова.
                    raw = re.findall(r"\w+(?:-\w+)*|[^\s\w]", row["Sentence"].casefold())
                    counts, tokens = [], []
                    for original in raw:
                        counts.append(len(tokens))
                        tokens.extend(read(w) for w in core.TOKEN.findall(original))
                word = row["TokenText"].casefold()
                index = int(row["TokenNumber"])
                if index >= len(raw) or raw[index] != word:
                    if raw.count(word) != 1:
                        continue
                    index = raw.index(word)
                if len(core.TOKEN.findall(word)) != 1:
                    continue
                pos = counts[index]
                synset = row["RwnSynsetId"]
                key = row["Lemma"].casefold().replace("ё", "е"), synset[-1]
                if tokens[pos].key == key:
                    yield key, synset, neighbors(tokens, pos)


def _mean_vectors(contexts, vectors):
    import numpy as np
    from sklearn.preprocessing import normalize

    matrix = np.zeros((len(contexts), vectors.shape[1]), dtype=np.float32)
    for i, words in enumerate(contexts):
        rows = [vectors.index[w] for w in words if w in vectors.index]
        if rows:
            matrix[i] = vectors.matrix[rows].mean(axis=0)
    return normalize(matrix, copy=False)


class WordVectors:
    """Чтение бинарного word2vec из архива RusVectōrēs без загрузки pickle и без сервера."""
    def __init__(self, path):
        import numpy as np
        from sklearn.preprocessing import normalize

        with ZipFile(path) as archive, archive.open("model.bin") as data:
            count, dimension = map(int, data.readline().split())
            self.matrix = np.empty((count, dimension), dtype=np.float32)
            self.index = {}
            for i in range(count):
                word = bytearray()
                while (char := data.read(1)) != b" ":
                    if not char or len(word) > 1024:
                        raise ValueError("Повреждён заголовок слова в model.bin")
                    word.extend(char)
                key = word.decode("utf-8").strip().replace("ё", "е")
                self.index[key] = i
                self.matrix[i] = np.frombuffer(data.read(dimension * 4), dtype="<f4")
        self.shape = self.matrix.shape
        normalize(self.matrix, copy=False)


class SenseModel:
    """Сравнение с центрами контекстов каждой пары (лемма, значение)."""
    def __init__(self, path, read, vectors=None):
        import numpy as np
        from scipy.sparse import csr_matrix
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import normalize

        self.counts = defaultdict(Counter)
        self.vectors = vectors
        examples = defaultdict(list)
        for key, sense, context in _contexts(path, read):
            self.counts[key][sense] += 1
            if context:
                examples[key, sense].append(context)
        self.keys = [k for k in examples if len(self.counts[k[0]]) > 1]
        self.indices = defaultdict(list)
        for i, (key, _) in enumerate(self.keys):
            self.indices[key].append(i)
        contexts = [x for k in self.keys for x in examples[k]]
        self.tfidf = TfidfVectorizer(lowercase=False, tokenizer=str.split, token_pattern=None, sublinear_tf=True)
        groups = np.repeat(np.arange(len(self.keys)), [len(examples[k]) for k in self.keys])
        membership = csr_matrix((np.ones(len(contexts)), (groups, np.arange(len(contexts)))))
        matrix = self.tfidf.fit_transform(" ".join(x) for x in contexts)
        self.lexical = normalize(membership @ matrix)
        if vectors is not None:
            self.dense = normalize(membership @ _mean_vectors(contexts, vectors))
        self.select = lru_cache(maxsize=16000)(self._select)

    def _select(self, key, context, mode):
        import numpy as np

        counts = self.counts.get(key)
        if not counts:
            return None, "absent"
        if mode == "consensus":
            left, lexical = self.select(key, context, "tfidf")
            right, dense = self.select(key, context, "vectors")
            if lexical == "tfidf" and dense == "vectors" and left == right:
                return left, mode
            return None, "abstain"
        common = counts.most_common(1)[0][0]
        indices = self.indices.get(key, [])
        if mode == "frequent" or len(indices) < 2:
            return common, "frequency"
        if mode == "tfidf":
            query = self.tfidf.transform([" ".join(context)])
            scores = (self.lexical[indices] @ query.T).toarray().ravel()
        elif mode == "vectors" and self.vectors is not None:
            query = _mean_vectors([context], self.vectors)[0]
            scores = self.dense[indices] @ query
        else:
            raise ValueError(f"Недоступный метод выбора значения {mode}")
        if scores.max() <= 0 or np.count_nonzero(scores == scores.max()) != 1:
            return common, "fallback"
        return self.keys[indices[int(scores.argmax())]][1], mode
