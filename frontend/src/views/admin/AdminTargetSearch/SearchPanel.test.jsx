import { fireEvent, render, screen, waitFor } from '@testing-library/react';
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
    Select: ({ options, onChange, value, placeholder }) => (
        <select
            aria-label={placeholder}
            value={value ?? ''}
            onChange={event => onChange(event.target.value)}
        >
            <option value="" />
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
    await waitFor(() => expect(AdminService.getFilterOptions).toHaveBeenCalledWith(42));
    fireEvent.change(screen.getByLabelText('Свободный выбор'), { target: { value: 'project' } });
    fireEvent.click(screen.getByText('Проект 1'));
    expect(await screen.findByText('Экология и природа')).toBeVisible();
    expect(ProjectService.getProjectPresets).toHaveBeenCalledWith({ projectId: 1 });
    fireEvent.click(screen.getByText('Проект 2'));
    expect(screen.queryByText('Экология и природа')).toBeNull();
    await waitFor(() => expect(finishSecond).toBeTypeOf('function'));
    finishSecond(response(2));
    expect(await screen.findByText('Образование и наука')).toBeVisible();
    fireEvent.click(screen.getByText('Сбросить проект'));
    expect(screen.queryByRole('region')).toBeNull();
});
