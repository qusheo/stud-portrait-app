"""Синтетические ценности и интересы для проверки приложения, не диагностика."""

import hashlib
import math
import random

from portrait.constants import SyntheticStudentProfiles as Config
from studportrait_classifier.catalog import INTEREST_CATEGORIES
from studportrait_classifier.lexicon import ACTIVITY_INTERESTS
from studportrait_classifier.specialties import specialty_activities


def random_stream(seed, entity_id, purpose):
    """Независимые потоки сохраняют результат при другом порядке/размере пакета."""
    digest = hashlib.sha256(f'{seed}:{entity_id}:{purpose}'.encode()).digest()
    return random.Random(int.from_bytes(digest, 'big'))


def motivator_signal(result, fields):
    scores = [float(result[field]) for field in fields if result.get(field) is not None]
    if not scores:
        return 0.0
    mean = sum(scores) / len(scores)
    return max(-1.0, min(1.0, (mean - Config.MOTIVATOR_CENTER) / Config.MOTIVATOR_SPREAD))


def generate_missing_values(result, seed):
    generated = {}
    for field, (baseline, motivators) in Config.VALUE_RULES.items():
        if result.get(field) is not None:
            continue
        rng = random_stream(seed, result['res_id'], field)
        mean = baseline + Config.MOTIVATOR_VALUE_EFFECT * motivator_signal(result, motivators)
        score = round(rng.gauss(mean, Config.VALUE_NOISE))
        generated[field] = max(Config.SCORE_MIN, min(Config.SCORE_MAX, score))
    return generated


def interest_weights(result, specialty):
    weights = {}
    for category, codes in INTEREST_CATEGORIES.items():
        for code in codes:
            fields = Config.INTEREST_MOTIVATOR_OVERRIDES.get(code, Config.INTEREST_MOTIVATORS[category])
            weights[code] = math.exp(Config.MOTIVATOR_INTEREST_EFFECT * motivator_signal(result, fields))
    for activity, affinity in (specialty_activities(specialty) or {}).items():
        for code in ACTIVITY_INTERESTS.get(activity, ()):
            weights[code] *= 1 + Config.SPECIALTY_INTEREST_BOOST * affinity
    return weights


def generate_interests(participant_id, result, specialty, seed):
    rng = random_stream(seed, participant_id, 'interest_count')
    ranges = [bounds for _, bounds in Config.INTEREST_COUNTS]
    probabilities = [probability for probability, _ in Config.INTEREST_COUNTS]
    count = rng.randint(*rng.choices(ranges, weights=probabilities, k=1)[0])
    weights = interest_weights(result, specialty)
    rng = random_stream(seed, participant_id, 'interest_selection')
    selected = []
    for _ in range(count):
        code = rng.choices(sorted(weights), weights=[weights[key] for key in sorted(weights)], k=1)[0]
        selected.append(code)
        del weights[code]
    return sorted(selected)
