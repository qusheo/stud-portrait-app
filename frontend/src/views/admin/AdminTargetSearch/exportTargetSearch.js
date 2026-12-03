import ExcelJS from 'exceljs';
import { TARGET_SEARCH_EXPORT_COLUMNS } from '@constants';
import { downloadExcelWorkbook } from '@utils/utilities';

/** Создаёт книгу только из выбранных кандидатов текущего выполненного поиска. */
export function buildTargetSearchWorkbook(students, projectTitle = '') {
    const workbook = new ExcelJS.Workbook();
    const worksheet = workbook.addWorksheet('Подходящие студенты');
    worksheet.columns = TARGET_SEARCH_EXPORT_COLUMNS.map(column => ({ ...column }));
    students.forEach(student =>
        worksheet.addRow({
            ...Object.fromEntries(TARGET_SEARCH_EXPORT_COLUMNS.map(({ key }) => [key, student[key] ?? ''])),
            projectTitle,
            matchedInterests: (student.matchedInterests ?? []).join('; ')
        })
    );
    worksheet.getRow(1).font = { bold: true };
    worksheet.views = [{ state: 'frozen', ySplit: 1 }];
    return workbook;
}

export async function exportTargetSearch(students, projectTitle) {
    if (!students.length) return;
    await downloadExcelWorkbook(buildTargetSearchWorkbook(students, projectTitle), 'selected_students.xlsx');
}
