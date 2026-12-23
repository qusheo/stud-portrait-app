import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import TeacherService from '@services/TeacherService.ts';
import { downloadExcelWorkbook } from '@utils/utilities';
import { deferred } from '../../../../tests/helpers/deferred';
import AdminTeachersView from './AdminTeachersView.jsx';

const { navigate } = vi.hoisted(() => ({
    navigate: vi.fn()
}));

vi.mock('react-router-dom', () => ({
    useNavigate: () => navigate
}));

vi.mock('@services/TeacherService.ts', () => ({
    default: {
        getTeachersTable: vi.fn()
    }
}));

vi.mock('@components/ui/Loading.jsx', () => ({
    default: ({ title }) => <div>{title}</div>
}));

vi.mock('@components/science/ScientificActivity', () => ({
    default: ({ teacherId }) => (
        <div
            data-testid="scientific-activity"
            data-teacher-id={teacherId}
        />
    )
}));

vi.mock('@components/tables/DataTable', () => ({
    default: ({ rows, cellClickHandlers, onSelectionChange }) => (
        <div>
            {!rows.length && <span>Нет данных</span>}
            {rows.map(row => (
                <div
                    key={row.rowId}
                    data-testid={`row-${row.rowId}`}
                >
                    <button
                        data-testid={`name-${row.rowId}`}
                        onClick={event => cellClickHandlers(row, { id: 'name' }, event)}
                    >
                        {row.name}
                    </button>
                    <button
                        data-testid={`disciplines-${row.rowId}`}
                        onClick={event => cellClickHandlers(row, { id: 'disciplines' }, event)}
                    >
                        Дисциплины: {Array.isArray(row.disciplines) ? row.disciplines.length : 0}
                    </button>
                    <button
                        data-testid={`education-${row.rowId}`}
                        onClick={event => cellClickHandlers(row, { id: 'education_details' }, event)}
                    >
                        Образование
                    </button>
                    <button
                        data-testid={`development-${row.rowId}`}
                        onClick={event => cellClickHandlers(row, { id: 'professional_development' }, event)}
                    >
                        Повышение
                    </button>
                    <button
                        data-testid={`select-${row.rowId}`}
                        onClick={() => onSelectionChange?.([row])}
                    >
                        Выбрать
                    </button>
                </div>
            ))}
        </div>
    )
}));

vi.mock('@components/ui/AutocompleteInput.jsx', () => ({
    default: ({ options = [], value = '', onChange }) => (
        <div>
            <input
                aria-label="Поиск преподавателя"
                value={value ?? ''}
                readOnly
            />
            {options.map(option => (
                <button
                    key={option.value}
                    onClick={() => onChange(option.value)}
                >
                    {option.label}
                </button>
            ))}
        </div>
    )
}));

vi.mock('@ui/Button', () => ({
    default: ({ text, onClick }) => <button onClick={onClick}>{text}</button>
}));

vi.mock('react-toastify', () => ({
    toast: { error: vi.fn() }
}));

vi.mock('@utils/utilities', () => ({
    downloadExcelWorkbook: vi.fn()
}));

const teacher = {
    id: 10,
    name: 'Иванова Анна Петровна',
    gender: 'Ж',
    position: 'Доцент',
    disciplines: ['Алгебра', 'Геометрия'],
    institution: 'Университет',
    edu_level: 'Высшее',
    academic_degree: 'Кандидат наук',
    academic_title: '',
    qualification: 'Преподаватель',
    experience: 12,
    education: [
        {
            education_type: 'Высшее образование',
            direction: 'Математика',
            qualification: 'Математик'
        },
        {
            education_type: 'Дополнительное образование',
            direction: '',
            qualification: 'Педагог'
        }
    ],
    education_details: ['Высшее образование', 'Математика', 'Математик'],
    professional_development: ['Курс 1', 'Курс 2'],
    professional_retraining: ['Программа 1']
};

let client;

function mockTeachersTable(data) {
    client.setQueryData(['admin', 'teachers-table'], { data });
}

function renderTeachers() {
    return render(
        <QueryClientProvider client={client}>
            <AdminTeachersView />
        </QueryClientProvider>
    );
}

beforeEach(() => {
    vi.clearAllMocks();
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});

describe('AdminTeachersView', () => {
    it('не предлагает преподавателей и не объявляет пустую выдачу до завершения запроса', async () => {
        const request = deferred();
        TeacherService.getTeachersTable.mockReturnValueOnce(request.promise);
        renderTeachers();
        expect(screen.getByText('Загрузка таблицы')).toBeInTheDocument();
        expect(screen.queryByText('Нет данных')).toBeNull();
        expect(screen.queryByText(/Иванова/)).toBeNull();
        request.resolve({ data: [] });
        await screen.findByText('Нет данных');
        expect(screen.queryByText('Загрузка таблицы')).toBeNull();
        expect(screen.queryByText(/Выгрузить выбранные/)).toBeNull();
    });

    it('открывает карточку выбранного преподавателя и закрывает ее', () => {
        mockTeachersTable([teacher]);

        renderTeachers();
        fireEvent.click(screen.getByTestId('name-1'));

        const teacherCard = document.querySelector('.TeacherView');
        expect(within(teacherCard).getByText('Иванова Анна Петровна')).toBeInTheDocument();
        expect(within(teacherCard).getByText('Университет')).toBeInTheDocument();
        expect(within(teacherCard).getByText('12 лет')).toBeInTheDocument();

        fireEvent.click(screen.getByRole('button', { name: 'X Закрыть' }));
        expect(document.querySelector('.TeacherView')).not.toBeInTheDocument();
    });

    it('открывает подробности образования для выбранного преподавателя', () => {
        mockTeachersTable([teacher]);

        renderTeachers();
        fireEvent.click(screen.getByTestId('education-1'));

        expect(screen.getByText(/Тип образования: Высшее образование/)).toBeInTheDocument();
        expect(screen.getByText(/Направление: Математика/)).toBeInTheDocument();
        expect(screen.getByText(/Квалификация: Математик/)).toBeInTheDocument();
        expect(screen.getByText(/Квалификация: Педагог/)).toBeInTheDocument();

        fireEvent.mouseDown(document.body);
        expect(screen.queryByText(/Тип образования:/)).not.toBeInTheDocument();
    });

    it('не открывает окно образования при пустом списке образования', () => {
        mockTeachersTable([
            {
                name: 'Петров Пётр',
                education: [],
                education_details: []
            }
        ]);

        renderTeachers();
        fireEvent.click(screen.getByTestId('education-1'));

        expect(screen.queryByText(/Тип образования:/)).not.toBeInTheDocument();
    });

    it('открывает полный список дисциплин и закрывает его вне области', () => {
        mockTeachersTable([teacher]);

        renderTeachers();
        fireEvent.click(screen.getByTestId('disciplines-1'));

        expect(screen.getByText('Алгебра')).toBeInTheDocument();
        expect(screen.getByText('Геометрия')).toBeInTheDocument();

        fireEvent.mouseDown(document.body);
        expect(screen.queryByText('Алгебра')).not.toBeInTheDocument();
    });

    it('выбирает преподавателя через поиск и открывает его карточку', () => {
        mockTeachersTable([teacher]);

        renderTeachers();

        fireEvent.click(
            screen.getByRole('button', {
                name: 'Иванова Анна Петровна, Доцент | Университет'
            })
        );

        const teacherCard = document.querySelector('.TeacherView');
        expect(within(teacherCard).getByText('Иванова Анна Петровна')).toBeInTheDocument();
    });

    it('отображает fallback для отсутствующих полей в карточке', () => {
        mockTeachersTable([
            {
                ...teacher,
                gender: '',
                position: null,
                academic_degree: null,
                academic_title: null,
                experience: null,
                education: [],
                education_details: []
            }
        ]);

        renderTeachers();
        fireEvent.click(screen.getByTestId('name-1'));

        expect(screen.getAllByText('—').length).toBeGreaterThan(0);
    });

    it('после загрузки меняет автора статей через поиск, а при закрытии возвращает общую статистику', async () => {
        const second = { ...teacher, id: 76, name: 'Петров Пётр', position: 'Ассистент' };
        const request = deferred();
        TeacherService.getTeachersTable.mockReturnValueOnce(request.promise);
        renderTeachers();
        fireEvent.click(screen.getByRole('button', { name: 'Статьи' }));
        const articles = screen.getByTestId('scientific-activity');
        expect(articles).not.toHaveAttribute('data-teacher-id');
        request.resolve({ data: [teacher, second] });
        fireEvent.click(await screen.findByRole('button', { name: /Иванова Анна Петровна, Доцент/ }));
        expect(articles).toHaveAttribute('data-teacher-id', '10');
        fireEvent.click(screen.getByRole('button', { name: /Петров Пётр, Ассистент/ }));
        expect(articles).toHaveAttribute('data-teacher-id', '76');
        expect(screen.getByLabelText('Поиск преподавателя')).toHaveValue(second.name);
        fireEvent.click(screen.getByRole('button', { name: 'X Закрыть' }));
        expect(articles).not.toHaveAttribute('data-teacher-id');
        expect(screen.getByLabelText('Поиск преподавателя')).toHaveValue('');
        expect(TeacherService.getTeachersTable).toHaveBeenCalledTimes(1);
    });

    it('выгружает только выделенного преподавателя с полным списком дисциплин, образования и курсов', async () => {
        mockTeachersTable([{ ...teacher, id: 8, name: 'Другой преподаватель' }, teacher]);
        renderTeachers();
        fireEvent.click(screen.getByTestId('select-2'));
        fireEvent.click(screen.getByText('Выгрузить выбранные (1)'));
        await waitFor(() => expect(downloadExcelWorkbook).toHaveBeenCalledTimes(1));
        const [workbook] = downloadExcelWorkbook.mock.calls[0];
        const sheet = workbook.getWorksheet('Преподаватели');
        expect(sheet.rowCount).toBe(2);
        const row = sheet.getRow(2);
        expect(row.getCell('name').value).toBe(teacher.name);
        expect(row.getCell('disciplines').value).toBe('Алгебра; Геометрия');
        expect(row.getCell('education_details').value).toContain('Квалификация: Педагог');
        expect(row.getCell('professional_development').value).toBe('Курс 1; Курс 2');
    });

    it('передает выбранного преподавателя на переход к профилю', () => {
        mockTeachersTable([teacher]);

        renderTeachers();
        fireEvent.click(screen.getByTestId('name-1'));
        fireEvent.click(screen.getByRole('button', { name: 'Перейти к профилю' }));

        expect(navigate).toHaveBeenCalledWith('/admin/portrait', {
            state: { teacherId: 10 }
        });
    });
});
