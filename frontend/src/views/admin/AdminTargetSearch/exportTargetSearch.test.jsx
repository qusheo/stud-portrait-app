import { describe, expect, it } from 'vitest';
import ExcelJS from 'exceljs';
import { buildTargetSearchWorkbook } from './exportTargetSearch';
import { buildTargetSearchColumns, buildTargetSearchRows } from './buildTargetSearchTable';

describe('target search results', () => {
    it('places specialty and matched interests in the requested order and shows only three interests', () => {
        const columns = buildTargetSearchColumns({ projectId: 1 }).map(column => column.id);
        expect(columns[columns.indexOf('course') + 1]).toBe('specialty');
        expect(columns[columns.indexOf('matchScore') + 1]).toBe('matchedInterestsPreview');
        const [row] = buildTargetSearchRows([
            {
                matchBreakdown: {
                    interests: {
                        matches: [{ interest: 'research' }, { interest: 'sports' }, { interest: 'programming' }, { interest: 'charity' }]
                    }
                }
            }
        ]);
        expect(row.matchedInterests).toHaveLength(4);
        expect(row.matchedInterestsPreview).toContain('…');
        expect(row.matchedInterestsPreview).not.toContain(row.matchedInterests[3]);
        expect(buildTargetSearchRows([{}])[0].matchedInterestsPreview).toBe('—');
    });

    it('exports selected student data, zero score and the full interests list into a real Excel workbook', async () => {
        const selected = [
            {
                studentCode: '000123',
                studentName: null,
                course: 2,
                specialty: 'Информатика',
                institution: 'ТюмГУ',
                matchScore: 0,
                matchedInterests: ['Первый', 'Второй', 'Третий', 'Четвёртый']
            }
        ];
        const workbook = buildTargetSearchWorkbook(selected, 'Проект А');
        const restored = new ExcelJS.Workbook();
        await restored.xlsx.load(await workbook.xlsx.writeBuffer());
        const sheet = restored.worksheets[0];
        expect(sheet.rowCount).toBe(2);
        expect(sheet.getRow(2).values.slice(1)).toEqual([
            'Проект А',
            '000123',
            '',
            2,
            'Информатика',
            'ТюмГУ',
            0,
            'Первый; Второй; Третий; Четвёртый'
        ]);
        const missing = buildTargetSearchWorkbook([{}]).worksheets[0];
        expect(missing.getRow(2).getCell(7).value).toBe('');
    });
});
