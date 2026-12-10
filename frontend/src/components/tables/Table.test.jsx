import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Table, { TableHeader, TableItem, TableRow } from './Table';

describe('Table: составные компоненты', () => {
    it('разделяет заголовки и строки, поддерживает массивы строк и сохраняет содержимое ячеек', () => {
        render(
            <Table>
                <TableHeader>
                    <TableItem>Имя</TableItem>
                    <TableItem>Оценка</TableItem>
                </TableHeader>
                {[
                    { id: 1, name: 'Анна', score: 0 },
                    { id: 2, name: 'Борис', score: null }
                ].map(row => (
                    <TableRow
                        key={row.id}
                        className={row.id === 1 ? 'selected' : undefined}
                    >
                        <TableItem>
                            <strong>{row.name}</strong>
                        </TableItem>
                        <TableItem>{row.score}</TableItem>
                    </TableRow>
                ))}
            </Table>
        );
        expect(screen.getAllByRole('columnheader')).toHaveLength(2);
        expect(screen.getAllByRole('cell')).toHaveLength(4);
        expect(screen.getByText('Анна').closest('tr')).toHaveClass('selected');
        expect(within(screen.getByText('Анна').closest('tr')).getAllByRole('cell')[1]).toHaveTextContent('0');
        expect(within(screen.getByText('Борис').closest('tr')).getAllByRole('cell')[1]).toBeEmptyDOMElement();
    });

    it('сохраняет title, className и только CSS-переменные; вызов необязательного обработчика безопасен', () => {
        const click = vi.fn();
        render(
            <Table>
                <TableHeader>
                    <TableItem onClick={click}>Заголовок</TableItem>
                </TableHeader>
                <TableRow>
                    <TableItem
                        title="Подсказка"
                        className="score"
                        cssVars={{ '--score': 'red', color: 'blue', '--empty': null }}
                    >
                        200
                    </TableItem>
                </TableRow>
            </Table>
        );
        fireEvent.click(screen.getByRole('columnheader'));
        expect(click).toHaveBeenCalledTimes(1);
        const cell = screen.getByRole('cell');
        expect(cell).toHaveAttribute('title', 'Подсказка');
        expect(cell).toHaveClass('score');
        expect(cell.style.getPropertyValue('--score')).toBe('red');
        expect(cell.style.color).toBe('');
        expect(() => fireEvent.click(cell)).not.toThrow();
    });

    it('поддерживает пустую таблицу, строки без заголовка и игнорирует посторонних детей', () => {
        const { rerender } = render(<Table />);
        expect(screen.getByRole('table')).toBeInTheDocument();
        expect(screen.queryByRole('row')).not.toBeInTheDocument();
        rerender(
            <Table>
                {false}
                <div>Посторонний</div>
                <TableRow>
                    <TableItem>Данные</TableItem>
                    <span>Лишнее</span>
                </TableRow>
            </Table>
        );
        expect(screen.getByRole('cell')).toHaveTextContent('Данные');
        expect(screen.queryByText('Посторонний')).not.toBeInTheDocument();
        expect(screen.queryByText('Лишнее')).not.toBeInTheDocument();
    });
});
