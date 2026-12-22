import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, it, vi } from 'vitest';
import { AdminService, ProjectService } from '@services';
import { DEFAULT_SEARCH_INSTITUTION_NAME } from '@constants';
import SearchPanel from './SearchPanel.jsx';

vi.mock('@services', () => ({
    AdminService: { getFilterOptions: vi.fn() },
    ProjectService: { getProjectPresets: vi.fn() }
}));
vi.mock('antd', () => ({
    Select: ({ options, onChange, value, placeholder, mode, 'aria-label': label }) => (
        <select
            aria-label={label ?? placeholder}
            multiple={mode === 'multiple'}
            value={value ?? ''}
            onChange={event => {
                const selected = Array.from(
                    event.target.selectedOptions,
                    option => options.find(item => String(item.value) === option.value)?.value
                );
                onChange(mode === 'multiple' ? selected : selected[0]);
            }}
        >
            {mode !== 'multiple' && <option value="" />}
            {options.map(option => (
                <option
                    key={option.value}
                    value={option.value}
                >
                    {option.label}
                </option>
            ))}
        </select>
    )
}));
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
    const response = id => ({
        data: {
            requirements: {},
            profile: { project_id: id, interests: { [id === 1 ? 'nature_protection' : 'research']: 0.8 }, evidence: {} }
        }
    });
    let finishSecond;
    ProjectService.getProjectPresets.mockResolvedValueOnce(response(1)).mockImplementationOnce(
        () =>
            new Promise(resolve => {
                finishSecond = resolve;
            })
    );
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
    expect(ProjectService.getProjectPresets).toHaveBeenCalledWith({ projectId: 1 });
    fireEvent.click(screen.getByText('Проект 2'));
    expect(screen.queryByText('Экология и природа')).toBeNull();
    await waitFor(() => expect(finishSecond).toBeTypeOf('function'));
    finishSecond(response(2));
    expect(await screen.findByText('Образование и наука')).toBeVisible();
    fireEvent.click(screen.getByText('Сбросить проект'));
    expect(screen.queryByRole('region')).toBeNull();
});
