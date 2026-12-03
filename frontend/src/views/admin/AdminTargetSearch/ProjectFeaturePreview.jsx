import './ProjectFeaturePreview.scss';
import { INTEREST_CATEGORIES, INTEREST_CATEGORY_NAMES } from '@constants';

function evidencePhrases(profile, group, kind) {
    return [
        ...new Set(
            Object.keys(profile[group] ?? {})
                .flatMap(code => (profile.evidence?.[`${kind}:${code}`] ?? []).map(item => item.phrase))
                .filter(Boolean)
        )
    ];
}

/** @description Признаки и текстовые основания классификации проекта для проверки перед подбором. */
export default function ProjectFeaturePreview({ profile }) {
    if (!profile) return null;
    const themes = Object.entries(INTEREST_CATEGORIES)
        .filter(([, codes]) => codes.some(code => profile.interests?.[code] > 0))
        .map(([category]) => INTEREST_CATEGORY_NAMES[category]);
    const keywords = [
        ...new Set(
            Object.values(profile.evidence ?? {})
                .flatMap(items =>
                    items.filter(item => item.source !== 'categories' && !item.source?.startsWith('activity:')).map(item => item.phrase)
                )
                .filter(Boolean)
        )
    ];
    const features = [
        ['Тематика', themes],
        ['Ключевые слова', keywords],
        ['Деятельность', evidencePhrases(profile, 'activities', 'activity')],
        ['Ожидаемый продукт', evidencePhrases(profile, 'products', 'product')]
    ];
    return (
        <section
            className="projectFeaturePreview"
            aria-label="Предварительный просмотр признаков проекта"
        >
            <h3>Предварительный просмотр признаков проекта</h3>
            <dl>
                {features.map(([label, items]) => (
                    <div key={label}>
                        <dt>{label}</dt>
                        <dd>{items.length ? items.join(', ') : 'Не определено'}</dd>
                    </div>
                ))}
            </dl>
        </section>
    );
}
