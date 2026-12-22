"""Внешние прогнозы, пороги внутренней проверки и сравнение с двумя версиями разметки."""
from collections import defaultdict

import numpy as np
from sklearn.metrics import f1_score

from studportrait_classifier.activity import MAX_GRADE, MIN_ACTION_GRADE
from studportrait_classifier.core import CLASSIFIER_VERSION
from .corpus import ARCHIVE, CODES, GROUPS, SEED, THRESHOLDS, groups_for, records, splits, targets
from .neural import adapt
from .scoring import LEVELS, empirical, fixed_scores, fold_candidates, normalized
from .signals import ABSENT, ACTION, INDEX, action_grades
from .statistical import REGULARIZATION, linear_heads, refit_compact, word_models

BETAS = {"activities": .5, "interests": 2}
GRID = np.array([.025, .05, .075, *[i / 100 for i in range(10, 101, 5)]])
MIN_LABEL_DEV = 8
BOOTSTRAP_ROUNDS = 2000
ACTIVE = CLASSIFIER_VERSION.rsplit(".", 1)[0]
RULES, REFIT = f"{ACTIVE}/rules", f"{ACTIVE}/refit"
FIXED = (ACTIVE, RULES, REFIT)


def counts(gold, pred):
    tp = int(np.sum(gold & pred))
    fp = int(np.sum(~gold & pred))
    fn = int(np.sum(gold & ~pred))
    return tp, fp, fn


def fbeta(tp, fp, fn, beta):
    b = beta ** 2
    return (1 + b) * tp / max(1, (1 + b) * tp + b * fn + fp)


def measure(gold, pred):
    tp, fp, fn = counts(gold, pred)
    present = gold.any(axis=0)
    macro = f1_score(gold[:, present], pred[:, present], average="macro", zero_division=0) if present.any() else 0
    return dict(tp=tp, fp=fp, fn=fn, precision=tp / max(1, tp + fp), recall=tp / max(1, tp + fn),
                f1=fbeta(tp, fp, fn, 1), f05=fbeta(tp, fp, fn, .5), f2=fbeta(tp, fp, fn, 2),
                macro=float(macro), covered=int(pred.any(axis=1).sum()))


def choose_threshold(gold, scores, beta):
    def rank(t):
        tp, fp, fn = counts(gold, scores >= t)
        return fbeta(tp, fp, fn, beta), -fp, tp, t
    value, _, _, cutoff = max(rank(float(t)) for t in GRID)
    return value, cutoff


def calibration(gold, scores):
    """Brier и ECE на всех парах документ-код, включая пропущенные эталонные метки."""
    bins = np.minimum(9, np.floor(scores * 10).astype(int))
    error = sum(abs(float(scores[bins == k].sum() - gold[bins == k].sum())) for k in range(10))
    return {"brier": float(np.mean((scores - gold) ** 2)), "ece": error / scores.size}


def rank_table(grades, gold):
    return {int(k): [int((grades == k).sum()), int(gold[grades == k].sum())] for k in LEVELS}


def frequent_errors(rows, truth, pred, cols):
    report = {}
    for kind, wrong in (("fp", pred & ~truth), ("fn", truth & ~pred)):
        report[kind] = {CODES[j][1]: [rows[i]["id"] for i in np.flatnonzero(wrong[:, j])] for j in cols
                        if wrong[:, j].any()}
    return report


def exclusions(rows):
    excluded = np.zeros((len(rows), len(CODES)), dtype=bool)
    for i, row in enumerate(rows):
        for code in row.get("excluded_activities", []):
            excluded[i, INDEX[ACTION, code]] = True
    return excluded


def variants(rows, data, gold, train, models, cache):
    yield RULES, data.rules
    yield REFIT, refit_compact(rows, train, gold, data.rules)
    yield from fold_candidates(data, gold, train)
    if models is None:
        return
    yield from word_models(rows, train, gold)
    frozen, trained = adapt(rows, train, gold, models, cache)
    for stage, vectors in (("tiny-frozen", frozen), ("setfit", trained)):
        for c in REGULARIZATION:
            yield f"{stage}/C{c}", linear_heads(vectors, train, gold, c)


def fold_thresholds(name, matrix, gold, dev, best):
    """Настройка выполняется только на внутренних прогнозах и ответах."""
    common = np.zeros(len(CODES))
    per_code = name in ("ordinal/scale", "ordinal/frequency")
    specific = np.zeros_like(common) if per_code else None
    for kind, cols in GROUPS.items():
        if name in FIXED:
            common[cols] = THRESHOLDS[kind]
            continue
        idx = np.ix_(dev, cols)
        target, values = gold[idx], matrix[idx]
        score, cutoff = choose_threshold(target, values, BETAS[kind])
        best[kind] = max(best[kind], (score, name))
        common[cols] = cutoff
        if per_code:
            specific[cols] = cutoff
            for j in np.flatnonzero(target.sum(axis=0) >= MIN_LABEL_DEV):
                specific[cols[j]] = choose_threshold(target[:, j], values[:, j], BETAS[kind])[1]
    yield name, common
    if per_code:
        yield name + "/per-label", specific


def additional_checks(data, gold, train, test, scores, cutoffs):
    """После первого опыта меняем привязку материалов, сохраняя исходные пороги и калибровку."""
    for mode, grades in (("document", data.document), ("separate", data.separate)):
        frequency = empirical(data.lex, gold, train, apply_to=grades)
        for kind, values in (("scale", normalized(grades)), ("frequency", frequency)):
            name = f"check/{mode}/{kind}"
            scores[name][test] = values[test]
            cutoffs[name][test] = cutoffs[f"ordinal/{kind}"][test]
    key = "ordinal/frequency"
    scores["check/positive"][test] = np.where(data.lex[test] > 0, scores[key][test], 0)
    cutoffs["check/positive"][test] = cutoffs[key][test]


def evaluate_folds(rows, data, gold, models, cache):
    scores = defaultdict(lambda: np.zeros(gold.shape))
    cutoffs = defaultdict(lambda: np.ones(gold.shape))
    folds, winners = [], []
    scores[ACTIVE] = fixed_scores(rows, True)
    for kind, cols in GROUPS.items():
        cutoffs[ACTIVE][:, cols] = THRESHOLDS[kind]
    for train, dev, test in splits(groups_for(rows)):
        folds.append(test.tolist())
        best = {k: (-1, "") for k in GROUPS}
        for name, matrix in variants(rows, data, gold, train, models, cache):
            if not np.isfinite(matrix).all():
                raise ValueError(f"Недопустимая оценка {name}")
            for key, thresholds in fold_thresholds(name, matrix, gold, dev, best):
                scores[key][test] = matrix[test]
                cutoffs[key][test] = thresholds
        additional_checks(data, gold, train, test, scores, cutoffs)
        winners.append({k: v[1] for k, v in best.items()})
        for kind, cols in GROUPS.items():
            idx = np.ix_(test, cols)
            chosen = best[kind][1]
            scores["inner-choice"][idx] = scores[chosen][idx]
            cutoffs["inner-choice"][idx] = cutoffs[chosen][idx]
    return scores, cutoffs, folds, winners


def summary(rows, gold, original_gold, pred, scores, cuts, folds, excluded):
    result = {}
    archive = np.array([r["split"] == ARCHIVE for r in rows])
    for kind, cols in GROUPS.items():
        y, p, s = gold[:, cols], pred[:, cols], scores[:, cols]
        report = measure(y, p)
        report.update(calibration(y, s))
        report["thresholds"] = [round(float(np.median(cuts[np.ix_(test, cols)])), 4) for test in folds]
        if any(np.ptp(cuts[test[0], cols]) for test in folds):
            report["thresholds_by_code"] = {CODES[j][1]: [float(cuts[test[0], j]) for test in folds] for j in cols}
        report["folds"] = [fbeta(*counts(y[test], p[test]), BETAS[kind]) for test in folds]
        report["main"] = measure(y[~archive], p[~archive])
        report["archive"] = measure(y[archive], p[archive])
        if kind == ACTION:
            report["excluded"] = int((pred & excluded).sum())
            report["original"] = measure(original_gold[:, cols], p)
        report["errors"] = frequent_errors(rows, gold, pred, cols)
        result[kind] = report
    return result


def grouped_intervals(gold, predictions, group_ids, baseline):
    """Парный бутстреп разницы micro-F1 по заданным группам, без повторного обучения."""
    groups, indices = np.unique(group_ids, return_inverse=True)
    rng = np.random.default_rng(SEED)
    sample = rng.integers(len(groups), size=(BOOTSTRAP_ROUNDS, len(groups)))
    estimates = {}
    for name, predicted in predictions.items():
        totals = []
        for match in (predicted & gold, predicted & ~gold, ~predicted & gold):
            by_group = np.bincount(indices, weights=match.sum(axis=1))
            totals.append(by_group[sample].sum(axis=1))
        tp, fp, fn = totals
        estimates[name] = 2 * tp / np.maximum(1, 2 * tp + fp + fn)
    reference = estimates[baseline]
    return {k: np.quantile(v - reference, [.025, .975]).tolist() for k, v in estimates.items()}


def paired_intervals(rows, gold, predictions):
    groups = groups_for(rows)
    return {
        kind: grouped_intervals(gold[:, cols], {k: p[:, cols] for k, p in predictions.items()}, groups, REFIT)
        for kind, cols in GROUPS.items()
    }


def action_checks(rows, gold, active, excluded):
    """Изолируем эффект контекста и объединения работ при одном пороге на полной карточке."""
    cols = GROUPS[ACTION]
    expected, forbidden = gold[:, cols], excluded[:, cols]
    grades = action_grades(rows)
    if not np.array_equal(grades >= MIN_ACTION_GRADE, active[:, cols]):
        raise ValueError("Разбор классов расходится с рабочей выдачей")

    def metrics(values, cutoff):
        pred = values >= cutoff
        return dict(measure(expected, pred), excluded=int((pred & forbidden).sum()))

    return {
        "grades": rank_table(grades, expected),
        "missing": int((expected & (grades == ABSENT)).sum()),
        "thresholds": {k: metrics(grades, k) for k in range(1, MAX_GRADE + 1)},
        "raw": metrics(action_grades(rows, contextual=False, merge=False), MIN_ACTION_GRADE),
        "separate": metrics(action_grades(rows, merge=False), MIN_ACTION_GRADE),
    }


def compare(rows, data, models, cache):
    original = {r["id"]: r for r in records(original=True)}
    gold, original_gold, excluded = targets(rows), targets([original[r["id"]] for r in rows]), exclusions(rows)
    scores, cutoffs, folds, winners = evaluate_folds(rows, data, gold, models, cache)
    predictions = {k: v >= cutoffs[k] for k, v in scores.items()}
    metrics = {k: summary(rows, gold, original_gold, p, scores[k], cutoffs[k], folds, excluded)
               for k, p in predictions.items()}
    curves, buckets = {}, {}
    for kind, cols in GROUPS.items():
        buckets[kind] = rank_table(data.lex[:, cols], gold[:, cols])
        curves[kind] = {k: {float(t): counts(gold[:, cols], scores[k][:, cols] >= t) for t in GRID}
                        for k in ("ordinal/scale", "ordinal/frequency", "logistic-fusion") if k in scores}
    return {"methods": metrics, "threshold_curves": curves, "grades": buckets, "winners": winners,
            "action_checks": action_checks(rows, gold, predictions[ACTIVE], excluded),
            "paired_f1_vs_refit": paired_intervals(rows, gold, predictions),
            "test_ids": [[rows[i]["id"] for i in fold] for fold in folds],
            "review_changes": int((gold != original_gold).sum()), "excluded": int(excluded.sum())}, cutoffs
