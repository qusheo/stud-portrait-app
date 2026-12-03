/**
 * Константы сопоставления студентов и проектов Добро.рф.
 * Зеркало backend: portrait/endpoints/projects/constants.py (ProjectMatchWeights).
 */

export const DEFAULT_SEARCH_INSTITUTION_NAME = 'ФГАОУ ВО "ТЮМЕНСКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ" (ТюмГУ)';

export const PROJECT_MATCH_WEIGHTS = {
    SELECTION: { interests: 0.3, specialty: 0.3, mcv: 0.4 },
    RECOMMENDATION: { interests: 0.55, specialty: 0.25, mcv: 0.2 }
};

export const MATCHED_INTEREST_PREVIEW_LIMIT = 3;
export const TARGET_SEARCH_EXPORT_COLUMNS = [
    { header: 'Название проекта', key: 'projectTitle', width: 45 },
    { header: 'Код РСВ', key: 'studentCode', width: 24 },
    { header: 'Имя', key: 'studentName', width: 35 },
    { header: 'Курс', key: 'course', width: 10 },
    { header: 'Специальность', key: 'specialty', width: 45 },
    { header: 'Вуз', key: 'institution', width: 55 },
    { header: 'Соответствие, %', key: 'matchScore', width: 20 },
    { header: 'Подошедшие интересы', key: 'matchedInterests', width: 60 }
];

export const MATCH_BREAKDOWN_NAMES = {
    interests: 'Совпадение интересов',
    specialty: 'Профильная специальность',
    mcv: 'Компетенции, мотиваторы, ценности'
};

/**
 * 17 официальных направлений Добро.рф (темы проектов).
 * Зеркало backend: studportrait_classifier/catalog.py (DOBRO_DIRECTIONS).
 */
export const DOBRO_THEMES = [
    { value: 'Архитектура', label: 'Архитектура' },
    { value: 'Искусство, дизайн', label: 'Искусство, дизайн' },
    { value: 'Здравоохранение и ЗОЖ', label: 'Здравоохранение и ЗОЖ' },
    { value: 'Инклюзия', label: 'Инклюзия' },
    { value: 'Ит-решения', label: 'Ит-решения' },
    { value: 'Культура', label: 'Культура' },
    { value: 'Маркетинг и коммуникации', label: 'Маркетинг и коммуникации' },
    { value: 'Менеджмент и управление проектами', label: 'Менеджмент и управление проектами' },
    { value: 'Образование и просвещение', label: 'Образование и просвещение' },
    { value: 'Решения для развития региона', label: 'Решения для развития региона' },
    { value: 'Социальные исследования', label: 'Социальные исследования' },
    { value: 'Технологические решения', label: 'Технологические решения' },
    { value: 'Урбанистика', label: 'Урбанистика' },
    { value: 'Экология', label: 'Экология' },
    { value: 'Юриспруденция', label: 'Юриспруденция' },
    { value: 'Другое', label: 'Другое' },
    { value: 'СВО', label: 'СВО' }
];

/** Режимы целевого поиска студентов */
export const SEARCH_MODES = [
    { value: 'free', label: 'Свободный выбор' },
    { value: 'theme', label: 'По категории Добро.рф' },
    { value: 'project', label: 'По проекту Добро.рф' },
    { value: 'free_topic', label: 'По произвольной теме' }
    //{ value: 'university_passport', label: 'По паспорту проекта' }
];

export const PROJECT_INPUT_FIELDS = [
    { key: 'title', label: 'Название проекта', required: true },
    { key: 'description', label: 'Описание проекта', required: true },
    { key: 'problem_statement', label: 'Социальная проблема' },
    { key: 'goal', label: 'Цель проекта' },
    { key: 'tasks', label: 'Задачи проекта' },
    { key: 'target_audience', label: 'Целевая аудитория' },
    { key: 'desired_product', label: 'Ожидаемый результат', required: true },
    { key: 'roadmap_activities', label: 'Мероприятия дорожной карты', passportOnly: true },
    { key: 'result_indicators', label: 'Показатели результативности', passportOnly: true }
];
