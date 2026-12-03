import { afterEach, expect, it } from 'vitest';
import { useAdminStore } from './store.jsx';

afterEach(() => localStorage.clear());

it('сбрасывает фильтры с названиями при миграции и сохраняет остальные настройки', async () => {
    localStorage.setItem(
        'admin-filters',
        JSON.stringify({
            version: 0,
            state: {
                savedFilters: { Admin: { institute: 'ТюмГУ', specialty: 'Информатика', year: '2024/2025' } },
                resultsView: { filters: [], hiddenColumns: ['student_name'] }
            }
        })
    );
    await useAdminStore.persist.rehydrate();
    expect(useAdminStore.getState().savedFilters.Admin).toEqual({ institute: '', specialty: '', year: '2024/2025' });
    expect(useAdminStore.getState().resultsView.hiddenColumns).toEqual(['student_name']);
});

it('восстанавливает числовые ID после повторной загрузки', async () => {
    const filters = { institute: 42, specialty: 17, year: '2024/2025' };
    useAdminStore.getState().saveFilters('Admin', filters);
    await useAdminStore.persist.rehydrate();
    expect(useAdminStore.getState().savedFilters.Admin).toEqual(filters);
});
