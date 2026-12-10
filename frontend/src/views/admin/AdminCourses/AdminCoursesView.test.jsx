import { fireEvent, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { COURSES_NAMES } from '@constants';
import { AdminService } from '@services';
import Empty from '@components/ui/Empty.jsx';
import AdminCoursesView from './AdminCoursesView.jsx';

vi.mock('@services', () => ({ AdminService: { getCourses: vi.fn() } }));
vi.mock('@components/ui/Empty.jsx', () => ({
    default: vi.fn(({ title }) => <div>{title}</div>)
}));

function renderCourses(data) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    if (data) client.setQueryData(['admin', 'courses-data'], data);
    return render(
        <QueryClientProvider client={client}>
            <AdminCoursesView />
        </QueryClientProvider>
    );
}

describe('Загрузка результатов курсов', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        vi.stubGlobal(
            'ResizeObserver',
            class {
                observe() {}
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
    });
    afterEach(() => vi.unstubAllGlobals());

    it('переходит от загрузки к таблице без промежуточного пустого состояния', async () => {
        let resolveCourses;
        AdminService.getCourses.mockReturnValue(new Promise(resolve => (resolveCourses = resolve)));
        renderCourses();

        expect(screen.getByText('Загрузка данных по курсам...')).toBeInTheDocument();
        expect(Empty).not.toHaveBeenCalled();

        resolveCourses({ courses: [{ course_id: 1, participant: { part_id: 1, part_name: 'Студент' } }] });
        expect(await screen.findByText('Студент')).toBeInTheDocument();
        expect(Empty).not.toHaveBeenCalled();
    });

    it('сразу показывает кешированные данные и сортирует без изменения кеша', () => {
        const courses = [
            { course_id: 1, participant: { part_id: 1, part_name: 'Борис' } },
            { course_id: 2, participant: { part_id: 2, part_name: 'Анна' } }
        ];
        const { container } = renderCourses({ courses });
        expect(Empty).not.toHaveBeenCalled();

        fireEvent.click(screen.getByText('Участник'));
        expect(container.querySelector('tbody tr')).toHaveTextContent('Анна');
        fireEvent.click(screen.getByText('Участник'));
        expect(container.querySelector('tbody tr')).toHaveTextContent('Борис');
        expect(courses.map(course => course.course_id)).toEqual([1, 2]);
    });

    it('показывает пустое состояние после получения пустого ответа', async () => {
        AdminService.getCourses.mockResolvedValue({ courses: [] });
        renderCourses();

        expect(await screen.findByText('Результаты образовательных курсов: нет результатов')).toBeInTheDocument();
        expect(screen.queryByText('Загрузка данных по курсам...')).not.toBeInTheDocument();
    });

    it('отображает проценты, применяет числовой фильтр 0–100 и сохраняет выбор строк', () => {
        const [field, title] = Object.entries(COURSES_NAMES)[0];
        const { container } = renderCourses({
            courses: [0, 0.4, 1, null].map((progress, index) => ({
                course_id: index + 10,
                participant: { part_id: index, part_name: `Студент ${index}` },
                [field]: progress
            }))
        });
        expect(screen.getAllByText('0%').length).toBeGreaterThan(0);
        expect(screen.getAllByText('40%').length).toBeGreaterThan(0);
        const cells = [...container.querySelectorAll('tbody tr')].map(row => row.querySelectorAll('td')[3]);
        expect(cells.map(cell => cell.textContent)).toEqual(['0%', '40%', '100%', '—']);
        expect(cells[0].style.getPropertyValue('--percentage')).toBe('0%');
        expect(cells[2].style.getPropertyValue('--percentage')).toBe('100%');
        expect(cells[3]).not.toHaveClass('data-table__cell--percentage');
        const legend = screen.getByLabelText('Шкала прогресса курсов');
        expect(
            within(legend)
                .getAllByText(/\d+%/)
                .map(node => node.textContent)
        ).toEqual(['0%', '20%', '40%', '60%', '80%', '100%']);
        const header = screen.getByText(title).closest('th');
        fireEvent.click(header.querySelector('.data-table__header-button'));
        const panel = document.querySelector('.data-table__filter-popover');
        fireEvent.change(panel.querySelector('select'), { target: { value: '>' } });
        fireEvent.change(panel.querySelector('input'), { target: { value: '50' } });
        expect(container.querySelectorAll('tbody tr')).toHaveLength(1);
        expect(container.querySelector('tbody tr')).toHaveTextContent('Студент 2');
        fireEvent.click(container.querySelector('tbody input'));
        expect(screen.getByText(/Выбрано: 1/)).toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Сбросить' }));
        expect(container.querySelectorAll('tbody tr')).toHaveLength(4);
        expect(container.querySelectorAll('.data-table__row--selected')).toHaveLength(1);
    });
});
