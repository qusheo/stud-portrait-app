import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { AdminService } from '@services';
import { downloadExcelWorkbook } from '@utils/utilities';
import { useAdminStore } from '@utils/store.jsx';
import { COMPETENCIES_NAMES, FIELD_NAMES, MOTIVATORS_NAMES, VALUES_NAMES } from '@constants';
import { toast } from 'react-toastify';
import AdminResultsView from '../../src/views/admin/AdminResults/AdminResultsView.jsx';
import { deferred } from '../helpers/deferred';

vi.mock('@services', () => ({ AdminService: { postDataseshExtractData: vi.fn() } }));
vi.mock('@utils/utilities', () => ({ downloadExcelWorkbook: vi.fn() }));
vi.mock('react-toastify', () => ({ toast: { warning: vi.fn(), error: vi.fn() } }));
vi.mock('@components/ui/StudentModal.jsx', () => ({ default: () => null }));

const competence = Object.keys(COMPETENCIES_NAMES)[0];
const motivator = Object.keys(MOTIVATORS_NAMES)[0];
const value = Object.keys(VALUES_NAMES)[0];
const result = (id, rsvId = `RSV-${id}`) => ({
    res_id: id,
    res_year: '2025/2026',
    institution: 'ТюмГУ',
    participant: { part_id: 999, part_rsv_id: rsvId, part_gender: 'М' },
    competences: { [competence]: 650 },
    motivators: { [motivator]: 0 },
    values: { [value]: null }
});
const response = {
    results: [result(101), result(102)],
    filtered_count: 2,
    available_values: { res_year: ['2024/2025', '2025/2026'], institution: ['ТюмГУ'] }
};
let client;

function GroupingDestination() {
    return <pre data-testid="grouping-state">{JSON.stringify(useLocation().state)}</pre>;
}

function renderResults(settings = {}) {
    useAdminStore.setState({ resultsView: { filters: [], hiddenColumns: [], ...settings } });
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
        <QueryClientProvider client={client}>
            <MemoryRouter initialEntries={['/admin/results']}>
                <Routes>
                    <Route
                        path="/admin/results"
                        element={<AdminResultsView />}
                    />
                    <Route
                        path="/admin/grouping"
                        element={<GroupingDestination />}
                    />
                </Routes>
            </MemoryRouter>
        </QueryClientProvider>
    );
}

async function ready() {
    await screen.findByText('RSV-101');
}

function selectRow(index = 0) {
    fireEvent.click(document.querySelectorAll('tbody input[type="checkbox"]')[index]);
}

async function choose(label, option) {
    const input = screen.getByRole('combobox', { name: label });
    fireEvent.mouseDown(input);
    fireEvent.change(input, { target: { value: option } });
    const item = await waitFor(() => {
        const found = [...document.querySelectorAll('.ant-select-item-option-content')].find(node => node.textContent === option);
        expect(found).toBeTruthy();
        return found;
    });
    fireEvent.click(item);
    fireEvent.mouseDown(document.body);
}

async function openFilters() {
    fireEvent.click(screen.getByRole('button', { name: 'Фильтры...' }));
    return screen.findByRole('dialog', { name: 'Фильтры результатов' });
}

beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    AdminService.postDataseshExtractData.mockResolvedValue(response);
    downloadExcelWorkbook.mockResolvedValue();
    vi.stubGlobal(
        'matchMedia',
        vi.fn(() => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} }))
    );
    vi.stubGlobal(
        'ResizeObserver',
        class {
            observe() {}
            unobserve() {}
            disconnect() {}
        }
    );
    vi.stubGlobal(
        'IntersectionObserver',
        class {
            observe() {}
            disconnect() {}
        }
    );
    const getComputedStyle = window.getComputedStyle;
    vi.spyOn(window, 'getComputedStyle').mockImplementation(element => getComputedStyle(element));
});

afterEach(() => {
    cleanup();
    client?.clear();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
});

describe('ResultsView: выгрузка и выбор', () => {
    it('блокирует действия без выбора и выгружает только выбранные результаты и видимые колонки', async () => {
        const formulaText = '=HYPERLINK("https://example.test")';
        AdminService.postDataseshExtractData.mockResolvedValue({ ...response, results: [result(101), result(102, formulaText)] });
        renderResults({ hiddenColumns: ['institution'] });
        await ready();
        expect(screen.getByRole('button', { name: 'Группировка' })).toBeDisabled();
        expect(screen.getByRole('button', { name: 'Выгрузить выделенные (0)' })).toBeDisabled();
        selectRow(1);
        fireEvent.click(screen.getByRole('button', { name: 'Выгрузить выделенные (1)' }));
        await waitFor(() => expect(downloadExcelWorkbook).toHaveBeenCalledTimes(1));
        const [workbook, filename] = downloadExcelWorkbook.mock.calls[0];
        const sheet = workbook.worksheets[0];
        expect(filename).toMatch(/^selected_results_\d{4}-\d{2}-\d{2}\.xlsx$/);
        expect(sheet.rowCount).toBe(2);
        expect(sheet.columns.map(column => column.key)).not.toContain('institution');
        expect(sheet.getRow(2).getCell('rowId').value).toBe(102);
        expect(sheet.getRow(2).getCell('participant').value).toBe(formulaText);
        expect(sheet.getRow(2).getCell(competence).value).toBe(650);
        expect(sheet.getRow(2).getCell(motivator).value).toBe('');
        expect(sheet.getRow(2).getCell(value).value).toBe('');
        expect(sheet.getRow(1).font.bold).toBe(true);
        expect(sheet.views[0]).toMatchObject({ state: 'frozen', ySplit: 1 });
        // Проверяем сериализацию реального XLSX, включая строку, похожую на формулу.
        const restored = new workbook.constructor();
        await restored.xlsx.load(await workbook.xlsx.writeBuffer());
        expect(restored.worksheets[0].getRow(2).getCell(sheet.getColumn('participant').number).value).toBe(formulaText);
    });

    it('блокирует повторную выгрузку, сообщает об ошибке и позволяет повторить', async () => {
        let rejectDownload;
        downloadExcelWorkbook.mockImplementationOnce(
            () =>
                new Promise((resolve, reject) => {
                    rejectDownload = reject;
                })
        );
        vi.spyOn(console, 'error').mockImplementation(() => {});
        renderResults();
        await ready();
        selectRow();
        fireEvent.click(screen.getByRole('button', { name: 'Выгрузить выделенные (1)' }));
        expect(screen.getByRole('button', { name: 'Загрузка...' })).toBeDisabled();
        await act(async () => rejectDownload(new Error('download failed')));
        expect(toast.error).toHaveBeenCalledWith('Ошибка при выгрузке данных');
        fireEvent.click(screen.getByRole('button', { name: 'Выгрузить выделенные (1)' }));
        await waitFor(() => expect(downloadExcelWorkbook).toHaveBeenCalledTimes(2));
    });

    it('сбрасывает выбор при обновлении и восстанавливается после ошибки запроса', async () => {
        renderResults();
        await ready();
        selectRow();
        AdminService.postDataseshExtractData.mockRejectedValueOnce(new Error('offline'));
        fireEvent.click(screen.getByRole('button', { name: 'Обновить' }));
        await waitFor(() => expect(screen.getByRole('button', { name: 'Обновить' })).toBeEnabled());
        expect(screen.getByRole('button', { name: 'Выгрузить выделенные (0)' })).toBeDisabled();
        fireEvent.click(screen.getByRole('button', { name: 'Обновить' }));
        await waitFor(() => expect(AdminService.postDataseshExtractData).toHaveBeenCalledTimes(3));
        await ready();
    });
});

describe('ResultsView: фильтры', () => {
    it.each([
        { id: 1, type: 'basic', field: 'res_year', selectedValues: [] },
        { id: 1, type: 'numeric', fields: [], min: 400, max: 800 },
        { id: 1, type: 'numeric', fields: [competence], min: null, max: 800 },
        { id: 1, type: 'numeric', fields: [competence], min: '400', max: 800 },
        { id: 1, type: 'numeric', fields: [competence], min: 800, max: 200 }
    ])('не применяет незаполненный или повреждённый сохранённый фильтр: %j', async filter => {
        renderResults({ filters: [filter] });
        await ready();
        const dialog = await openFilters();
        expect(within(dialog).getByRole('button', { name: 'Применить' })).toBeDisabled();
    });

    it('показывает загрузку до пустого ответа и блокирует действия для пустой таблицы', async () => {
        const request = deferred();
        AdminService.postDataseshExtractData.mockReturnValueOnce(request.promise);
        renderResults();
        expect(screen.getByText('Загрузка данных...')).toBeInTheDocument();
        expect(screen.queryByText(/Показано:/)).toBeNull();
        expect(screen.queryByText('Нет данных')).not.toBeInTheDocument();
        request.resolve({ results: [], filtered_count: 0, available_values: {} });
        expect(await screen.findByText('Нет данных')).toBeInTheDocument();
        expect(screen.getByText(/Показано: 0 из 0/)).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Загрузить ещё' })).not.toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Группировка' })).toBeDisabled();
    });

    it('при догрузке запрашивает увеличенный лимит и сохраняет выделение по ID после изменения порядка строк', async () => {
        const next = deferred();
        AdminService.postDataseshExtractData.mockResolvedValueOnce({ ...response, filtered_count: 3 }).mockReturnValueOnce(next.promise);
        renderResults();
        await ready();
        selectRow(1);
        fireEvent.click(screen.getByRole('button', { name: 'Загрузить ещё' }));
        expect(AdminService.postDataseshExtractData).toHaveBeenLastCalledWith([], 0, 2000);
        expect(screen.queryByText(/Показано: 0 из 0/)).toBeNull();
        expect(screen.queryByText('Нет данных')).toBeNull();
        next.resolve({ ...response, results: [result(102), result(101), result(103)], filtered_count: 3 });
        await screen.findByText('RSV-103');
        expect(screen.getByText(/Показано: 3 из 3/)).toBeInTheDocument();
        expect(screen.queryByText('Загрузить ещё')).toBeNull();
        expect(within(screen.getByText('RSV-102').closest('tr')).getByRole('checkbox')).toBeChecked();
        expect(within(screen.getByText('RSV-101').closest('tr')).getByRole('checkbox')).not.toBeChecked();
    });

    it('не заменяет новую выборку опоздавшим ответом на прежние фильтры', async () => {
        let resolveOld;
        AdminService.postDataseshExtractData.mockReturnValueOnce(
            new Promise(resolve => {
                resolveOld = resolve;
            })
        );
        renderResults();
        await waitFor(() => expect(AdminService.postDataseshExtractData).toHaveBeenCalledTimes(1));
        act(() =>
            useAdminStore
                .getState()
                .setResultsView({ filters: [{ id: 1, type: 'basic', field: 'res_year', selectedValues: ['2025/2026'] }] })
        );
        await ready();
        await act(async () => resolveOld({ ...response, results: [result(777, 'Старая выборка')] }));
        expect(screen.getByText('RSV-101')).toBeInTheDocument();
        expect(screen.queryByText('Старая выборка')).not.toBeInTheDocument();
    });

    it('не применяет незаполненный фильтр, отменяет черновик и сохраняет множественный выбор', async () => {
        renderResults();
        await ready();
        let dialog = await openFilters();
        await choose('Добавить фильтр', 'Учебный год');
        expect(within(dialog).getByRole('button', { name: 'Применить' })).toBeDisabled();
        await choose('Учебный год', '2025/2026');
        fireEvent.click(within(dialog).getByRole('button', { name: 'Отмена' }));
        expect(useAdminStore.getState().resultsView.filters).toEqual([]);
        expect(AdminService.postDataseshExtractData).toHaveBeenCalledTimes(1);
        dialog = await openFilters();
        expect(within(dialog).queryByRole('combobox', { name: 'Учебный год' })).not.toBeInTheDocument();
        await choose('Добавить фильтр', 'Учебный год');
        await choose('Учебный год', '2025/2026');
        await choose('Учебный год', '2024/2025');
        selectRow();
        fireEvent.click(within(dialog).getByRole('button', { name: 'Применить' }));
        await waitFor(() =>
            expect(AdminService.postDataseshExtractData).toHaveBeenLastCalledWith(
                [expect.objectContaining({ type: 'basic', field: 'res_year', selectedValues: ['2025/2026', '2024/2025'] })],
                0,
                1000
            )
        );
        expect(screen.getByRole('button', { name: 'Группировка' })).toBeDisabled();
        expect(JSON.parse(localStorage.getItem('admin-filters')).state.resultsView.filters).toHaveLength(1);
    });

    it.each([
        ['Компетенции', COMPETENCIES_NAMES],
        ['Мотиваторы', MOTIVATORS_NAMES],
        ['Ценности', VALUES_NAMES]
    ])('разворачивает группу %s и проверяет пустые и перевёрнутые границы', async (group, names) => {
        renderResults();
        await ready();
        const dialog = await openFilters();
        await choose('Добавить фильтр', `Все: ${group.toLowerCase()}`);
        const min = screen.getByRole('spinbutton', { name: `От: ${group}` });
        const max = screen.getByRole('spinbutton', { name: `До: ${group}` });
        const apply = within(dialog).getByRole('button', { name: 'Применить' });
        fireEvent.change(min, { target: { value: '' } });
        expect(apply).toBeDisabled();
        fireEvent.change(min, { target: { value: '700' } });
        fireEvent.change(max, { target: { value: '600' } });
        expect(apply).toBeDisabled();
        fireEvent.change(min, { target: { value: '600' } });
        expect(apply).toBeEnabled();
        fireEvent.click(apply);
        await waitFor(() => expect(AdminService.postDataseshExtractData).toHaveBeenCalledTimes(2));
        const [filters] = AdminService.postDataseshExtractData.mock.calls.at(-1);
        expect(filters.map(filter => filter.field)).toEqual(Object.keys(names));
        expect(filters.every(filter => filter.min === 600 && filter.max === 600)).toBe(true);
    });

    it('сбрасывает фильтры, выбор и лимит загрузки, сохраняя настройки колонок', async () => {
        AdminService.postDataseshExtractData.mockResolvedValue({ ...response, filtered_count: 3000 });
        renderResults({ filters: [{ id: 1, type: 'basic', field: 'res_year', selectedValues: ['2025/2026'] }], hiddenColumns: ['center'] });
        await ready();
        fireEvent.click(screen.getByRole('button', { name: 'Загрузить ещё' }));
        await waitFor(() => expect(AdminService.postDataseshExtractData).toHaveBeenLastCalledWith(expect.any(Array), 0, 2000));
        await ready();
        selectRow();
        const dialog = await openFilters();
        fireEvent.click(within(dialog).getByRole('button', { name: 'Сбросить все' }));
        await waitFor(() => expect(AdminService.postDataseshExtractData).toHaveBeenLastCalledWith([], 0, 1000));
        expect(useAdminStore.getState().resultsView).toEqual({ filters: [], hiddenColumns: ['center'] });
        expect(screen.getByRole('button', { name: 'Группировка' })).toBeDisabled();
    });

    it('позволяет удалить последний фильтр и применить пустую выборку фильтров', async () => {
        renderResults({ filters: [{ id: 1, type: 'basic', field: 'res_year', selectedValues: ['2025/2026'] }] });
        await ready();
        const dialog = await openFilters();
        fireEvent.click(screen.getByRole('button', { name: 'Удалить фильтр: Учебный год' }));
        const apply = within(dialog).getByRole('button', { name: 'Применить' });
        expect(apply).toBeEnabled();
        fireEvent.click(apply);
        await waitFor(() => expect(AdminService.postDataseshExtractData).toHaveBeenLastCalledWith([], 0, 1000));
    });
});

describe('ResultsView: группировка и колонки', () => {
    it('изменяет отдельную колонку и группу с частичным выбором, сохраняя фильтры', async () => {
        const filters = [{ id: 1, type: 'basic', field: 'res_year', selectedValues: ['2025/2026'] }];
        renderResults({ filters, hiddenColumns: [competence] });
        await ready();
        fireEvent.click(screen.getByRole('button', { name: 'Колонки' }));
        const selector = within(document.querySelector('.column-selector'));
        const group = selector.getByRole('checkbox', { name: /^Компетенции/ });
        expect(group.indeterminate).toBe(true);
        fireEvent.click(group);
        expect(useAdminStore.getState().resultsView.hiddenColumns).toEqual(Object.keys(COMPETENCIES_NAMES));
        fireEvent.click(group);
        expect(useAdminStore.getState().resultsView.hiddenColumns).toEqual([]);
        fireEvent.click(selector.getByRole('checkbox', { name: FIELD_NAMES.center, exact: true }));
        expect(useAdminStore.getState().resultsView.hiddenColumns).toEqual(['center']);
        expect(useAdminStore.getState().resultsView.filters).toEqual(filters);
    });

    it('различает результаты одного участника и выгружает строки без вложенных данных', async () => {
        AdminService.postDataseshExtractData.mockResolvedValue({ ...response, results: [...response.results, { res_id: 103 }] });
        renderResults();
        await ready();
        fireEvent.click(document.querySelector('thead input'));
        fireEvent.click(screen.getByRole('button', { name: 'Выгрузить выделенные (3)' }));
        await waitFor(() => expect(downloadExcelWorkbook).toHaveBeenCalledTimes(1));
        const sheet = downloadExcelWorkbook.mock.calls[0][0].worksheets[0];
        expect(sheet.rowCount).toBe(4);
        expect([2, 3, 4].map(row => sheet.getRow(row).getCell('rowId').value)).toEqual([101, 102, 103]);
        expect(sheet.getRow(4).getCell('participant').value).toBe('');
        expect(sheet.getRow(4).getCell(competence).value).toBe('');
    });
    it.each(['res_year', 'part_gender', 'center', 'institution', 'edu_level', 'res_course_num', 'study_form', 'specialty'])(
        'передаёт ID результатов и фильтры при группировке: %s',
        async field => {
            renderResults({ filters: [{ id: 9, type: 'numeric', fields: [competence], min: 400, max: 800 }] });
            await ready();
            selectRow(1);
            fireEvent.click(screen.getByRole('button', { name: 'Группировка' }));
            expect(screen.getByRole('button', { name: 'Перейти к группировке' })).toBeDisabled();
            await choose('Столбец для группировки', FIELD_NAMES[field]);
            fireEvent.click(screen.getByRole('button', { name: 'Перейти к группировке' }));
            expect(JSON.parse(screen.getByTestId('grouping-state').textContent)).toEqual({
                selectedIds: [102],
                groupingColumn: field,
                filters: [{ id: `9_${competence}`, type: 'numeric', field: competence, min: 400, max: 800 }]
            });
        }
    );

    it('отменяет группировку, скрывает и возвращает все колонки без потери выбора', async () => {
        renderResults();
        await ready();
        selectRow();
        fireEvent.click(screen.getByRole('button', { name: 'Группировка' }));
        fireEvent.click(within(document.querySelector('.ModalWindow')).getByRole('button', { name: 'Отмена' }));
        expect(screen.queryByTestId('grouping-state')).not.toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Колонки' }));
        fireEvent.click(screen.getByRole('button', { name: 'Скрыть все' }));
        expect(document.querySelectorAll('th.data-table__header')).toHaveLength(1);
        fireEvent.click(screen.getByRole('button', { name: 'Показать все' }));
        expect(useAdminStore.getState().resultsView.hiddenColumns).toEqual([]);
        expect(screen.getByRole('button', { name: 'Выгрузить выделенные (1)' })).toBeEnabled();
    });
});
