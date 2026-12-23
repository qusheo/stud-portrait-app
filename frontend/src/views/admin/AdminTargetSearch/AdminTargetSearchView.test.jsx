import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { DEFAULT_SEARCH_INSTITUTION_NAME } from '@constants';
import { AdminService, ProjectService } from '@services';
import StudentService from '@services/StudentService.ts';
import { deferred } from '../../../../tests/helpers/deferred';
import AdminTargetSearchView from './AdminTargetSearchView';
import { exportTargetSearch } from './exportTargetSearch';

vi.mock('./exportTargetSearch', () => ({ exportTargetSearch: vi.fn().mockResolvedValue(undefined) }));
vi.mock('@services/StudentService.ts', () => ({ default: { getStudentByRequirements: vi.fn() } }));
vi.mock('@services', () => ({
    AdminService: { getFilterOptions: vi.fn() },
    ProjectService: { getProjectPresets: vi.fn(), getProjects: vi.fn(), analyzeFreeTopic: vi.fn() }
}));
vi.mock('../../../components/index.js', async () => ({
    DataTable: (await import('@components/tables/DataTable')).default,
    Button: (await import('@ui/Button')).default,
    Loading: (await import('@ui/Loading')).default,
    Empty: (await import('@ui/Empty')).default
}));
vi.mock('antd', async () => ({
    Select: (await import('../../../../tests/helpers/TestSelect')).default,
    Input: { TextArea: ({ autoSize, ...props }) => <textarea {...props} /> },
    Empty: ({ description }) => <div>{description}</div>,
    Modal: ({ open, children, onCancel }) =>
        open ? (
            <div role="dialog">
                {children}
                <button onClick={onCancel}>Закрыть</button>
            </div>
        ) : null
}));

const firstStudent = {
    studentId: 1,
    studentName: 'Мария',
    matchScore: 75,
    matchBreakdown: {
        interests: { matches: ['research', 'sports', 'programming', 'charity'].map(interest => ({ interest })) }
    }
};
const result = (...students) => ({ data: { students } });
const change = (label, value) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const apply = () => fireEvent.click(screen.getByRole('button', { name: 'Применить' }));
const rowCheckbox = name => within(screen.getByText(name).closest('tr')).getByRole('checkbox');
let client;

beforeEach(() => {
    vi.clearAllMocks();
    class Observer {
        observe() {}
        unobserve() {}
        disconnect() {}
    }
    vi.stubGlobal('ResizeObserver', Observer);
    vi.stubGlobal('IntersectionObserver', Observer);
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    AdminService.getFilterOptions.mockResolvedValue({
        data: {
            institutes: [
                { value: 42, label: DEFAULT_SEARCH_INSTITUTION_NAME },
                { value: 43, label: 'Другой вуз' }
            ]
        }
    });
    ProjectService.getProjects.mockResolvedValue({
        data: [
            { id: 1, title: 'Проект А' },
            { id: 2, title: 'Проект Б' }
        ]
    });
    ProjectService.getProjectPresets.mockResolvedValue({ data: { requirements: { competencies: { res_comp_planning: 'high' } } } });
    StudentService.getStudentByRequirements.mockResolvedValue(result(firstStudent));
});

afterEach(() => {
    client.clear();
    vi.unstubAllGlobals();
});

async function startSearch(mode = 'project') {
    render(
        <QueryClientProvider client={client}>
            <AdminTargetSearchView />
        </QueryClientProvider>
    );
    await screen.findByText(DEFAULT_SEARCH_INSTITUTION_NAME);
    change('Свободный выбор', mode);
    if (mode === 'project') {
        await screen.findByText('Проект А');
        change('Начните вводить название проекта', '1');
    } else if (mode === 'theme') {
        change('Выберите категорию', 'Экология');
    } else {
        const input = { title: 'Парк', description: 'Создать парк', desired_product: 'План парка' };
        ProjectService.analyzeFreeTopic.mockResolvedValue({ data: { project_input: input, requirements: {}, warnings: [] } });
        change('Название проекта', input.title);
        change('Описание проекта', input.description);
        change('Ожидаемый результат', input.desired_product);
        fireEvent.click(screen.getByText('Проанализировать тему'));
    }
    await screen.findByText(/Проверьте предложенные требования/);
    expect(StudentService.getStudentByRequirements).not.toHaveBeenCalled();
    apply();
}

it.each([
    ['категории', 'theme', 'Выберите категорию', 'Архитектура'],
    ['проекта', 'project', 'Начните вводить название проекта', '2'],
    ['режима', 'project', 'Свободный выбор', 'free'],
    ['вуза', 'project', 'Выберите Вуз', '43'],
    ['текста темы', 'free_topic', 'Название проекта', 'Другая тема']
])('при смене %s сразу убирает строки и выгрузку до нового применения', async (_, mode, label, value) => {
    await startSearch(mode);
    await screen.findByText('Мария');
    fireEvent.click(rowCheckbox('Мария'));
    expect(screen.getByText('Выгрузить выбранные (1)')).toBeEnabled();
    change(label, value);
    expect(screen.queryByText('Мария')).toBeNull();
    expect(screen.queryByRole('table')).toBeNull();
    expect(screen.queryByText(/Выгрузить выбранные/)).toBeNull();
    expect(screen.queryByText('Ничего не найдено')).toBeNull();
    await waitFor(() => expect(client.isFetching()).toBe(0));
    expect(StudentService.getStudentByRequirements).toHaveBeenCalledTimes(1);
    expect(screen.queryByText('Мария')).toBeNull();
});

it('при возврате к проекту не открывает кешированную выдачу без применения и сбрасывает диалог интересов', async () => {
    await startSearch();
    await screen.findByText('Мария');
    fireEvent.click(rowCheckbox('Мария'));
    fireEvent.click(screen.getByText(/…/));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    change('Начните вводить название проекта', '2');
    expect(screen.queryByRole('dialog')).toBeNull();
    await screen.findByText(/Проверьте предложенные требования/);
    change('Начните вводить название проекта', '1');
    expect(screen.queryByText('Мария')).toBeNull();
    expect(screen.getByRole('checkbox', { name: 'Компетенции' })).toBeChecked();
    apply();
    expect(rowCheckbox('Мария')).not.toBeChecked();
    expect(screen.getByText('Выгрузить выбранные (0)')).toBeDisabled();
    expect(StudentService.getStudentByRequirements).toHaveBeenCalledTimes(1);
});

it('не возвращает старые строки, если ответ первого проекта пришёл после второго', async () => {
    const first = deferred();
    const second = deferred();
    StudentService.getStudentByRequirements.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    await startSearch();
    expect(screen.getByText('Поиск студентов...')).toBeInTheDocument();
    expect(screen.queryByRole('table')).toBeNull();
    expect(screen.queryByText('Ничего не найдено')).toBeNull();
    change('Начните вводить название проекта', '2');
    expect(screen.queryByText('Поиск студентов...')).toBeNull();
    await screen.findByText(/Проверьте предложенные требования/);
    apply();
    expect(StudentService.getStudentByRequirements).toHaveBeenLastCalledWith(expect.objectContaining({ projectId: 2 }));
    second.resolve(result({ studentId: 2, studentName: 'Борис' }));
    await screen.findByText('Борис');
    first.resolve(result(firstStudent));
    await waitFor(() => expect(client.isFetching()).toBe(0));
    expect(screen.queryByText('Мария')).toBeNull();
    expect(rowCheckbox('Борис')).not.toBeChecked();
});

it('показывает пустой ответ только после завершения поиска и убирает его при смене вуза', async () => {
    const search = deferred();
    StudentService.getStudentByRequirements.mockReturnValueOnce(search.promise);
    await startSearch();
    expect(screen.queryByText('Ничего не найдено')).toBeNull();
    search.resolve(result());
    await screen.findByText('Ничего не найдено');
    expect(screen.queryByText('Поиск студентов...')).toBeNull();
    change('Выберите Вуз', '43');
    expect(screen.queryByText('Ничего не найдено')).toBeNull();
});

it('выгружает только выделенных для текущего проекта и при повторном применении сбрасывает выбор в кешированной таблице', async () => {
    await startSearch();
    await screen.findByText('Мария');
    fireEvent.click(screen.getByText(/…/));
    expect(screen.getByRole('dialog')).toHaveTextContent('Благотворительность');
    fireEvent.click(screen.getByText('Закрыть'));
    fireEvent.click(rowCheckbox('Мария'));
    fireEvent.click(screen.getByText('Выгрузить выбранные (1)'));
    await waitFor(() => expect(exportTargetSearch).toHaveBeenCalledWith([expect.objectContaining({ studentId: 1 })], 'Проект А'));
    apply();
    expect(screen.getByText('Выгрузить выбранные (0)')).toBeDisabled();
    expect(rowCheckbox('Мария')).not.toBeChecked();
    expect(StudentService.getStudentByRequirements).toHaveBeenCalledTimes(1);
});

it('оставляет выбор при правке курса и уровня до применения, затем показывает только новую выборку', async () => {
    await startSearch();
    await screen.findByText('Мария');
    fireEvent.click(rowCheckbox('Мария'));
    fireEvent.click(screen.getByText('Показать дополнительные фильтры'));
    fireEvent.click(screen.getByRole('checkbox', { name: 'Курс' }));
    fireEvent.change(screen.getByRole('listbox', { name: 'Курс' }), { target: { value: '2' } });
    const planning = screen.getByText('Планирование', { selector: 'span[title]' });
    fireEvent.change(within(planning.parentElement).getByRole('combobox'), { target: { value: 'medium' } });
    expect(rowCheckbox('Мария')).toBeChecked();
    expect(screen.getByText('Выгрузить выбранные (1)')).toBeEnabled();
    const next = deferred();
    StudentService.getStudentByRequirements.mockReturnValueOnce(next.promise);
    apply();
    expect(screen.queryByText('Мария')).toBeNull();
    expect(screen.queryByText('Ничего не найдено')).toBeNull();
    expect(StudentService.getStudentByRequirements).toHaveBeenLastCalledWith(
        expect.objectContaining({
            courses: [2],
            requirements: { competencies: { res_comp_planning: 'medium' } }
        })
    );
    next.resolve(result({ studentId: 2, studentName: 'Борис' }));
    await screen.findByText('Борис');
    expect(screen.getByText('Выгрузить выбранные (0)')).toBeDisabled();
});
