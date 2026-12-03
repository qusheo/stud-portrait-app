import { COMPETENCIES_NAMES, MOTIVATORS_NAMES, VALUES_NAMES, INTEREST_NAMES, MATCHED_INTEREST_PREVIEW_LIMIT } from '@constants';

const BASE_COLUMNS = [
    { id: 'studentName', title: 'Имя', width: 120, filterType: 'text' },
    { id: 'course', title: 'Курс', width: 40, filterType: 'number' },
    { id: 'specialty', title: 'Специальность', width: 200, filterType: 'text' }
];

const PROJECT_SCORE_COLUMN = {
    id: 'matchScore',
    title: 'Соответствие, %',
    width: 100,
    sortable: true,
    filterable: true,
    filterType: 'number',
    contentType: 'number'
};

const CHARACTERISTIC_GROUPS = [
    { key: 'competencies', names: COMPETENCIES_NAMES },
    { key: 'motivators', names: MOTIVATORS_NAMES },
    { key: 'values', names: VALUES_NAMES }
];

const selectedCharacteristics = (searchParams = {}) =>
    CHARACTERISTIC_GROUPS.flatMap(group => {
        const params = searchParams?.[group.key];

        if (!params?.enabled) return [];

        const chosen = Object.entries(params.values ?? {}).filter(([, level]) => level);

        // Группа включена без конкретных значений — показываем все характеристики группы
        const fields = chosen.length ? chosen.map(([field]) => field) : Object.keys(group.names);

        return fields.filter(field => field in group.names).map(field => ({ id: field, title: group.names[field] }));
    });

export const buildTargetSearchColumns = (searchParams = {}) => [
    ...BASE_COLUMNS.map(column => ({
        ...column,
        sortable: true,
        filterable: true,
        searchable: column.id === 'studentName',
        tooltip: true,
        contentType: 'text',
        results: false
    })),
    ...(searchParams?.projectId || searchParams?.projectInput
        ? [
              PROJECT_SCORE_COLUMN,
              {
                  id: 'matchedInterestsPreview',
                  title: 'Подошедшие интересы',
                  width: 260,
                  contentType: 'text',
                  cellWrap: true,
                  clickable: true
              }
          ]
        : []),
    ...selectedCharacteristics(searchParams).map(({ id, title }) => ({
        id,
        title,
        width: 90,
        sortable: true,
        filterable: true,
        filterType: 'number',
        searchable: false,
        tooltip: true,
        contentType: 'number',
        results: true
    }))
];

export function buildTargetSearchRows(students = []) {
    return students.map(student => {
        const matchedInterests = [
            ...new Set(
                (student.matchBreakdown?.interests?.matches ?? [])
                    .map(match => INTEREST_NAMES[match.interest] ?? match.interest)
                    .filter(Boolean)
            )
        ];
        const preview = matchedInterests.slice(0, MATCHED_INTEREST_PREVIEW_LIMIT).join('; ');
        return {
            ...student,
            matchedInterests,
            matchedInterestsPreview: matchedInterests.length > MATCHED_INTEREST_PREVIEW_LIMIT ? `${preview}; …` : preview || '—'
        };
    });
}
