import './ProjectFeaturePreview.scss';
import { INTEREST_CATEGORIES, INTEREST_CATEGORY_NAMES } from '@constants';

function topicClasses(interests) {
    return Object.keys(INTEREST_CATEGORIES).filter(category => INTEREST_CATEGORIES[category].some(code => interests?.[code] > 0));
}

function matchedPhrases(evidence) {
    return [
        ...new Set(
            Object.values(evidence ?? {})
                .flatMap(items =>
                    items.filter(item => item.source !== 'categories' && !item.source?.startsWith('activity:')).map(item => item.phrase)
                )
                .filter(Boolean)
        )
    ];
}

/** @description Признаки и текстовые основания классификации проекта для проверки перед подбором. */
export default function ProjectFeaturePreview({ profile }) {
    if (!profile) return null;
    const topics = profile.topic_classes ?? topicClasses(profile.interests);
    const themes = topics.map(code => INTEREST_CATEGORY_NAMES[code]).filter(Boolean);
    const keywords = profile.matched_phrases ?? matchedPhrases(profile.evidence);
    const features = [
        ['Тематика', themes],
        ['Ключевые слова', keywords],
        ['Деятельность', profile.activity_labels ?? []],
        ['Ожидаемый продукт', profile.product_labels ?? []]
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
