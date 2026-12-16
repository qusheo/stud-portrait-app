"""Компактная логистическая регрессия для дополнения тем. Функции обучения находятся в validation/statistical.py."""
from functools import lru_cache
import json
from math import exp, sqrt
from pathlib import Path

from .context import purpose_start

WEIGHTS_FILE = Path(__file__).with_name("topic_weights.json")
MIN_STEM_LENGTH = 4
LENGTH_PENALTY = .025
PURPOSE_WEIGHT = .89
TOPIC_THRESHOLD = .50
MIN_SUPPORT = 2
MAX_EXPLANATION_WORDS = 3


@lru_cache(maxsize=1)
def _model():
    return json.loads(WEIGHTS_FILE.read_bytes())


def collect_terms(terms, words, stems, starts, weight):
    """Каждая основа учитывается один раз, с максимальным весом источника."""
    for pos, term in enumerate(stems):
        if len(term) < MIN_STEM_LENGTH or not term.isalpha():
            continue
        strength = weight
        if weight < PURPOSE_WEIGHT and purpose_start(words, pos, starts[pos]) is not None:
            strength = PURPOSE_WEIGHT
        if term not in terms or strength > terms[term][0]:
            terms[term] = (strength, words[pos])


def features(terms):
    norm = sqrt(1 + LENGTH_PENALTY * sum(weight ** 2 for weight, _ in terms.values()))
    return {term: weight / norm for term, (weight, _) in terms.items()}


def suggestions(terms, rules, model=None):
    """Модель только дополняет интересы. Сильные сигналы правил сохраняются."""
    if not terms:
        return
    model = _model() if model is None else model
    vector = features(terms)
    w = model["rules_weight"]
    for code, head in model["heads"].items():
        prior = rules.get(code, 0)
        if prior >= TOPIC_THRESHOLD:
            continue
        contributions = [(vector[t] * value, terms[t][1]) for t, value in head["terms"].items() if t in vector]
        positive = sorted((pair for pair in contributions if pair[0] > 0), reverse=True)
        if not positive or (not prior and len(positive) < MIN_SUPPORT):
            continue
        logit = head["intercept"] + sum(value for value, _ in contributions)
        probability = 1 / (1 + exp(-logit))
        score = (1 - w) * probability + w * prior
        if score >= model["threshold"]:
            yield code, round(score, 3), " ".join(word for _, word in positive[:MAX_EXPLANATION_WORDS])
