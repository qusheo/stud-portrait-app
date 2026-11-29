import { COMPETENCIES_NAMES, MOTIVATORS_NAMES, VALUES_NAMES } from '@constants';

export const MATCH_THRESHOLD = 90;

export const CATEGORY_NAMES = {
    competencies: COMPETENCIES_NAMES,
    motivators: MOTIVATORS_NAMES,
    values: VALUES_NAMES
};

const toScore = value => {
    const number = Number(value);

    return Number.isFinite(number) && number > 0 ? number : null;
};

export const getIndicatorMatches = (student, sourceValues, names) =>
    Object.entries(names)
        .map(([key, name]) => {
            const source = toScore(sourceValues?.[key]);
            const candidate = toScore(student?.[key]);

            if (source === null || candidate === null) return null;

            const percent = Math.max(0, Math.min(100, (1 - Math.abs(source - candidate) / 600) * 100));

            return { key, name, percent };
        })
        .filter(Boolean)
        .sort((a, b) => b.percent - a.percent);

export const flattenSourceValues = portrait => {
    const results = portrait?.test_results;

    if (!Array.isArray(results) || results.length === 0) return null;

    const latest = results.reduce(
        (acc, result) => (acc === null || (result.year ?? 0) > (acc.year ?? 0) ? result : acc),
        null
    );

    return {
        ...(latest?.competencies ?? {}),
        ...(latest?.motivators ?? {}),
        ...(latest?.values ?? {})
    };
};
