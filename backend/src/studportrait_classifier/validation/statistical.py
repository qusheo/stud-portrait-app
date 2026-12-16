"""Статистические контроли. Векторизаторы, определители классов и частоты обучаются внутри разбиения."""
from collections import Counter

import numpy as np
from scipy.special import expit
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression

from studportrait_classifier.core import topic_terms, tokens
from studportrait_classifier.topic_model import features, suggestions
from .corpus import FIELDS, GROUPS, LABEL_CODES, SEED

MIN_TRAIN_DOCUMENTS = 2
MIN_CLASS_SUPPORT = 8
MAX_TERMS = 12
TOPICS = LABEL_CODES["interests"]
COLUMNS = GROUPS["interests"]
REGULARIZATION = (1, 4)
FIELD_WEIGHTS = (2, 3, 1, .5)
BM25_K = 1.2
LENGTH_NORMALIZATION = .75


def training_matrix(train):
    rows = [features(topic_terms(r["project"])) for r in train]
    counts = Counter(key for row in rows for key in row)
    vectorizer = DictVectorizer(sparse=False)
    matrix = vectorizer.fit_transform([
        {k: v for k, v in row.items() if counts[k] >= MIN_TRAIN_DOCUMENTS} for row in rows
    ])
    return matrix, vectorizer.get_feature_names_out()


def fit_heads(matrix, names, gold, c):
    heads = {}
    for code, labels in zip(TOPICS, gold.T, strict=True):
        if min(labels.sum(), (~labels).sum()) < MIN_CLASS_SUPPORT:
            continue
        clf = LogisticRegression(solver="liblinear", C=c, class_weight={0: 1, 1: 3},
                                 intercept_scaling=10, random_state=17)
        clf.fit(matrix, labels)
        keep = np.argsort(-clf.coef_[0], kind="stable")[:MAX_TERMS]
        # Повторное обучение на коротком наборе, который будет доступен в приложении.
        clf.fit(matrix[:, keep], labels)
        heads[code] = {
            "intercept": round(float(clf.intercept_[0]), 6),
            "terms": {names[i]: round(float(w), 6) for i, w in zip(keep, clf.coef_[0], strict=True)},
        }
    return heads


def refit_compact(rows, train, gold, rules):
    matrix, names = training_matrix([rows[i] for i in train])
    model = {"heads": fit_heads(matrix, names, gold[train][:, COLUMNS], c=1),
             "rules_weight": .35, "threshold": .5}
    output = rules.copy()
    for i, row in enumerate(rows):
        prior = dict(zip(TOPICS, output[i, COLUMNS], strict=True))
        for code, value, _ in suggestions(topic_terms(row["project"]), prior, model):
            output[i, COLUMNS[TOPICS.index(code)]] = value
    return output


def bm25f(fields, train):
    """Сначала объединяем нормализованные частоты полей, затем применяем насыщение."""
    merged = None
    for block, weight in zip(fields, FIELD_WEIGHTS, strict=True):
        length = np.asarray(block.sum(axis=1)).ravel()
        ratio = length / max(1., length[train].mean())
        factor = weight / (1 + LENGTH_NORMALIZATION * (ratio - 1))
        scaled = block.multiply(factor[:, None]).tocsr()
        merged = scaled if merged is None else merged + scaled
    df = np.asarray((merged[train] > 0).sum(axis=0)).ravel()
    idf = np.log1p((len(train) - df + .5) / (df + .5))
    merged.data = (1 + BM25_K) * merged.data / (BM25_K + merged.data)
    return normalize(merged.multiply(idf))


def lexical_inputs(rows, train, ngram):
    docs = [[(r["project"].get(f) or "") for r in rows] for f in FIELDS]
    # min_df по карточкам, не по четырём полям одной карточки.
    vectorizer = CountVectorizer(tokenizer=tokens, token_pattern=None, lowercase=False,
                                 min_df=MIN_TRAIN_DOCUMENTS, ngram_range=(1, ngram))
    vectorizer.fit([" ".join(field[i] for field in docs) for i in train])
    fields = [vectorizer.transform(field) for field in docs]
    counts = sum(fields).tocsr()
    tfidf = TfidfTransformer(sublinear_tf=True).fit(counts[train]).transform(counts)
    return counts, tfidf, bm25f(fields, train)


def supervised_terms(counts, train, labels, method):
    positive = np.asarray((counts[train[labels]] > 0).sum(axis=0)).ravel()
    negative = np.asarray((counts[train[~labels]] > 0).sum(axis=0)).ravel()
    if method == "tf-rf":
        weights = np.log2(2 + positive / np.maximum(1, negative))
        return normalize(counts.multiply(weights))
    pos, neg = positive + 1, negative + 1
    ratio = np.log((pos / pos.sum()) / (neg / neg.sum()))
    return (counts > 0).multiply(ratio).tocsr()


def linear_heads(matrix, train, gold, c, method="logistic"):
    scores = np.zeros(gold.shape)
    for j, labels in enumerate(gold[train].T):
        if labels.all() or not labels.any():
            scores[:, j] = labels[0]
            continue
        x = supervised_terms(matrix, train, labels, method) if method in {"nb-svm", "tf-rf"} else matrix
        if method == "nb-svm":
            clf = LinearSVC(C=c, dual=False, random_state=SEED, max_iter=5000)
        else:
            clf = LogisticRegression(solver="liblinear", C=c, class_weight={0: 1, 1: 3},
                                     random_state=SEED, max_iter=500)
        clf.fit(x[train], labels)
        scores[:, j] = expit(clf.decision_function(x))
    return scores


def word_models(rows, train, gold):
    for ngram in (1, 2):
        counts, tfidf, bm = lexical_inputs(rows, train, ngram)
        variants = [("tfidf", tfidf), ("nb-svm", counts)]
        if ngram == 2:
            variants.extend([("tf-rf", counts), ("bm25f", bm)])
        for name, matrix in variants:
            for c in REGULARIZATION:
                yield f"{name}/{ngram}/C{c}", linear_heads(matrix, train, gold, c, name)
