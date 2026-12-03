import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { expect, it, vi } from 'vitest';
import AdminTargetSearchView from './AdminTargetSearchView';
import { exportTargetSearch } from './exportTargetSearch';

vi.mock('./exportTargetSearch', () => ({ exportTargetSearch: vi.fn().mockResolvedValue(undefined) }));
vi.mock('@services/StudentService.ts', () => ({
    default: {
        getStudentByRequirements: vi
            .fn()
            .mockResolvedValue({
                data: {
                    students: [
                        {
                            studentId: 1,
                            matchScore: 75,
                            matchBreakdown: {
                                interests: {
                                    matches: [
                                        { interest: 'research' },
                                        { interest: 'sports' },
                                        { interest: 'programming' },
                                        { interest: 'charity' }
                                    ]
                                }
                            }
                        }
                    ]
                }
            })
    }
}));
vi.mock('./SearchPanel.jsx', () => ({
    default: ({ onApply }) => (
        <>
            <button onClick={() => onApply({ projectId: 1, projectTitle: 'Проект А' })}>Искать А</button>
            <button onClick={() => onApply({ projectInput: { title: 'Своя тема' } })}>Искать тему</button>
        </>
    )
}));
vi.mock('../../../components/index.js', () => ({
    Loading: () => <div>Загрузка</div>,
    Empty: () => <div>Пусто</div>,
    Button: ({ text, onClick, disabled }) => (
        <button
            disabled={disabled}
            onClick={onClick}
        >
            {text}
        </button>
    ),
    DataTable: ({ rows, onSelectionChange, cellClickHandlers }) => (
        <>
            <button onClick={() => onSelectionChange([rows[0]])}>Выбрать студента</button>
            <button onClick={() => cellClickHandlers(rows[0], { id: 'matchedInterestsPreview' })}>{rows[0].matchedInterestsPreview}</button>
        </>
    )
}));
vi.mock('antd', () => ({
    Modal: ({ open, children, onCancel }) =>
        open ? (
            <div role="dialog">
                {children}
                <button onClick={onCancel}>Закрыть</button>
            </div>
        ) : null
}));

it('exports the selected search snapshot, opens all interests and resets selection for a new search', async () => {
    render(
        <QueryClientProvider client={new QueryClient()}>
            <AdminTargetSearchView />
        </QueryClientProvider>
    );
    fireEvent.click(screen.getByText('Искать А'));
    await screen.findByText('Выбрать студента');
    expect(screen.getByText('Выгрузить выбранные (0)')).toBeDisabled();
    fireEvent.click(screen.getByText(/…/));
    expect(screen.getByRole('dialog')).toHaveTextContent('Благотворительность');
    fireEvent.click(screen.getByText('Закрыть'));
    fireEvent.click(screen.getByText('Выбрать студента'));
    fireEvent.click(screen.getByText('Выгрузить выбранные (1)'));
    await waitFor(() => expect(exportTargetSearch).toHaveBeenCalledWith([expect.objectContaining({ studentId: 1 })], 'Проект А'));
    fireEvent.click(screen.getByText('Искать тему'));
    await screen.findByText('Выбрать студента');
    expect(screen.getByText('Выгрузить выбранные (0)')).toBeDisabled();
});
