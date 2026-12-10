import { COURSES_NAMES } from '@constants';

/** Конфигурация таблицы курсов: числовые проценты остаются числами для фильтрации и сортировки. */
export const buildCoursesColumns = () => [
    { id: 'participantName', title: 'Участник', width: 220, sortable: true, searchable: true, tooltip: true },
    { id: 'startedCourses', title: 'Начато курсов', width: 130, sortable: true, filterable: true, filterType: 'number' },
    ...Object.entries(COURSES_NAMES).map(([id, title]) => ({
        id,
        title,
        width: 150,
        sortable: true,
        filterable: true,
        filterType: 'number',
        contentType: 'percentage',
        tooltip: true
    }))
];

const toPercentage = value => {
    if (value == null || value === '' || (typeof value !== 'number' && typeof value !== 'string')) return null;
    if (typeof value === 'string' && !value.trim()) return null;
    const number = Number(value);
    return Number.isFinite(number) && number >= 0 && number <= 1 ? Number((number * 100).toFixed(1)) : null;
};

/** Переводит доли API в проценты; отсутствие результата отличается от нулевого прогресса. */
export const buildCoursesRows = (courses = []) =>
    (courses ?? []).map(course => {
        const progress = Object.fromEntries(Object.keys(COURSES_NAMES).map(field => [field, toPercentage(course[field])]));
        return {
            course_id: course.course_id,
            participantName: course.participant?.part_name ?? '—',
            startedCourses: Object.values(progress).filter(value => value > 0).length,
            ...progress
        };
    });
