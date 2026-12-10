import { describe, expect, it } from 'vitest';
import { COURSES_NAMES } from '@constants';
import { buildCoursesColumns, buildCoursesRows } from './buildCoursesTable';

describe('Таблица курсов', () => {
    it.each([
        [0, 0],
        [0.2, 20],
        [0.125, 12.5],
        [1, 100],
        ['0.6', 60],
        [null, null],
        [undefined, null],
        ['', null],
        [' ', null],
        ['text', null],
        [-1, null],
        [2, null],
        [Infinity, null],
        [true, null]
    ])('переводит %s в %s процентов без подмены пропусков нулём', (raw, expected) => {
        const field = Object.keys(COURSES_NAMES)[0];
        const course = Object.freeze({ course_id: 23, [field]: raw });
        const [row] = buildCoursesRows([course]);
        expect(row[field]).toBe(expected);
        expect(row.course_id).toBe(23);
        expect(row.startedCourses).toBe(expected > 0 ? 1 : 0);
    });

    it('все курсы имеют числовые фильтры, сортировку и отдельное процентное оформление', () => {
        const columns = buildCoursesColumns().filter(column => column.contentType === 'percentage');
        expect(columns.map(column => column.id)).toEqual(Object.keys(COURSES_NAMES));
        expect(columns.every(column => column.sortable && column.filterable && column.filterType === 'number' && !column.results)).toBe(
            true
        );
        expect(buildCoursesRows()).toEqual([]);
        expect(buildCoursesRows(null)).toEqual([]);
    });
});
