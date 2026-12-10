import { describe, expect, it } from 'vitest';

import { COMPETENCIES_NAMES, MOTIVATORS_NAMES, VALUES_NAMES } from '@constants';
import { expandFilters } from './AdminResultsView.jsx';

describe('Фильтры результатов', () => {
    it.each([COMPETENCIES_NAMES, MOTIVATORS_NAMES, VALUES_NAMES])(
        'разворачивает каждую группу, сохраняя ID и граничные значения',
        names => {
            const fields = Object.keys(names);
            const filters = Object.freeze([
                Object.freeze({ id: 'saved', type: 'numeric', fields: Object.freeze(fields), min: 200, max: 800 })
            ]);
            const expanded = expandFilters(filters);
            expect(expanded.map(filter => filter.field)).toEqual(fields);
            expect(new Set(expanded.map(filter => filter.id)).size).toBe(fields.length);
            expect(expanded.every(filter => filter.min === 200 && filter.max === 800)).toBe(true);
        }
    );

    it('обрабатывает пустой список, пустые поля и базовые фильтры с числовыми ID', () => {
        expect(expandFilters([])).toEqual([]);
        expect(expandFilters([{ id: 1, type: 'numeric', fields: [], min: 200, max: 800 }])).toEqual([]);
        expect(expandFilters([{ id: 1, type: 'numeric', min: 200, max: 800 }])).toEqual([]);
        const basic = { id: 2, type: 'basic', field: 'institution', selectedValues: [16, 20] };
        expect(expandFilters([basic])).toEqual([basic]);
        expect(expandFilters([{ id: 3, type: 'numeric', field: 'legacy', fields: ['current'], min: 400, max: 400 }])[0].field).toBe(
            'current'
        );
    });

    it('применяет общий диапазон ко всем выбранным компетенциям', () => {
        const fields = Object.keys(COMPETENCIES_NAMES);
        const expanded = expandFilters([{ id: 1, type: 'numeric', fields, min: 400, max: 800 }]);

        expect(expanded).toHaveLength(fields.length);
        expect(expanded.map(filter => filter.field)).toEqual(fields);
        expect(expanded.every(filter => filter.min === 400 && filter.max === 800)).toBe(true);
    });

    it('сохраняет множественный выбор значений базового фильтра', () => {
        const filter = {
            id: 2,
            type: 'basic',
            field: 'institution',
            selectedValues: ['Вуз 1', 'Вуз 2']
        };

        expect(expandFilters([filter])).toEqual([filter]);
    });

    it('поддерживает сохранённые фильтры с одним показателем', () => {
        const expanded = expandFilters([{ id: 3, type: 'numeric', field: 'res_comp_leadership', min: 600, max: 800 }]);

        expect(expanded).toEqual([
            {
                id: '3_res_comp_leadership',
                type: 'numeric',
                field: 'res_comp_leadership',
                min: 600,
                max: 800
            }
        ]);
    });
});
