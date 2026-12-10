import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import DataTable from './DataTable.jsx';
import { buildColumnFilter, buildTableColumns } from './buildTableFilters';
import { buildStudentColumns } from '../../views/admin/AdminResults/buildStudentTable';
import { buildCoursesColumns } from '../../views/admin/AdminCourses/buildCoursesTable';
import { buildColumns as buildTeacherColumns } from '../../views/admin/AdminTeachers/buildTeachersTable';
import { buildTargetSearchColumns } from '../../views/admin/AdminTargetSearch/buildTargetSearchTable';

const observerInstances = [];

vi.mock('./DataTable.scss', () => ({}));
vi.mock('antd', () => ({
    Empty: ({ description }) => <div>{description}</div>,
    Select: ({ options = [], value = [], onChange }) => (
        <div>
            {options.map(option => (
                <label key={option.value}>
                    <input
                        type="checkbox"
                        checked={value.includes(option.value)}
                        onChange={event => {
                            const next = event.target.checked ? [...value, option.value] : value.filter(item => item !== option.value);
                            onChange(next);
                        }}
                    />
                    {option.label}
                </label>
            ))}
        </div>
    )
}));

const columns = [
    { id: 'name', title: 'Имя', sortable: true, searchable: true, tooltip: true },
    { id: 'score', title: 'Баллы', sortable: true, filterable: true, filterType: 'number', results: true },
    { id: 'category', title: 'Категория', filterable: true },
    { id: 'subjects', title: 'Дисциплины', filterable: true, filterType: 'combined' },
    { id: 'details', title: 'Детали', clickable: true }
];

const rows = [
    { id: 1, name: 'Студент 10', score: 300, category: 'А', subjects: ['Математика', 'Физика'], details: 'Первый' },
    { id: 2, name: 'Студент 2', score: 450, category: 'Б', subjects: ['Математика'], details: 'Второй' },
    { id: 3, name: 'Альфа', score: 700, category: 'А', subjects: ['Химия', 'Математика', 'Физика'], details: 'Третий' },
    { id: 4, name: 'Без оценки', score: null, category: '', subjects: [], details: 'Четвёртый' }
];

const rowNames = () =>
    Array.from(document.querySelectorAll('.data-table__row')).map(row => row.querySelector('.data-table__cell')?.textContent);

const headerFor = title =>
    Array.from(document.querySelectorAll('th.data-table__header')).find(
        header => header.querySelector('.data-table__header-title > span:first-child')?.textContent.trim() === title
    );

const openFilter = title => {
    fireEvent.click(headerFor(title).querySelector('.data-table__header-button'));
    return document.querySelector('.data-table__filter-popover');
};

describe('DataTable: конфигурации и пограничные случаи', () => {
    it('отображает HTML из данных как текст, не создавая исполняемые элементы', () => {
        const payload = '<img src=x onerror="alert(1)">';
        render(
            <DataTable
                columns={[{ id: 'name', title: 'Имя' }]}
                rows={[{ id: 1, name: payload }]}
                selection={false}
            />
        );
        expect(screen.getByRole('cell').textContent).toBe(payload);
        expect(document.querySelector('tbody img')).toBeNull();
    });

    const configurations = [
        ['курсы', buildCoursesColumns()],
        ['результаты', buildStudentColumns()],
        ['преподаватели', buildTeacherColumns()],
        ['целевой поиск', buildTargetSearchColumns()],
        ['поиск по проекту', buildTargetSearchColumns({ projectId: 1 })],
        [
            'поиск по паспорту со всеми К–М–Ц',
            buildTargetSearchColumns({
                projectInput: { text: 'Тема проекта' },
                competencies: { enabled: true },
                motivators: { enabled: true },
                values: { enabled: true }
            })
        ]
    ];

    it.each(configurations)('рендерит конфигурацию %s с отсутствующими значениями и всеми доступными действиями', (name, config) => {
        const click = vi.fn();
        const sample = Object.fromEntries(
            config.map(column => [
                column.id,
                column.filterType === 'combined' ? ['Предмет'] : column.results ? 600 : column.filterType === 'number' ? 5 : 'Текст'
            ])
        );
        const sampleRows = [{ ...sample, uid: 'a' }, { uid: 'b' }];
        render(
            <DataTable
                columns={config}
                rows={sampleRows}
                rowKey="uid"
                cellClickHandlers={click}
                selection={false}
            />
        );
        expect(new Set(config.map(column => column.id)).size).toBe(config.length);
        expect(screen.getAllByRole('columnheader')).toHaveLength(config.length);
        expect(document.querySelectorAll('tbody tr')).toHaveLength(2);
        for (const column of config) {
            const header = headerFor(column.title);
            expect(Boolean(header.querySelector('.data-table__sort'))).toBe(Boolean(column.sortable));
            expect(Boolean(header.querySelector('.data-table__header-button'))).toBe(Boolean(column.filterable));
            expect(Boolean(header.querySelector('.data-table__search-button'))).toBe(Boolean(column.searchable));
            expect(header.style.width).toBe(`${column.width}px`);
        }
        config.forEach((column, index) => {
            if (column.contentType === 'number') {
                expect(document.querySelectorAll('tbody tr:first-child td')[index]).toHaveStyle({ fontSize: '12px', fontFamily: 'Ebrima' });
            }
        });
        document.querySelectorAll('tbody tr:first-child .data-table__cell--clickable').forEach(cell => fireEvent.click(cell));
        expect(click).toHaveBeenCalledTimes(config.filter(column => column.clickable).length);
    });

    it.each(
        [true, false].flatMap(selection =>
            [true, false].flatMap(cellWrap =>
                [true, false].flatMap(tooltip => [true, false].map(clickable => ({ selection, cellWrap, tooltip, clickable })))
            )
        )
    )(
        'поддерживает совместно selection=$selection wrap=$cellWrap tooltip=$tooltip clickable=$clickable',
        ({ selection, cellWrap, tooltip, clickable }) => {
            vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockReturnValue(200);
            vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(80);
            const click = vi.fn();
            render(
                <DataTable
                    columns={[{ id: 'name', title: 'Имя', width: 80, cellWrap, tooltip, clickable }]}
                    rows={[{ id: 1, name: 'Очень длинное имя' }]}
                    selection={selection}
                    cellClickHandlers={click}
                />
            );
            const cell = document.querySelector('td.data-table__cell');
            expect(cell.classList.contains('data-table__cell--wrap')).toBe(cellWrap);
            expect(cell.getAttribute('title')).toBe(cellWrap ? null : 'Очень длинное имя');
            expect(headerFor('Имя').querySelector('.data-table__header-title').getAttribute('title')).toBe(tooltip ? 'Имя' : null);
            expect(screen.queryAllByRole('checkbox')).toHaveLength(selection ? 2 : 0);
            fireEvent.click(cell);
            expect(click).toHaveBeenCalledTimes(clickable ? 1 : 0);
            vi.restoreAllMocks();
        }
    );

    it.each([
        [null, '-', ''],
        [undefined, '-', ''],
        ['', '-', ''],
        [0, '-', ''],
        ['0', '-', ''],
        [199, '199', ''],
        [200, '200', 'red'],
        [399, '399', 'red'],
        [400, '400', 'yellow'],
        [599, '599', 'yellow'],
        [600, '600', 'green'],
        ['800', '800', 'green']
    ])('отображает результат %s как %s с категорией %s', (score, text, color) => {
        render(
            <DataTable
                columns={[{ id: 'score', title: 'Балл', results: true }]}
                rows={[{ id: 1, score }]}
                selection={false}
            />
        );
        const cell = screen.getByRole('cell');
        expect(cell.textContent).toBe(text);
        for (const category of ['red', 'yellow', 'green']) {
            expect(cell.classList.contains(`data-table__cell--${category}`)).toBe(category === color);
        }
    });

    it('числовой фильтр отличает ноль от пропуска, некорректного числа и пустой строки', () => {
        const data = [0, '0', null, undefined, '', 'ошибка', 2].map((score, id) => ({ id, name: `Строка ${id}`, score }));
        render(
            <DataTable
                columns={columns}
                rows={data}
            />
        );
        const panel = openFilter('Баллы');
        fireEvent.change(panel.querySelector('input'), { target: { value: '0' } });
        expect(rowNames()).toEqual(['Строка 0', 'Строка 1']);
        fireEvent.change(panel.querySelector('input'), { target: { value: '' } });
        expect(rowNames()).toHaveLength(data.length);
    });

    it('выбор всех охватывает отфильтрованные строки за пределами первой страницы и сохраняет скрытый выбор', () => {
        const onSelectionChange = vi.fn();
        render(
            <DataTable
                columns={columns}
                rows={rows}
                pageSize={1}
                onSelectionChange={onSelectionChange}
            />
        );
        selectFirstRow();
        const panel = openFilter('Категория');
        fireEvent.change(panel.querySelector('select'), { target: { value: 'Б' } });
        fireEvent.click(document.querySelector('thead input'));
        expect(onSelectionChange).toHaveBeenLastCalledWith([rows[0], rows[1]]);
        fireEvent.click(document.querySelector('thead input'));
        expect(onSelectionChange).toHaveBeenLastCalledWith([rows[0]]);
        fireEvent.click(screen.getByRole('button', { name: 'Сбросить' }));
        fireEvent.click(document.querySelector('thead input'));
        expect(onSelectionChange).toHaveBeenLastCalledWith(rows);
    });

    it('обновляет пагинацию после смены поиска, строк и размера страницы', () => {
        const data = Array.from({ length: 10 }, (_, id) => ({ id, name: `Студент ${id}` }));
        const props = { columns: [columns[0]], rows: data, selection: false, pageSize: 2 };
        const { rerender } = render(<DataTable {...props} />);
        act(() => observerInstances.at(-1).callback([{ isIntersecting: true }]));
        expect(rowNames()).toHaveLength(4);
        fireEvent.click(headerFor('Имя').querySelector('.data-table__search-button'));
        fireEvent.change(screen.getByPlaceholderText('Поиск...'), { target: { value: 'Студент' } });
        expect(rowNames()).toHaveLength(2);
        rerender(
            <DataTable
                {...props}
                pageSize={3}
            />
        );
        expect(rowNames()).toHaveLength(3);
        rerender(
            <DataTable
                {...props}
                rows={[{ id: 90, name: 'Студент новый' }]}
            />
        );
        expect(rowNames()).toEqual(['Студент новый']);
    });

    it('синхронизирует внешний сброс выбора и новые объекты с теми же ID', () => {
        const onSelectionChange = vi.fn();
        const props = { columns, rows, onSelectionChange, _selectedRows: [rows[1]] };
        const { rerender } = render(<DataTable {...props} />);
        rerender(
            <DataTable
                {...props}
                rows={rows.map(row => ({ ...row }))}
                _selectedRows={[{ ...rows[1] }]}
            />
        );
        expect(document.querySelectorAll('.data-table__row--selected')).toHaveLength(1);
        rerender(
            <DataTable
                {...props}
                _selectedRows={[]}
            />
        );
        expect(document.querySelectorAll('.data-table__row--selected')).toHaveLength(0);
        expect(onSelectionChange).not.toHaveBeenCalled();
    });

    it('сохраняет фильтр при клике в Ant popup, закрывает при размонтировании и не вызывает обработчик отсутствующей колонки', () => {
        const { unmount } = render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        openFilter('Дисциплины');
        const dropdown = document.createElement('div');
        dropdown.className = 'ant-select-dropdown';
        document.body.appendChild(dropdown);
        fireEvent.mouseDown(dropdown);
        expect(document.querySelector('.data-table__filter-popover')).toBeInTheDocument();
        expect(() => fireEvent.click(document.querySelector('.data-table__cell--clickable'))).not.toThrow();
        unmount();
        expect(document.querySelector('.data-table__filter-popover')).not.toBeInTheDocument();
        dropdown.remove();
    });

    it('не помечает пустой множественный фильтр как активный', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        const panel = openFilter('Дисциплины');
        fireEvent.change(panel.querySelector('.data-table__filter-combined > select'), { target: { value: 'text' } });
        expect(rowNames()).toHaveLength(rows.length);
        expect(headerFor('Дисциплины').querySelector('.data-table__header-button')).not.toHaveClass('data-table__header-button--active');
    });
});

function selectFirstRow() {
    fireEvent.click(document.querySelector('tbody input'));
}

beforeEach(() => {
    observerInstances.length = 0;
    class MockIntersectionObserver {
        constructor(callback, options) {
            this.callback = callback;
            this.options = options;
            this.observe = vi.fn();
            this.disconnect = vi.fn();
            observerInstances.push(this);
        }
    }
    vi.stubGlobal('IntersectionObserver', MockIntersectionObserver);
    vi.stubGlobal(
        'ResizeObserver',
        class MockResizeObserver {
            observe() {}
            disconnect() {}
            unobserve() {}
        }
    );
});

afterEach(() => {
    vi.unstubAllGlobals();
});

describe('buildColumnFilter', () => {
    it('не теряет 0, исключает пустые значения и не меняет исходные строки и конфигурацию', () => {
        const config = Object.freeze({ id: 'value', title: 'Значение', filterable: true });
        const data = Object.freeze([0, null, undefined, '', 0, 'Текст'].map(value => Object.freeze({ value })));
        expect(buildColumnFilter(config, data).options).toEqual([
            { value: 0, label: '0' },
            { value: 'Текст', label: 'Текст' }
        ]);
        expect(buildTableColumns([config], data)[0]).not.toBe(config);
        expect(config).not.toHaveProperty('filter');
    });

    it('combined игнорирует не-массивы, удаляет дубликаты и пустые элементы', () => {
        const filter = buildColumnFilter({ id: 'subjects', filterable: true, filterType: 'combined' }, [
            { subjects: null },
            { subjects: 'Некорректный массив' },
            {},
            { subjects: ['Физика', '', null, undefined, 'Физика', 'Алгебра'] }
        ]);
        expect(filter.options).toEqual([
            { value: 'Алгебра', label: 'Алгебра' },
            { value: 'Физика', label: 'Физика' }
        ]);
    });

    it('возвращает null для нефильтруемой колонки', () => {
        expect(buildColumnFilter({ id: 'name', filterable: false }, rows)).toBeNull();
    });

    it('собирает select-фильтр из уникальных непустых значений строк', () => {
        const filter = buildColumnFilter({ id: 'category', filterable: true }, rows);
        expect(filter.type).toBe('select');
        expect(filter.options).toEqual([
            { value: 'А', label: 'А' },
            { value: 'Б', label: 'Б' }
        ]);
    });

    it('собирает input-фильтр с операторами для числовой колонки', () => {
        const filter = buildColumnFilter({ id: 'score', filterable: true, filterType: 'number' }, rows);
        expect(filter).toEqual({ type: 'input', operators: ['=', '>', '<'] });
    });

    it('собирает combined-фильтр с отсортированными опциями из массивов значений', () => {
        const filter = buildColumnFilter({ id: 'subjects', filterable: true, filterType: 'combined' }, rows);
        expect(filter.type).toBe('combined');
        expect(filter.operators).toEqual(['=', '>', '<']);
        expect(filter.options.map(option => option.value)).toEqual(['Математика', 'Физика', 'Химия']);
    });

    it('buildTableColumns добавляет filter к каждой колонке', () => {
        const built = buildTableColumns(columns, rows);
        expect(built).toHaveLength(columns.length);
        expect(built[0].filter).toBeNull();
        expect(built[2].filter.type).toBe('select');
        expect(built[3].filter.type).toBe('combined');
    });
});

describe('DataTable', () => {
    it('показывает пустое состояние и таблицу без выбора строк', () => {
        const { rerender } = render(
            <DataTable
                columns={columns}
                rows={[]}
            />
        );
        expect(screen.getByText('Нет данных')).toBeInTheDocument();
        expect(screen.queryByRole('table')).not.toBeInTheDocument();

        rerender(
            <DataTable
                columns={columns}
                rows={rows}
                selection={false}
            />
        );
        expect(screen.getByRole('table')).toBeInTheDocument();
        expect(screen.getAllByRole('columnheader')).toHaveLength(columns.length);
        expect(headerFor('Имя').querySelector('.data-table__header-title')).toHaveAttribute('title', 'Имя');
        expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
    });

    it('сортирует строки по возрастанию, убыванию и возвращает исходный порядок', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        const nameHeader = headerFor('Имя').querySelector('.data-table__header-title');

        fireEvent.click(nameHeader);
        expect(rowNames()).toEqual(['Альфа', 'Без оценки', 'Студент 2', 'Студент 10']);
        expect(nameHeader.textContent).toContain('↑');

        fireEvent.click(nameHeader);
        expect(rowNames()).toEqual(['Студент 10', 'Студент 2', 'Без оценки', 'Альфа']);
        expect(nameHeader.textContent).toContain('↓');

        fireEvent.click(nameHeader);
        expect(rowNames()).toEqual(rows.map(row => row.name));
        expect(nameHeader.textContent).toContain('↕');

        fireEvent.click(headerFor('Баллы').querySelector('.data-table__header-title'));
        expect(rowNames()).toEqual(['Студент 10', 'Студент 2', 'Альфа', 'Без оценки']);
    });

    it('не сортирует по колонке без sortable и сортирует массивы по длине', () => {
        const sortableColumns = [
            { id: 'name', title: 'Имя' },
            { id: 'subjects', title: 'Дисциплины', sortable: true, filterType: 'combined' }
        ];
        render(
            <DataTable
                columns={sortableColumns}
                rows={rows}
                selection={false}
            />
        );

        const nameHeader = headerFor('Имя').querySelector('.data-table__header-title');
        expect(nameHeader.textContent).not.toContain('↕');
        fireEvent.click(nameHeader);
        expect(rowNames()).toEqual(rows.map(row => row.name));

        fireEvent.click(headerFor('Дисциплины').querySelector('.data-table__header-title'));
        expect(rowNames()).toEqual(['Без оценки', 'Студент 2', 'Студент 10', 'Альфа']);
    });

    it('ищет без учёта регистра, очищает поиск и сочетает его с фильтром', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        fireEvent.click(headerFor('Имя').querySelector('.data-table__search-button'));
        const searchInput = screen.getByPlaceholderText('Поиск...');
        fireEvent.change(searchInput, { target: { value: 'СТУДЕНТ' } });
        expect(rowNames()).toEqual(['Студент 10', 'Студент 2']);

        fireEvent.click(screen.getByRole('button', { name: '×' }));
        expect(rowNames()).toEqual(rows.map(row => row.name));

        fireEvent.click(headerFor('Имя').querySelector('.data-table__search-button'));
        expect(screen.queryByPlaceholderText('Поиск...')).not.toBeInTheDocument();
        fireEvent.click(headerFor('Имя').querySelector('.data-table__search-button'));
        fireEvent.change(screen.getByPlaceholderText('Поиск...'), { target: { value: 'альфа' } });
        const filterPanel = openFilter('Категория');
        fireEvent.change(filterPanel.querySelector('select'), { target: { value: 'Б' } });
        expect(rowNames()).toEqual([]);
        expect(screen.getByText('Нет данных')).toBeInTheDocument();
        expect(screen.queryByPlaceholderText('Поиск...')).not.toBeInTheDocument();
        fireEvent.click(headerFor('Категория').querySelector('.data-table__header-button'));
        expect(document.querySelector('.data-table__filter-popover')).not.toBeInTheDocument();
    });

    it('применяет select- и числовые фильтры, сбрасывает их и показывает пустое состояние результата', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );

        let panel = openFilter('Категория');
        expect(panel.querySelectorAll('select option')).toHaveLength(3);
        fireEvent.change(panel.querySelector('select'), { target: { value: 'Б' } });
        expect(rowNames()).toEqual(['Студент 2']);
        fireEvent.click(screen.getByRole('button', { name: 'Сбросить' }));
        expect(rowNames()).toEqual(rows.map(row => row.name));

        panel = openFilter('Баллы');
        fireEvent.change(panel.querySelector('.data-table__filter-input select'), { target: { value: '>' } });
        fireEvent.change(panel.querySelector('input[type="number"]'), { target: { value: '400' } });
        expect(rowNames()).toEqual(['Студент 2', 'Альфа']);

        fireEvent.change(panel.querySelector('.data-table__filter-input select'), { target: { value: '=' } });
        fireEvent.change(panel.querySelector('input[type="number"]'), { target: { value: '450' } });
        expect(rowNames()).toEqual(['Студент 2']);

        fireEvent.change(panel.querySelector('.data-table__filter-input select'), { target: { value: '<' } });
        fireEvent.change(panel.querySelector('input[type="number"]'), { target: { value: '400' } });
        expect(rowNames()).toEqual(['Студент 10']);

        fireEvent.click(screen.getByRole('button', { name: 'Сбросить' }));
        expect(rowNames()).toEqual(rows.map(row => row.name));
    });

    it('подсвечивает кнопку активного фильтра', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        const filterButton = headerFor('Категория').querySelector('.data-table__header-button');
        expect(filterButton).not.toHaveClass('data-table__header-button--active');

        const panel = openFilter('Категория');
        fireEvent.change(panel.querySelector('select'), { target: { value: 'А' } });
        expect(filterButton).toHaveClass('data-table__header-button--active');

        fireEvent.click(screen.getByRole('button', { name: 'Сбросить' }));
        expect(filterButton).not.toHaveClass('data-table__header-button--active');
    });

    it('фильтрует combined-колонку по количеству и выбранным значениям дисциплин', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        const panel = openFilter('Дисциплины');

        fireEvent.change(panel.querySelector('.data-table__filter-input select'), { target: { value: '>' } });
        fireEvent.change(panel.querySelector('input[type="number"]'), { target: { value: '1' } });
        expect(rowNames()).toEqual(['Студент 10', 'Альфа']);

        fireEvent.change(panel.querySelector('.data-table__filter-combined > select'), { target: { value: 'text' } });
        fireEvent.click(screen.getByLabelText('Химия'));
        expect(rowNames()).toEqual(['Альфа']);

        fireEvent.click(screen.getByLabelText('Математика'));
        expect(rowNames()).toEqual(['Студент 10', 'Студент 2', 'Альфа']);

        fireEvent.click(screen.getByRole('button', { name: 'Сбросить' }));
        expect(rowNames()).toEqual(rows.map(row => row.name));
    });

    it('выбирает отдельные и отфильтрованные строки и сообщает актуальный выбор', () => {
        const onSelectionChange = vi.fn();
        render(
            <DataTable
                columns={columns}
                rows={rows}
                onSelectionChange={onSelectionChange}
            />
        );

        const rowCheckboxes = () => document.querySelectorAll('tbody .data-table__select-cell input');
        fireEvent.click(rowCheckboxes()[0]);
        expect(onSelectionChange).toHaveBeenLastCalledWith([rows[0]]);
        expect(document.querySelector('.data-table__row')).toHaveClass('data-table__row--selected');

        const panel = openFilter('Категория');
        fireEvent.change(panel.querySelector('select'), { target: { value: 'А' } });
        const headerCheckbox = document.querySelector('thead .data-table__select-cell input');
        expect(headerCheckbox.checked).toBe(false);

        fireEvent.click(headerCheckbox);
        expect(onSelectionChange).toHaveBeenLastCalledWith([rows[0], rows[2]]);
        expect(headerCheckbox.checked).toBe(true);
        expect(Array.from(rowCheckboxes()).every(checkbox => checkbox.checked)).toBe(true);

        fireEvent.click(headerCheckbox);
        expect(onSelectionChange).toHaveBeenLastCalledWith([]);
        expect(Array.from(rowCheckboxes()).every(checkbox => !checkbox.checked)).toBe(true);
    });

    it('снимает выбор строки повторным кликом', () => {
        const onSelectionChange = vi.fn();
        render(
            <DataTable
                columns={columns}
                rows={rows}
                onSelectionChange={onSelectionChange}
            />
        );

        const checkbox = document.querySelector('tbody .data-table__select-cell input');
        fireEvent.click(checkbox);
        expect(onSelectionChange).toHaveBeenLastCalledWith([rows[0]]);

        fireEvent.click(checkbox);
        expect(onSelectionChange).toHaveBeenLastCalledWith([]);
    });

    it('выделяет строки, переданные через _selectedRows, и обновляет выделение при изменении props', () => {
        const { rerender } = render(
            <DataTable
                columns={columns}
                rows={rows}
                _selectedRows={[rows[1]]}
            />
        );

        const getSelectedRows = () => Array.from(document.querySelectorAll('.data-table__row--selected'));

        expect(getSelectedRows()).toHaveLength(1);
        expect(getSelectedRows()[0]).toHaveTextContent('Студент 2');

        rerender(
            <DataTable
                columns={columns}
                rows={rows}
                _selectedRows={[rows[0], rows[2]]}
            />
        );

        expect(getSelectedRows()).toHaveLength(2);
        expect(getSelectedRows()[0]).toHaveTextContent('Студент 10');
        expect(getSelectedRows()[1]).toHaveTextContent('Альфа');
    });

    it('вызывает обработчик клика ячейки и форматирует значения результата', () => {
        const clickHandler = vi.fn();
        const formattingRows = [
            ...rows,
            { id: 5, name: 'Ноль', score: 0, subjects: [], details: 'Ноль' },
            { id: 6, name: 'Ниже порога', score: 199, subjects: [], details: 'Низкий' },
            { id: 7, name: 'Красный порог', score: 200, subjects: [], details: '200' },
            { id: 8, name: 'Жёлтый порог', score: 400, subjects: [], details: '400' },
            { id: 9, name: 'Зелёный порог', score: 600, subjects: [], details: '600' }
        ];
        render(
            <DataTable
                columns={[
                    { id: 'name', title: 'Имя' },
                    { id: 'score', title: 'Результат', results: true },
                    { id: 'subjects', title: 'Дисциплины', filterType: 'combined' },
                    { id: 'details', title: 'Детали', clickable: true }
                ]}
                rows={formattingRows}
                selection={false}
                cellClickHandlers={{ details: clickHandler }}
            />
        );

        const cells = Array.from(document.querySelectorAll('tbody tr')).map(row => row.querySelectorAll('td'));
        expect(cells[0][1]).toHaveClass('data-table__cell--red');
        expect(cells[1][1]).toHaveClass('data-table__cell--yellow');
        expect(cells[2][1]).toHaveClass('data-table__cell--green');
        expect(cells[3][1]).toHaveTextContent('-');
        expect(cells[4][1]).toHaveTextContent('-');
        for (const index of [4, 5]) {
            expect(cells[index][1]).not.toHaveClass('data-table__cell--red');
            expect(cells[index][1]).not.toHaveClass('data-table__cell--yellow');
            expect(cells[index][1]).not.toHaveClass('data-table__cell--green');
        }
        expect(cells[6][1]).toHaveClass('data-table__cell--red');
        expect(cells[7][1]).toHaveClass('data-table__cell--yellow');
        expect(cells[8][1]).toHaveClass('data-table__cell--green');
        expect(cells[0][2]).toHaveTextContent('2');
        expect(cells[3][2]).toHaveTextContent('0');
        expect(cells[0][3]).toHaveClass('data-table__cell--clickable');

        fireEvent.click(cells[0][3]);
        expect(clickHandler).toHaveBeenCalledWith(rows[0], expect.any(Object));

        fireEvent.click(cells[0][0]);
        expect(clickHandler).toHaveBeenCalledTimes(1);

        const functionHandler = vi.fn();
        const { container: functionHandlerContainer } = render(
            <DataTable
                columns={[{ id: 'details', title: 'Детали', clickable: true }]}
                rows={[rows[0]]}
                selection={false}
                cellClickHandlers={functionHandler}
            />
        );
        fireEvent.click(functionHandlerContainer.querySelector('.data-table__cell--clickable'));
        expect(functionHandler).toHaveBeenCalledWith(rows[0], { id: 'details', title: 'Детали', clickable: true }, expect.any(Object));
    });

    it('показывает строки страницами и загружает следующую порцию по пересечению sentinel', () => {
        const manyRows = Array.from({ length: 5 }, (_, index) => ({
            id: index + 1,
            name: `Студент ${index + 1}`
        }));
        const { unmount } = render(
            <DataTable
                columns={[{ id: 'name', title: 'Имя' }]}
                rows={manyRows}
                selection={false}
                pageSize={2}
            />
        );

        expect(rowNames()).toEqual(['Студент 1', 'Студент 2']);
        expect(observerInstances[0].observe).toHaveBeenCalled();
        expect(observerInstances[0].options.rootMargin).toBe('200px');

        act(() => observerInstances.at(-1).callback([{ isIntersecting: false }]));
        expect(rowNames()).toHaveLength(2);

        act(() => observerInstances.at(-1).callback([{ isIntersecting: true }]));
        expect(rowNames()).toEqual(['Студент 1', 'Студент 2', 'Студент 3', 'Студент 4']);
        expect(observerInstances[0].disconnect).toHaveBeenCalled();

        act(() => observerInstances.at(-1).callback([{ isIntersecting: true }]));
        expect(rowNames()).toHaveLength(5);
        expect(document.querySelector('.data-table__sentinel')).not.toBeInTheDocument();

        unmount();
        expect(observerInstances.at(-1).disconnect).toHaveBeenCalled();
    });

    it('сбрасывает пагинацию при смене фильтров', () => {
        const manyRows = Array.from({ length: 5 }, (_, index) => ({
            id: index + 1,
            name: `Студент ${index + 1}`,
            category: index === 0 ? 'А' : 'Б'
        }));
        render(
            <DataTable
                columns={[
                    { id: 'name', title: 'Имя' },
                    { id: 'category', title: 'Категория', filterable: true }
                ]}
                rows={manyRows}
                selection={false}
                pageSize={2}
            />
        );

        act(() => observerInstances.at(-1).callback([{ isIntersecting: true }]));
        expect(rowNames()).toHaveLength(4);

        const panel = openFilter('Категория');
        fireEvent.change(panel.querySelector('select'), { target: { value: 'А' } });
        expect(rowNames()).toEqual(['Студент 1']);
    });

    it('закрывает фильтр по повторному нажатию и по клику вне панели', () => {
        render(
            <DataTable
                columns={columns}
                rows={rows}
            />
        );
        const filterButton = headerFor('Категория').querySelector('.data-table__header-button');

        fireEvent.click(filterButton);
        expect(document.querySelector('.data-table__filter-popover')).toBeInTheDocument();
        fireEvent.mouseDown(document.querySelector('.data-table__filter-popover'));
        expect(document.querySelector('.data-table__filter-popover')).toBeInTheDocument();

        fireEvent.mouseDown(document.body);
        expect(document.querySelector('.data-table__filter-popover')).not.toBeInTheDocument();

        fireEvent.click(filterButton);
        fireEvent.click(filterButton);
        expect(document.querySelector('.data-table__filter-popover')).not.toBeInTheDocument();
    });

    it('использует rowKey для идентификации строк', () => {
        const onSelectionChange = vi.fn();
        const keyedRows = [
            { uid: 'a', name: 'Первая' },
            { uid: 'b', name: 'Вторая' }
        ];
        render(
            <DataTable
                columns={[{ id: 'name', title: 'Имя' }]}
                rows={keyedRows}
                rowKey="uid"
                onSelectionChange={onSelectionChange}
            />
        );

        fireEvent.click(document.querySelector('tbody .data-table__select-cell input'));
        expect(onSelectionChange).toHaveBeenLastCalledWith([keyedRows[0]]);
    });
});
