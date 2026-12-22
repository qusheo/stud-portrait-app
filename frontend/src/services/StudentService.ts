import Api from '../api.js';
import BaseService from './BaseService.js';

type RequirementLevel = 'medium' | 'high';
type RequirementCategory = 'competencies' | 'motivators' | 'values';

export interface StudentRequirementsInput {
    requirements?: Partial<Record<RequirementCategory, Record<string, RequirementLevel>>>;
    specialtyIds?: number[];
    specialtyActivities?: string[];
    courses?: number[];
    /** ВУЗ (название учреждения) — первый фильтр, поиск только в его контуре */
    institution?: number;
    /** Проект Добро.рф: добавляет оценки по интересам и специальности */
    projectId?: number;
    limit?: number;
    offset?: number;
}

class StudentService extends BaseService {
    /**
     * Получение портрета студента
     */
    getStudentPortrait(studentId: number) {
        return this.request(() => Api.getStudentPortrait(studentId), 'Ошибка загрузки портрета студента');
    }

    getStudentById(studentId: number) {
        return this.request(() => Api.getStudentById(studentId), 'Ошибка загрузки данных студента');
    }

    /**
     * Результаты студента
     */
    getStudentResults(studentId: number) {
        return this.request(() => Api.getPortraitStudentResults(studentId), 'Ошибка загрузки результатов студента');
    }

    /**
     * Сравнение статистики студента
     */
    /**
     * ??????????? ? ???????????? ???????? ??? ??????? ????????.
     */
    getStudentEducation(studentId: number) {
        return this.request(
            () => Api.getPortraitStudentEducation(studentId),
            '?? ??????? ????????? ??????????? ? ???????????? ????????'
        );
    }

    getStudentComparisonStats(studentId: number, year?: number | string) {
        return this.request(() => Api.getStudentComparisonStats(studentId, year), 'Ошибка загрузки статистики сравнения');
    }

    /**
     * Влияние дисциплин на студента
     */
    getStudentDisciplineImpact(studentId: number) {
        return this.request(() => Api.getStudentDisciplineImpact(studentId), 'Ошибка анализа дисциплин');
    }

    getAnalyzeStudentVam(studentId: number, competency?: string) {
        return this.request(() => Api.getAnalyzeStudentVam(studentId, competency), 'Ошибка анализа VAM');
    }

    /**
     * Получение списка студентов
     */
    getStudentsList(search = '', limit = 50, studentId = null) {
        return this.request(() => Api.getStudentsList(search, limit, studentId), 'Ошибка загрузки списка студентов');
    }

    /**
     * Данные резюме студента
     */
    getStudentResumeData(studentId: number, year: number | string) {
        return this.request(() => Api.getStudentResumeData(studentId, year), 'Ошибка загрузки резюме');
    }

    generateDocxResume(studentId: number) {
        return Api.windowGenerateDocxResume(studentId);
    }

    getCourses() {
        return this.request(() => Api.getPortraitCourses(), 'Ошибка загрузки курсов');
    }

    /**
     * Оценки и компетенции
     */
    getGradesCompetencyCorrelation(
        institute?: number | string,
        specialty?: number | string,
        year?: number | string,
        discipline?: string,
        competency?: string
    ) {
        return this.request(
            () => Api.getGradesCompetencyCorrelation(institute, specialty, year, discipline, competency),
            'Ошибка получения корреляции'
        );
    }

    getStudentByRequirements(input: StudentRequirementsInput = {}) {
        return this.request(() => Api.getStudentByRequirements(input), 'Ошибка поиска студентов');
    }

    getStudentInterests(studentId: number | string) {
        return this.request(() => Api.getStudentInterests(studentId), 'Ошибка загрузки интересов');
    }

    updateStudentInterests(studentId: number | string, changes: any) {
        return this.request(() => Api.updateStudentInterests(studentId, changes), 'Ошибка сохранения интересов');
    }
}

export default new StudentService();
