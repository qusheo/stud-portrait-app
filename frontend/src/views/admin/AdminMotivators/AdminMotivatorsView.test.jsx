import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { Children } from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AdminService } from '@services';
import { downloadExcelWorkbook } from '@utils/utilities';
import { useAdminStore } from '@utils/store.jsx';
import { deferred } from '../../../../tests/helpers/deferred';
import AdminMotivatorsView from './AdminMotivatorsView';

vi.mock('@utils/utilities', () => ({ downloadExcelWorkbook: vi.fn() }));
vi.mock('@services', () => ({
    AdminService: {
        getFilterDescription: vi.fn().mockResolvedValue('Всё'),
        getFilterOptions: vi.fn(),
        getMotivationCounts: vi.fn(),
        getMotivatorStatistics: vi.fn()
    }
}));
vi.mock('react-select', async () => {
    const { default: TestSelect } = await import('../../../../tests/helpers/TestSelect');
    return {
        default: ({ options, value, onChange, placeholder }) => (
            <TestSelect
                options={options}
                placeholder={placeholder ?? 'Группировка'}
                value={value?.value}
                onChange={id => onChange(options.find(option => option.value === id))}
            />
        )
    };
});
vi.mock('recharts', () => ({
    ResponsiveContainer: ({ children }) => children,
    BarChart: ({ data, children, layout }) => {
        if (layout === 'vertical') return <output>{data.map(item => item.мотиваторы).join(', ')}</output>;
        const elements = Children.toArray(children);
        const axis = elements.find(item => item.props.dataKey === 'name').props;
        const bars = elements.filter(item => item.props.stackId);
        return (
            <ol aria-label={bars[0]?.props.stackId}>
                {data.map(item => (
                    <li key={item.name}>
                        {axis.tickFormatter(item[axis.dataKey])} {bars.reduce((sum, bar) => sum + item[bar.props.dataKey], 0).toFixed(2)}
                    </li>
                ))}
            </ol>
        );
    },
    Bar: () => null,
    XAxis: () => null,
    YAxis: () => null,
    CartesianGrid: () => null,
    Legend: () => null,
    Tooltip: () => null,
    Cell: () => null,
    ReferenceLine: () => null
}));

const blank = { institute: '', specialty: '', year: '' };
const saved = { institute: 42, specialty: 7, year: '2024/2025' };
function indicator(name, [high1, low1], [high2, low2]) {
    const high = (high1 + high2) / 2;
    const low = (low1 + low2) / 2;
    return {
        name,
        course_1_high: high1,
        course_1_low: low1,
        course_1_mid: 1 - high1 - low1,
        course_2_high: high2,
        course_2_low: low2,
        course_2_mid: 1 - high2 - low2,
        course_3_high: 0,
        course_3_low: 0,
        course_3_mid: 0,
        course_4_high: 0,
        course_4_low: 0,
        course_4_mid: 0,
        all_high: high,
        all_low: low,
        all_mid: 1 - high - low
    };
}
const counts = {
    data: [indicator('res_mot_salary', [0.32, 0.08], [0.13, 0.04]), indicator('res_mot_career', [0.05, 0.31], [0.24, 0.01])]
};
const change = (name, value) => fireEvent.change(screen.getByLabelText(name), { target: { value } });
let client;

function renderView() {
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
        <QueryClientProvider client={client}>
            <AdminMotivatorsView />
        </QueryClientProvider>
    );
}

beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
    useAdminStore.setState({ savedFilters: { Admin: blank } });
    AdminService.getFilterOptions.mockResolvedValue({
        data: {
            institutes: [
                { value: 42, label: 'ТюмГУ' },
                { value: 43, label: 'Другой вуз' }
            ],
            specialties: [{ value: 7, label: 'Дизайн' }],
            years: [{ value: saved.year, label: saved.year }]
        }
    });
    AdminService.getMotivationCounts.mockResolvedValue(counts);
    AdminService.getMotivatorStatistics.mockResolvedValue({ data: [] });
});

afterEach(() => {
    client.clear();
    vi.restoreAllMocks();
    localStorage.clear();
});

it('не объявляет отсутствие данных, пока меняется вуз, и сбрасывает направление без сброса года', async () => {
    const next = deferred();
    useAdminStore.getState().saveFilters('Admin', saved);
    AdminService.getMotivationCounts.mockResolvedValueOnce(counts).mockReturnValueOnce(next.promise);
    renderView();
    await screen.findByText('Зарплата');
    expect(AdminService.getMotivationCounts).toHaveBeenCalledTimes(1);
    expect(AdminService.getMotivationCounts).toHaveBeenCalledWith(42, 7, saved.year);
    change('Институт...', '43');
    expect(AdminService.getMotivationCounts).toHaveBeenLastCalledWith(43, '', saved.year);
    expect(screen.getByText('Загрузка диаграммы...')).toBeInTheDocument();
    expect(screen.queryByText('Зарплата')).toBeNull();
    expect(screen.queryByText('Нет данных для отображения')).toBeNull();
    next.resolve({ data: [] });
    await screen.findByText('Нет данных для отображения');
    expect(screen.queryByText('Загрузка диаграммы...')).toBeNull();
});

it('после сброса не восстанавливает старый вуз, направление и год при повторном входе', async () => {
    useAdminStore.getState().saveFilters('Admin', saved);
    const view = renderView();
    await screen.findByText('Зарплата');
    fireEvent.click(screen.getByText('Сбросить'));
    expect(useAdminStore.getState().savedFilters.Admin).toEqual(blank);
    view.unmount();
    client.clear();
    AdminService.getMotivationCounts.mockClear();
    renderView();
    await screen.findByText('Зарплата');
    expect(AdminService.getMotivationCounts).toHaveBeenCalledTimes(1);
    expect(AdminService.getMotivationCounts).toHaveBeenCalledWith('', '', '');
    expect(screen.getByText('Сбросить')).toBeDisabled();
});

it('при смене курса сохраняет подписи столбцов при независимой сортировке мотиваторов и демотиваторов', async () => {
    renderView();
    const columns = name =>
        within(screen.getByRole('list', { name }))
            .getAllByRole('listitem')
            .map(node => node.textContent);
    const firstCourse = await screen.findByRole('checkbox', { name: '1 Курс' });
    expect(columns('positive')).toEqual(['Зарплата 0.45', 'Карьера 0.29']);
    expect(columns('negative')).toEqual(['Карьера 0.32', 'Зарплата 0.12']);
    fireEvent.click(firstCourse);
    expect(columns('positive')).toEqual(['Карьера 0.24', 'Зарплата 0.13']);
    expect(columns('negative')).toEqual(['Зарплата 0.04', 'Карьера 0.01']);
    expect(AdminService.getMotivationCounts).toHaveBeenCalledTimes(1);
});

it('при отключении М и Д переносит название к первой оставшейся строке нужного показателя и выгружает только Н', async () => {
    renderView();
    fireEvent.click(await screen.findByRole('button', { name: /Таблица/ }));
    fireEvent.click(screen.getByRole('checkbox', { name: 'М' }));
    const salary = screen.getByRole('cell', { name: 'Зарплата' });
    expect(salary).toHaveAttribute('rowspan', '2');
    expect(within(salary.closest('tr')).getByText('Д')).toBeInTheDocument();
    expect(within(salary.closest('tr')).getByText('0.06')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('checkbox', { name: 'Д' }));
    const career = screen.getByRole('cell', { name: 'Карьера' });
    expect(career).toHaveAttribute('rowspan', '1');
    expect(within(career.closest('tr')).getByText('Н')).toBeInTheDocument();
    expect(within(career.closest('tr')).getByText('0.695')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Скачать'));
    await waitFor(() => expect(downloadExcelWorkbook).toHaveBeenCalledTimes(1));
    const sheet = downloadExcelWorkbook.mock.calls[0][0].worksheets[0];
    expect(sheet.rowCount).toBe(4);
    expect(sheet.getRow(3).values.slice(1, 3)).toEqual(['Зарплата', 'Н']);
    expect(sheet.getRow(4).values.slice(1, 3)).toEqual(['Карьера', 'Н']);
    expect(sheet.getRow(4).getCell(7).value).toBeCloseTo(0.695);
});

it('не подменяет выбранный курс запоздавшей статистикой направлений и не строит график до выбора', async () => {
    const specialties = deferred();
    const courses = deferred();
    AdminService.getMotivatorStatistics.mockReturnValueOnce(specialties.promise).mockReturnValueOnce(courses.promise);
    renderView();
    await screen.findByText('Загрузка статистики...');
    change('Группировка', 'course');
    expect(AdminService.getMotivatorStatistics).toHaveBeenLastCalledWith({ ...blank, group_by: 'course' });
    expect(screen.queryByText(/Нет данных для отображения/)).toBeNull();
    courses.resolve({
        data: [
            {
                id: 2,
                name: 'Второй курс',
                motivators: {
                    res_mot_salary: { motivator_percent: 36, demotivator_percent: 5, total_count: 81 }
                }
            }
        ]
    });
    await screen.findByText('Второй курс');
    expect(screen.queryByText('Статистика мотиваторов')).toBeNull();
    change('Выберите курс...', '2');
    expect(screen.getByText('81')).toBeInTheDocument();
    specialties.resolve({ data: [{ id: 7, name: 'Старое направление' }] });
    await waitFor(() => expect(client.isFetching()).toBe(0));
    expect(screen.queryByText('Старое направление')).toBeNull();
    expect(screen.getByLabelText('Выберите курс...')).toHaveValue('2');
    expect(screen.getByText('81')).toBeInTheDocument();
});
