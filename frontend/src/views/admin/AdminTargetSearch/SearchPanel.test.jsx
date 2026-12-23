import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import { toast } from 'react-toastify';
import { AdminService } from '@services';
import Api from '../../../api.js';
import { DEFAULT_SEARCH_INSTITUTION_NAME } from '@constants';
import { deferred } from '../../../../tests/helpers/deferred';
import SearchPanel from './SearchPanel.jsx';

vi.mock('@services', async () => ({
    AdminService: { getFilterOptions: vi.fn() },
    ProjectService: (await import('@services/ProjectService.ts')).default
}));
vi.mock('../../../api.js', () => ({ default: { getProjectPresets: vi.fn() } }));
vi.mock('react-toastify', () => ({ toast: { error: vi.fn() } }));
vi.mock('antd', async () => ({ Select: (await import('../../../../tests/helpers/TestSelect')).default }));
vi.mock('./ProjectSourceInput.jsx', () => ({ default: () => null }));
vi.mock('./ProjectSelect.jsx', () => ({
    default: ({ onChange }) => (
        <>
            <button onClick={() => onChange({ id: 1 })}>Проект 1</button>
            <button onClick={() => onChange({ id: 2 })}>Проект 2</button>
            <button onClick={() => onChange(null)}>Сбросить проект</button>
        </>
    )
}));

const response = body => ({ json: async () => body });

afterEach(() => {
    vi.clearAllMocks();
    vi.restoreAllMocks();
});

it('combines classifier activities with courses in free search and clears activities on institution change', async () => {
    const institutes = [
        { value: 42, label: DEFAULT_SEARCH_INSTITUTION_NAME },
        { value: 43, label: 'Другой вуз' }
    ];
    const activities = [
        { value: 'other', label: 'Другое' },
        { value: 'teaching', label: 'Обучение' },
        { value: 'graphic_design', label: 'Графический дизайн' }
    ];
    AdminService.getFilterOptions.mockImplementation(async institute => ({
        data: {
            institutes,
            specialties: [{ value: 11, label: 'Педагогическое образование' }],
            specialtyActivities: institute === 42 ? activities : [{ value: 'software_development', label: 'Разработка ПО' }]
        }
    }));
    const onApply = vi.fn();
    render(
        <QueryClientProvider client={new QueryClient()}>
            <SearchPanel onApply={onApply} />
        </QueryClientProvider>
    );
    await screen.findByText(DEFAULT_SEARCH_INSTITUTION_NAME);
    const mode = screen.getByLabelText('Свободный выбор');
    userEvent.selectOptions(mode, 'free');
    userEvent.click(screen.getByRole('checkbox', { name: 'Направление' }));
    userEvent.click(screen.getByRole('checkbox', { name: 'Курс' }));
    const directions = screen.getByRole('listbox', { name: 'Направление' });
    await screen.findByText('Обучение');
    expect(Array.from(directions.options, option => option.text)).toEqual(['Графический дизайн', 'Обучение', 'Другое']);
    userEvent.selectOptions(directions, ['graphic_design', 'other']);
    userEvent.selectOptions(screen.getByRole('listbox', { name: 'Курс' }), '2');
    userEvent.click(screen.getByText('Применить'));
    expect(onApply).toHaveBeenCalledWith(
        expect.objectContaining({
            direction: { enabled: true, values: { activities: ['graphic_design', 'other'] } },
            extra: { enabled: true, values: { course: [2] } }
        })
    );
    userEvent.selectOptions(screen.getByLabelText('Выберите Вуз'), '43');
    userEvent.click(screen.getByText('Показать дополнительные фильтры'));
    await screen.findByText('Разработка ПО');
    userEvent.click(screen.getByText('Применить'));
    expect(onApply.mock.lastCall[0].direction.values.activities).toEqual([]);
});

it('automatically previews the selected Dobro project and hides stale results when selection changes', async () => {
    AdminService.getFilterOptions.mockResolvedValue({
        data: { institutes: [{ value: 42, label: DEFAULT_SEARCH_INSTITUTION_NAME }], specialties: [] }
    });
    const projectResponse = id =>
        response({
            data: {
                requirements: {},
                profile: { project_id: id, interests: { [id === 1 ? 'nature_protection' : 'research']: 0.8 }, evidence: {} }
            }
        });
    const second = deferred();
    Api.getProjectPresets.mockResolvedValueOnce(projectResponse(1)).mockReturnValueOnce(second.promise);
    render(
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
            <SearchPanel onApply={vi.fn()} />
        </QueryClientProvider>
    );
    await screen.findByText(DEFAULT_SEARCH_INSTITUTION_NAME);
    fireEvent.change(screen.getByLabelText('Свободный выбор'), { target: { value: 'project' } });
    fireEvent.click(screen.getByText('Проект 1'));
    expect(await screen.findByText('Экология и природа')).toBeVisible();
    expect(screen.queryByRole('checkbox', { name: 'Направление' })).toBeNull();
    expect(Api.getProjectPresets).toHaveBeenCalledWith({ projectId: 1 });
    fireEvent.click(screen.getByText('Проект 2'));
    expect(screen.queryByText('Экология и природа')).toBeNull();
    expect(screen.getByRole('button', { name: 'Применить' })).toBeDisabled();
    second.resolve(projectResponse(2));
    expect(await screen.findByText('Образование и наука')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Применить' })).toBeEnabled();
    fireEvent.click(screen.getByText('Сбросить проект'));
    expect(screen.queryByRole('region')).toBeNull();
    expect(screen.getByRole('button', { name: 'Применить' })).toBeDisabled();
});

it('при смене категории применяет только последний пресет и переводит высокий уровень мотиватора в состояние формы', async () => {
    const first = deferred();
    const client = new QueryClient();
    const onApply = vi.fn();
    AdminService.getFilterOptions.mockResolvedValue({ data: { institutes: [{ value: 42, label: DEFAULT_SEARCH_INSTITUTION_NAME }] } });
    Api.getProjectPresets.mockReturnValueOnce(first.promise).mockResolvedValueOnce(
        response({
            data: { requirements: { motivators: { res_mot_salary: 'high' } } }
        })
    );
    render(
        <QueryClientProvider client={client}>
            <SearchPanel onApply={onApply} />
        </QueryClientProvider>
    );
    await screen.findByText(DEFAULT_SEARCH_INSTITUTION_NAME);
    userEvent.selectOptions(screen.getByLabelText('Свободный выбор'), 'theme');
    const category = screen.getByLabelText('Выберите категорию');
    userEvent.selectOptions(category, 'Экология');
    userEvent.selectOptions(category, 'Архитектура');
    expect(await screen.findByRole('checkbox', { name: 'Мотиваторы' })).toBeChecked();
    first.resolve(response({ data: { requirements: { competencies: { res_comp_planning: 'high' } } } }));
    await waitFor(() => expect(client.isFetching()).toBe(0));
    expect(screen.getByRole('checkbox', { name: 'Компетенции' })).not.toBeChecked();
    userEvent.click(screen.getByText('Применить'));
    expect(onApply.mock.lastCall[0]).toMatchObject({
        competencies: { enabled: false },
        motivators: { enabled: true, values: { res_mot_salary: 'motivator' } }
    });
});

it('после ошибки пресета предупреждает один раз и отправляет ручные требования с выбранным проектом', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    AdminService.getFilterOptions.mockResolvedValue({ data: { institutes: [{ value: 42, label: DEFAULT_SEARCH_INSTITUTION_NAME }] } });
    Api.getProjectPresets.mockResolvedValueOnce(response({ ok: false }));
    const onApply = vi.fn();
    render(
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
            <SearchPanel onApply={onApply} />
        </QueryClientProvider>
    );
    await screen.findByText(DEFAULT_SEARCH_INSTITUTION_NAME);
    userEvent.selectOptions(screen.getByLabelText('Свободный выбор'), 'project');
    userEvent.click(screen.getByText('Проект 1'));
    expect(await screen.findByRole('alert')).toHaveTextContent('вручную');
    expect(toast.error).toHaveBeenCalledTimes(1);
    expect(toast.error).toHaveBeenCalledWith(expect.stringContaining('вручную'), expect.objectContaining({ toastId: expect.any(String) }));
    userEvent.click(screen.getByText('Показать дополнительные фильтры'));
    userEvent.click(screen.getByRole('checkbox', { name: 'Компетенции' }));
    userEvent.selectOptions(screen.getByTitle('Планирование').parentElement.querySelector('select'), 'high');
    userEvent.click(screen.getByText('Применить'));
    expect(onApply).toHaveBeenCalledWith(
        expect.objectContaining({
            projectId: 1,
            competencies: expect.objectContaining({ enabled: true, values: expect.objectContaining({ res_comp_planning: 'high' }) })
        })
    );
});
