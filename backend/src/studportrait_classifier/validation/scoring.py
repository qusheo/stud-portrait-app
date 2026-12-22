"""Сопоставление знаковых классов, нормированной силы и эмпирической доли."""
from dataclasses import dataclass

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from studportrait_classifier import classify_project
from studportrait_classifier.activity import MAX_GRADE, MIN_ACTION_GRADE, NON_TASK
from studportrait_classifier.core import DEFAULT_LANGUAGE, tokens
from .corpus import CODES, GROUPS, SEED, fragments
from .neural import E5, TINY, encode_fragments, profile_phrases, verify
from .signals import ABSENT, ACTION, ordinal

LEVELS = np.arange(-MAX_GRADE, MAX_GRADE + 1)
# Симметричное разбиение по рангу похожести внутри обучающей части каждой метки.
QUANTILES = (.025, .1, .2, .8, .9, .975)


def fixed_scores(rows, use_model, *, language=DEFAULT_LANGUAGE, audit=None):
    profiles = []
    for row in rows:
        profile = classify_project(row["project"], use_topic_model=use_model, language=language,
                                   diagnostics=audit is not None)
        if audit is not None:
            audit(row["id"], profile.pop("diagnostics"))
        profiles.append(profile)
    return np.array([[p[group].get(code, 0) for group, code in CODES] for p in profiles])


def normalized(grades):
    return np.maximum(0, grades) / MAX_GRADE


def empirical(grades, gold, train, *, apply_to=None):
    """Монотонные частоты со сглаживанием Лапласа. Неизвестный класс не голосует."""
    result = np.zeros_like(grades, dtype=float)
    for indices in GROUPS.values():
        x, y = grades[train][:, indices], gold[train][:, indices]
        counts = np.array([np.sum(x == k) for k in LEVELS])
        correct = np.array([y[x == k].sum() for k in LEVELS])
        support = counts > 0
        if not support.any():
            continue
        model = IsotonicRegression(out_of_bounds="clip")
        model.fit(LEVELS[support], (correct[support] + 1) / (counts[support] + 2), counts[support] + 2)
        values = (grades if apply_to is None else apply_to)[:, indices]
        result[:, indices] = np.where(values == ABSENT, 0, model.predict(values.ravel()).reshape(values.shape))
    return result


def ranks(values, train):
    boundaries = np.quantile(values[train], QUANTILES, axis=0)
    return sum((values > bound).astype(np.int8) for bound in boundaries) - MAX_GRADE


def fused(lex, semantic):
    """Приоритет локальному разбору. Смысловая близость дополняет либо подтверждает кандидата."""
    result = np.where(lex == ABSENT, np.minimum(semantic, MIN_ACTION_GRADE), lex)
    confirmed = (semantic >= MIN_ACTION_GRADE) & (lex >= 1)
    result[confirmed] = np.minimum(MAX_GRADE, result[confirmed] + 1)
    return result


def logistic_fusion(lex, margin, nli, gold, train):
    """Общая модель на группу, без кода проекта или признаков конкретной организации."""
    features = np.stack((np.maximum(lex, 0), np.where(lex == ABSENT, 0, np.minimum(lex, 0)),
                         lex == ABSENT, margin, np.isfinite(nli), np.nan_to_num(nli)), axis=-1)
    result = np.zeros_like(lex, dtype=float)
    for cols in GROUPS.values():
        x = features[:, cols]
        fit = x[train].reshape(-1, x.shape[-1])
        y = gold[train][:, cols].ravel()
        model = LogisticRegression(C=1, random_state=SEED, max_iter=500)
        model.fit(fit, y)
        result[:, cols] = model.predict_proba(x.reshape(-1, x.shape[-1]))[:, 1].reshape(x.shape[:2])
    return result


def lexical(rows, **kwargs):
    return np.stack([ordinal(r["project"], **kwargs)[0] for r in rows])


def word_support(chunks):
    """Доля различных опорных основ в словах фрагмента, отдельно для каждой метки."""
    profiles = [{t for text in phrases for t in tokens(text) if len(t) >= 4} for phrases in profile_phrases()]
    terms = [set(tokens(text)) for _, text in chunks]
    return np.array([[len(p & text) / max(1, len(p)) for p in profiles] for text in terms])


@dataclass
class Inputs:
    rules: np.ndarray
    raw: np.ndarray
    separate: np.ndarray
    lex: np.ndarray
    document: np.ndarray
    repeated: np.ndarray
    parts: np.ndarray
    semantic: dict
    nli: np.ndarray | None


def prepare(rows, models, cache):
    chunks = [list(fragments(r["project"])) for r in rows]
    owner = np.repeat(np.arange(len(rows)), list(map(len, chunks)))
    flat = [part for doc in chunks for part in doc]
    fields = np.array([field for field, _ in flat])
    results = [ordinal(r["project"]) for r in rows]
    parts = np.vstack([r[2] for r in results])
    if len(parts) != len(flat):
        raise ValueError("Нарушена привязка свидетельств к фрагментам")
    semantic, nli = {}, None
    support = word_support(flat) if models else None
    for model in ((TINY, E5) if models else ()):
        sims = encode_fragments(rows, models, model, cache)
        semantic[model] = pooled_views(owner, fields, parts, sims, support)
        if model == E5:
            nli = verify(rows, sims["margin"], models, cache)
    return Inputs(fixed_scores(rows, False), lexical(rows, context=False, merge=False), lexical(rows, merge=False),
                  np.stack([r[0] for r in results]), lexical(rows, linked=False),
                  np.stack([r[1] for r in results]), parts, semantic, nli)


def pooled_views(owner, fields, parts, similarities, support):
    """Проверяем усреднение, максимум и выбор фрагмента по опорным словам конкретной метки."""
    views = {name: [] for name in (*similarities, "mean", "hierarchy", "guard")}
    for indices in np.split(np.arange(len(owner)), np.flatnonzero(np.diff(owner)) + 1):
        for name, value in similarities.items():
            views[name].append(value[indices].max(axis=0))
        margin = similarities["margin"][indices]
        views["mean"].append(margin.mean(axis=0))
        attention = 1 + support[indices]
        views["hierarchy"].append((margin * attention).sum(axis=0) / attention.sum(axis=0))
        cols = np.arange(len(CODES))
        best = indices[margin.argmax(axis=0)]
        guard = parts[best, cols].copy()
        guard[np.isin(fields[best], list(NON_TASK)) & np.isin(cols, GROUPS[ACTION])] = -MAX_GRADE
        views["guard"].append(guard)
    return {k: np.array(v) for k, v in views.items()}


def fold_candidates(data, gold, train):
    variants = {"unfiltered": data.raw, "separate": data.separate, "ordinal": data.lex, "repeat": data.repeated}
    for model, views in data.semantic.items():
        guard = views["guard"]
        rejected = (guard < 0) & (guard != ABSENT)
        for key in ("description", "positive", "mean", "hierarchy", "margin"):
            ranked = ranks(views[key], train)
            variants[f"{model}/{key}"] = ranked
        margin = variants[f"{model}/margin"]
        checked = np.where(rejected, guard, margin)
        variants[f"{model}/context"] = checked
        variants[f"{model}/hybrid"] = fused(data.lex, checked)
    if data.nli is not None:
        # NLI оценивает те же фрагменты, что и E5/margin. Пустая ячейка означает отсутствие проверки.
        votes = np.rint(MAX_GRADE * np.nan_to_num(data.nli)).astype(np.int8)
        hybrid = variants[f"{E5}/hybrid"]
        variants["nli"] = np.where(np.isfinite(data.nli), np.clip(hybrid + votes, -MAX_GRADE, MAX_GRADE), hybrid)
        variants["nli-only"] = np.where(np.isfinite(data.nli), votes, ABSENT)
    for name, grades in variants.items():
        yield name + "/scale", normalized(grades)
        yield name + "/frequency", empirical(grades, gold, train)
    if data.nli is not None:
        margin = variants[f"{E5}/context"]
        yield "logistic-fusion", logistic_fusion(data.lex, margin, data.nli, gold, train)
