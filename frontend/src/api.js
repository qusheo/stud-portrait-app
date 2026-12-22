const HOST = import.meta.env.VITE_API_URL;

// Единая обёртка над fetch для API: по умолчанию отправляет cookie сессии.
// Без этого в dev-режиме (absolute VITE_API_URL) запросы cross-origin
// уходили без sessionid и middleware отвечал 401 «Требуется авторизация».
const apiFetch = (url, options = {}) => fetch(url, { credentials: 'include', ...options });

/**
 * @typedef {'medium' | 'high'} RequirementLevel
 * @typedef {'competencies' | 'motivators' | 'values'} RequirementCategory
 * @typedef {Object} StudentRequirementsInput
 * @property {Partial<Record<RequirementCategory, Record<string, RequirementLevel>>>} [requirements]
 * @property {number[]} [specialtyIds]
 * @property {string[]} [specialtyActivities] Свободный поиск по любому виду деятельности специальности
 * @property {number[]} [courses]
 * @property {string} [institution] ВУЗ (название учреждения) — поиск только в его контуре
 * @property {number} [projectId] Проект Добро.рф: добавляет оценки по интересам и специальности
 * @property {ProjectInput} [projectInput] Проверенные поля паспорта или свободной темы
 * @property {number} [limit]
 * @property {number} [offset]
 */

/**
 * @typedef {Object} ProjectInput
 * @property {'free_topic' | 'university_passport'} source_kind
 * @property {string} [title]
 * @property {string} [description]
 * @property {string} [problem_statement]
 * @property {string} [goal]
 * @property {string} [tasks]
 * @property {string} [target_audience]
 * @property {string} [desired_product]
 * @property {string} [roadmap_activities]
 * @property {string} [result_indicators]
 */

/**
 * @typedef {Object} MatchingStudentsInput
 * @property {number} studentId
 * @property {boolean} [sameGroup]
 * @property {number} [course]
 * @property {boolean} [motivators]
 * @property {boolean} [competences]
 * @property {boolean} [values]
 * @property {number} [amount]
 */

/**
 * @typedef {Object} ProjectQuery
 * @property {string} [q] Поиск по названию, описанию и организации.
 * @property {number} [limit=50] Размер страницы от 1 до 200.
 * @property {number} [offset=0] Смещение от начала списка.
 */

/**
 * @typedef {Object} Project
 * @property {number} id
 * @property {string} title
 * @property {string|null} description
 * @property {string|null} organization
 * @property {string|null} published_at
 * @property {string|null} period_start
 * @property {string} period_end
 * @property {string|null} target_audience
 * @property {string|null} desired_product
 * @property {string[]} categories
 * @property {string} url
 */

/** @typedef {{ok: true, data: Project[], total: number, limit: number, offset: number} | {ok: false, message: string}} ProjectsResponse */

class Api {
    // Получение CSRF-токена для безопасных POST-запросов
    async getCsrfToken() {
        const response = await apiFetch(`${HOST}/portrait/auth/csrf/`, {
            method: 'GET'
        });

        if (!response.ok) {
            throw new Error('Не удалось получить CSRF-токен');
        }

        return response.json();
    }

    // Вход в аккаунт
    async postLogin(username, password) {
        // Сначала получаем CSRF-токен
        const csrfData = await this.getCsrfToken();

        const response = await apiFetch(`${HOST}/portrait/auth/login/`, {
            method: 'POST',

            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfData.csrfToken
            },
            body: JSON.stringify({ username, password })
        });

        return response;
    }

    // Получение информации о текущем пользователе
    getCurrentUser() {
        return apiFetch(`${HOST}/portrait/auth/me/`, {
            method: 'GET'
        });
    }

    // Выход из аккаунта
    postLogout() {
        const csrfToken = this.getCookie('csrftoken');

        return apiFetch(`${HOST}/portrait/auth/logout/`, {
            method: 'POST',

            headers: {
                'X-CSRFToken': csrfToken
            }
        });
    }

    // Чтение cookie
    getCookie(name) {
        const cookie = document.cookie.split('; ').find(item => item.startsWith(`${name}=`));

        return cookie ? decodeURIComponent(cookie.split('=').slice(1).join('=')) : null;
    }

    getUserPermissions() {
        return apiFetch(`${HOST}/portrait/user/permissions/`);
    }

    getAuditSchema(tableName = null) {
        const params = new URLSearchParams();
        if (tableName) params.append('table_name', tableName);
        const url = `${HOST}/portrait/audit/schema/${params.toString() ? `?${params.toString()}` : ''}`;
        const promise = apiFetch(url);
        return promise;
    }

    getAuditTableData(tableName, limit = 10) {
        const params = new URLSearchParams();
        params.append('table_name', tableName);
        params.append('limit', limit);
        const url = `${HOST}/portrait/audit/table-data/?${params.toString()}`;
        const promise = apiFetch(url);
        return promise;
    }

    getAuditStats() {
        const url = `${HOST}/portrait/audit/stats/`;
        const promise = apiFetch(url);
        return promise;
    }

    postAuditExecuteSQL(query) {
        const promise = apiFetch(`${HOST}/portrait/audit/execute-sql/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ query })
        });
        return promise;
    }

    /* *** DATALOAD *** */

    postDataloadImportExcel(file, configJson) {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('config_json', JSON.stringify(configJson));
        const promise = apiFetch(`${HOST}/portrait/dataload/import-excel/`, {
            method: 'POST',
            body: formData
        });
        return promise;
    }

    /* *** UPLOAD *** */

    postUploadRsvResults(file) {
        return this.postUploadFile(file, 'rsv');
    }

    postUploadGrades(file) {
        return this.postUploadFile(file, 'grades');
    }

    postUploadTeachers(file) {
        return this.postUploadFile(file, 'teachers');
    }

    getUploadTemplate(type) {
        return apiFetch(`${HOST}/portrait/upload/template/?type=${encodeURIComponent(type)}`);
    }

    postUploadFile(file, type) {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('type', type);
        const promise = apiFetch(`${HOST}/portrait/upload/import/`, {
            method: 'POST',
            body: formData
        });
        return promise;
    }

    // Шаблоны загрузки
    getDataloadExpectedFields() {
        const promise = apiFetch(`${HOST}/portrait/dataload/expected-fields/`);
        return promise;
    }

    getDataloadTemplates() {
        const promise = apiFetch(`${HOST}/portrait/dataload/templates/`);
        return promise;
    }

    postDataloadTemplateSave(name, config, description = '') {
        const promise = apiFetch(`${HOST}/portrait/dataload/template-save/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, config, description })
        });
        return promise;
    }

    deleteDataloadTemplateDelete(templateId) {
        const promise = apiFetch(`${HOST}/portrait/dataload/template-delete/${templateId}/`, {
            method: 'DELETE'
        });
        return promise;
    }

    postParseCurriculum() {
        return apiFetch(`${HOST}/portrait/parse-curriculum/`, { method: 'POST' });
    }

    getParseCurriculumLog() {
        return apiFetch(`${HOST}/portrait/parse-curriculum/log/`);
    }

    getParseCurriculumMappings() {
        return apiFetch(`${HOST}/portrait/parse-curriculum/mappings/`);
    }

    // *** DATASESH *** */
    postPortraitDataseshNew() {
        const promise = apiFetch(`${HOST}/portrait/datasesh/new/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        return promise;
    }

    postPortraitDataseshExtractData(filters, start, end) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/extract-data/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filters, start, end })
        });
        return promise;
    }

    postPortraitDataseshUpdateFilters(sessionId, filters) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/update-filters/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: sessionId,
                filters: filters
            })
        });
        return promise;
    }

    postPortraitDataseshUpdateColumns(sessionId, columns) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/update-columns/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: sessionId,
                columns: columns
            })
        });
        return promise;
    }

    postPortraitDataseshUpdateWindow(sessionId, start, end) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/update-window/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: sessionId,
                start: start,
                end: end
            })
        });
        return promise;
    }

    postPortraitDataseshExportSelected(selectedIds) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/export-selected/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ selected_ids: selectedIds })
        });
        return promise;
    }

    postPortraitDataseshGroupSelected(selectedIds, grouppingColumn, filters) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/group-selected/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                selected_ids: selectedIds,
                groupping_column: grouppingColumn,
                filters: filters
            })
        });
        return promise;
    }

    postPortraitDataseshCountStats(sessionId) {
        const promise = apiFetch(`${HOST}/portrait/datasesh/count-stats/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: sessionId })
        });
        return promise;
    }

    /* *** statsresult *** */

    getPortraitCourses() {
        const promise = apiFetch(`${HOST}/portrait/courses/`);
        return promise;
    }

    getPortraitStudentEducation(studentId) {
        const params = new URLSearchParams({ stud_id: String(studentId) });

        return apiFetch(`${HOST}/portrait/student-education/?${params}`, {
            method: 'GET'
        });
    }

    getPortraitStudentResults(studentId) {
        const params = new URLSearchParams({ stud_id: studentId });

        return apiFetch(`${HOST}/portrait/student-results/?${params}`, {
            method: 'GET'
        });
    }

    getPortraitGetInstitutionDirections(selectedInstitutions) {
        const params = new URLSearchParams();
        selectedInstitutions?.forEach(id => params.append('institution_ids[]', id));
        const promise = apiFetch(`${HOST}/portrait/get-institution-directions/?${params}`);
        return promise;
    }

    getPortraitGetFilterOptionsWithCounts(
        sessionId,
        selectedInstitutions,
        selectedDirections,
        selectedCourses,
        selectedTestAttempts,
        selectedCompetencies
    ) {
        const params = new URLSearchParams({ session_id: sessionId });
        selectedInstitutions?.forEach(id => params.append('institution_ids[]', id));
        selectedDirections?.forEach(dir => params.append('directions[]', dir));
        selectedCourses?.forEach(course => params.append('courses[]', course));
        selectedTestAttempts?.forEach(attempts => params.append('test_attempts[]', attempts));
        selectedCompetencies?.forEach(comp => params.append('competencies[]', comp));
        const promise = apiFetch(`${HOST}/portrait/get-filter-options-with-counts/?${params}`);
        return promise;
    }

    getPortraitCentersByRegion(year) {
        const promise = apiFetch(`${HOST}/portrait/centers-by-region/?year=${encodeURIComponent(year)}`);
        return promise;
    }

    getMotivatorStatistics(filters) {
        const params = new URLSearchParams();
        if (filters.institute) params.append('institute', filters.institute);
        if (filters.specialty) params.append('specialty', filters.specialty);
        if (filters.year) params.append('year', filters.year);
        if (filters.group_by) params.append('group_by', filters.group_by);

        const queryString = params.toString();
        const url = `${HOST}/portrait/motivator-statistics/${queryString ? `?${queryString}` : ''}`;

        const promise = apiFetch(url);
        return promise;
    }

    /* ============================================================ */
    /*                    АНАЛИТИЧЕСКИЕ ENDPOINTS                   */
    /* ============================================================ */

    /** GET /portrait/analyze-student-vam/ - VAM для конкретного студента */
    getAnalyzeStudentVam(studentId, competency = 'res_comp_leadership') {
        const params = new URLSearchParams({ student_id: studentId, competency });
        const promise = apiFetch(`${HOST}/portrait/analyze-student-vam/?${params}`);
        return promise;
    }

    /** POST /portrait/analyze-cohort-lgm/ - LGM для когорты */
    postAnalyzeCohortLgm(competency, institutionIds = [], directionIds = [], groupBy = 'institution') {
        const promise = apiFetch(`${HOST}/portrait/analyze-cohort-lgm/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                competency,
                institution_ids: institutionIds,
                direction_ids: directionIds,
                group_by: groupBy
            })
        });
        return promise;
    }

    /** POST /portrait/get-lgm-growers/ - Списки быстро- и медленнорастущих студентов для группы */
    postGetLgmGrowers(competency, groupBy, groupId, institutionIds = [], directionIds = []) {
        const promise = apiFetch(`${HOST}/portrait/get-lgm-growers/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                competency,
                group_by: groupBy,
                group_id: groupId,
                institution_ids: institutionIds,
                direction_ids: directionIds
            })
        });
        return promise;
    }

    /** GET /portrait/analyze-all-disciplines-impact/ - Комплексный анализ всех дисциплин */
    getAnalyzeAllDisciplinesImpact() {
        const promise = apiFetch(`${HOST}/portrait/analyze-all-disciplines-impact/`);
        return promise;
    }

    /** POST /portrait/analyze-discipline-impact-advanced/ - Продвинутый анализ с фильтрами */
    postAnalyzeDisciplineImpactAdvanced(
        competencies = ['res_comp_leadership'],
        disciplines = [],
        institutionIds = [],
        directionIds = [],
        minStudents = 5
    ) {
        const promise = apiFetch(`${HOST}/portrait/analyze-discipline-impact-advanced/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                competencies,
                disciplines,
                institution_ids: institutionIds,
                direction_ids: directionIds,
                min_students: minStudents
            })
        });
        return promise;
    }

    /** POST /portrait/get-discipline-heatmap-data/ - Тепловая карта */
    postGetDisciplineHeatmapData(institutionIds = [], directionIds = []) {
        const promise = apiFetch(`${HOST}/portrait/get-discipline-heatmap-data/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                institution_ids: institutionIds,
                direction_ids: directionIds
            })
        });
        return promise;
    }

    /** GET /portrait/get-disciplines/ - список всех дисциплин */
    getPortraitGetDisciplines() {
        const promise = apiFetch(`${HOST}/portrait/get-disciplines/`);
        return promise;
    }

    /** GET /portrait/analyze-student-discipline-impact/ - влияние дисциплин на студента */
    getStudentDisciplineImpact(studentId) {
        const params = new URLSearchParams({ student_id: studentId });
        const promise = apiFetch(`${HOST}/portrait/analyze-student-discipline-impact/?${params}`);
        return promise;
    }

    postGetCompetencyLevelFlow(competency, institutionIds, directionIds) {
        const promise = apiFetch(`${HOST}/portrait/get-competency-level-flow/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                competency,
                institution_ids: institutionIds,
                direction_ids: directionIds
            })
        });
        return promise;
    }

    postGetCompetencyLevelFlowYearly(competency, institutionIds, directionIds) {
        const promise = apiFetch(`${HOST}/portrait/get-competency-level-flow-yearly/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                competency,
                institution_ids: institutionIds,
                direction_ids: directionIds
            })
        });
        return promise;
    }

    postGetVamTrendData(body) {
        const promise = apiFetch(`${HOST}/portrait/get-vam-trend-data/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        return promise;
    }

    postAiAnalyticsSummary(contextType, filters) {
        const promise = apiFetch(`${HOST}/portrait/ai-analytics-summary/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                context_type: contextType,
                filters: filters
            })
        });
        return promise;
    }

    getEducationProfilesComparison(filters) {
        const params = new URLSearchParams();
        if (filters.specialties && filters.specialties.length) {
            params.append('specialties', filters.specialties.join(','));
        }
        if (filters.year) params.append('year', filters.year);
        if (filters.include_motivators !== undefined) {
            params.append('include_motivators', filters.include_motivators);
        }
        if (filters.include_values !== undefined) {
            params.append('include_values', filters.include_values);
        }

        const url = `${HOST}/portrait/education-profiles-comparison/${params.toString() ? `?${params.toString()}` : ''}`;
        const promise = apiFetch(url);
        return promise;
    }

    /** GET /portrait/analyze-transfers/ - сводный анализ переводов */
    getAnalyzeTransfers(queryString = '') {
        const promise = apiFetch(`${HOST}/portrait/analyze-transfers/${queryString ? '?' + queryString : ''}`);
        return promise;
    }

    /** POST /portrait/analyze-transfer-students/ - детальный список студентов с переводами */
    postAnalyzeTransferStudents(body) {
        const promise = apiFetch(`${HOST}/portrait/analyze-transfer-students/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        return promise;
    }

    getInstitutions() {
        const promise = apiFetch(`${HOST}/portrait/get-institutions/`);
        return promise;
    }

    getAvailableYears() {
        const promise = apiFetch(`${HOST}/portrait/get-available-years/`);
        return promise;
    }

    getStudentComparisonStats(studentId, year) {
        const params = new URLSearchParams();
        params.append('student_id', studentId);
        if (year) params.append('year', year);

        const url = `${HOST}/portrait/student-comparison-stats/?${params.toString()}`;
        const promise = apiFetch(url);
        return promise;
    }

    /**
     * @param {number} [institute] ID вуза.
     * @returns {Promise<Response>} institutes/specialties: { value: number, label: string }[]; years/specialtyActivities: { value: string, label: string }[].
     */
    getFilterOptions(institute) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        const promise = apiFetch(`${HOST}/portrait/Filter-options/?${params}`);
        return promise;
    }

    getStudentInterestsOptions() {
        const params = new URLSearchParams();
        return apiFetch(`${HOST}/portrait/student-interests-options/?${params}`);
    }

    getCompetencyAverageByYears(institute, specialty) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        const promise = apiFetch(`${HOST}/portrait/competency-average-by-years/?${params}`);
        return promise;
    }

    getTeachersTable() {
        return apiFetch(`${HOST}/portrait/teachers/get_teachers_table/`);
    }

    /** @description Scientific activity filtered by institution, publication year or teacher. */
    getScientificActivity({ teacherId, institutionId, year, page = 1 } = {}) {
        const params = new URLSearchParams({ page: String(page) });
        if (teacherId) params.set('teacher_id', String(teacherId));
        if (institutionId) params.set('institution_id', String(institutionId));
        if (year) params.set('year', String(year));
        const path = teacherId ? 'teachers/scientific-activity' : 'science/statistics';
        return apiFetch(`${HOST}/portrait/${path}/?${params}`);
    }

    getTeacherById(teacherId) {
        const params = new URLSearchParams({ teacher_id: String(teacherId) });
        return apiFetch(`${HOST}/portrait/teachers/byId/?${params}`);
    }

    getMyTeacherProfile() {
        return apiFetch(`${HOST}/portrait/teachers/me/`);
    }

    getMatchingTeachersByStudent(studentId) {
        const params = new URLSearchParams({ student_id: studentId });
        return apiFetch(`${HOST}/portrait/matching/get_matching_teachers_by_student/?${params}`);
    }

    getMatchGroups(specialty, university, course) {
        const params = new URLSearchParams({ specialty, university, course });
        return apiFetch(`${HOST}/portrait/matching/get_match_groups/?${params}`);
    }

    /** @param {MatchingStudentsInput} input */
    getMatchingStudents({ studentId, amount = 1, sameGroup, course, motivators, competences, values }) {
        const params = new URLSearchParams({ student_id: String(studentId), amount: String(amount) });
        if (sameGroup !== undefined) params.set('sameGroup', String(sameGroup));
        if (course !== undefined) params.set('course', String(course));
        if (motivators !== undefined) params.set('motivators', String(motivators));
        if (competences !== undefined) params.set('competences', String(competences));
        if (values !== undefined) params.set('values', String(values));
        return apiFetch(`${HOST}/portrait/matching/get_matching_students/?${params}`);
    }
    getScoresResult(institute, specialty, year) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);
        const promise = apiFetch(`${HOST}/portrait/scores-result/?${params}`);
        return promise;
    }

    getDataBoxplot(institute, specialty, year) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);
        const promise = apiFetch(`${HOST}/portrait/comp-boxplot/?${params}`);
        return promise;
    }

    getDashboardStats(institute, specialty, year) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);
        const promise = apiFetch(`${HOST}/portrait/dashboard-stats/?${params}`);
        return promise;
    }

    getMotivationCounts(institute, specialty, year) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);
        const promise = apiFetch(`${HOST}/portrait/motivation-counts/?${params}`);
        return promise;
    }

    postGetBoxplotData(competency, institutionIds = [], directionIds = [], groupBy = 'auto') {
        const promise = apiFetch(`${HOST}/portrait/get-boxplot-data/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                competency,
                institution_ids: institutionIds,
                direction_ids: directionIds,
                group_by: groupBy
            })
        });
        return promise;
    }

    // Цифровой портрет студента
    getGradesCompetencyCorrelation(institute, specialty, year, discipline, competency) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);
        if (discipline) params.append('discipline', discipline);
        if (competency) params.append('competency', competency);
        const promise = apiFetch(`${HOST}/portrait/grades-competency-correlation/?${params}`);
        return promise;
    }

    getCompetencyTrendByYear(institute, specialty) {
        const params = new URLSearchParams();
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        const promise = apiFetch(`${HOST}/portrait/competency-trend-by-year/?${params}`);
        return promise;
    }

    getTopCorrelations({ topN = 20, sortBy = 'abs', minN = 30, institute = null, specialty = null, year = null } = {}) {
        const params = new URLSearchParams();
        params.append('top_n', topN);
        params.append('sort_by', sortBy);
        params.append('min_n', minN);
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);

        const promise = apiFetch(`${HOST}/portrait/top-correlations/?${params}`);
        return promise;
    }

    getCompetencySegmentation({ competency, institute = null, specialty = null, year = null, motivatorThreshold = 600 } = {}) {
        const params = new URLSearchParams();
        params.append('competency', competency);
        params.append('motivator_threshold', motivatorThreshold);
        if (institute) params.append('institute', institute);
        if (specialty) params.append('specialty', specialty);
        if (year) params.append('year', year);

        const promise = apiFetch(`${HOST}/portrait/competency-segmentation/?${params}`);
        return promise;
    }

    getStudentsList(search = '', limit = 50, studentId = null) {
        const params = new URLSearchParams();

        if (search) params.append('search', search);
        if (studentId !== null) params.append('student_id', studentId);

        params.append('limit', limit);

        const url = `${HOST}/portrait/students/list/?${params.toString()}`;
        return apiFetch(url);
    }

    /** @param {StudentRequirementsInput} [input={}] */
    getStudentByRequirements(input = {}) {
        return apiFetch(`${HOST}/portrait/students/by-requirements/`, {
            method: 'POST',
            body: JSON.stringify(input)
        });
    }

    getStudentPortrait(studentId) {
        const url = `${HOST}/portrait/students/portrait/?student_id=${studentId}`;
        const promise = apiFetch(url);
        return promise;
    }

    getStudentById(studentId) {
        const params = new URLSearchParams({ student_id: String(studentId) });
        return apiFetch(`${HOST}/portrait/students/byId/?${params}`);
    }

    /* *** GENDOX *** */

    getStudentResumeData(studentId, year) {
        const params = new URLSearchParams();

        params.append('student_id', studentId);

        // Передаём учебный год только тогда, когда он действительно выбран
        if (year !== null && year !== undefined && year !== '' && year !== 'null') {
            params.append('year', year);
        }

        params.append('with_ai', 'true');

        return apiFetch(`${HOST}/portrait/gendox/student-resume-data/?${params}`);
    }

    windowGenerateDocxResume(studentId) {
        const params = new URLSearchParams();
        params.append('student_id', studentId);
        return new WindowChain(`${HOST}/portrait/gendox/generate-resume-docx/?${params}`);
    }

    // Генерация отчёта по географии
    getGeographyReport(year) {
        const url = `${HOST}/portrait/gendox/geography-report/?year=${encodeURIComponent(year)}`;
        const promise = apiFetch(url);
        return promise;
    }

    /**
     * @param {ProjectQuery} [query]
     * @returns {Promise<Response>} Ответ с телом JSON в формате {@link ProjectsResponse}.
     */
    getProjects({ q = '', limit = 50, offset = 0 } = {}) {
        const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
        if (q) {
            params.set('q', q);
        }
        return fetch(`${HOST}/portrait/projects/?${params}`, { credentials: 'include' });
    }

    /**
     * Пресет требований К–М–Ц для формы подбора: по проекту или по теме (категории Добро.рф).
     * @param {{ projectId?: number, theme?: string }} params Ровно один из параметров
     * @returns {Promise<Response>} Ответ с телом { ok, data: { requirements, presetVersion, profile } }; profile — признаки выбранного проекта или null для категории.
     */
    getProjectPresets({ projectId, theme } = {}) {
        const params = new URLSearchParams();
        if (projectId) params.set('project_id', String(projectId));
        if (theme) params.set('theme', theme);
        return apiFetch(`${HOST}/portrait/projects/presets/?${params}`);
    }

    /** @param {File} file Паспорт проекта */
    async analyzeProjectPassport(file) {
        const { csrfToken } = await this.getCsrfToken();
        const body = new FormData();
        body.append('file', file);
        return apiFetch(`${HOST}/portrait/projects/passports/analyze/`, {
            method: 'POST',
            headers: { 'X-CSRFToken': csrfToken },
            body
        });
    }

    /** @param {ProjectInput} projectInput Описание свободной темы */
    async analyzeProjectTopic(projectInput) {
        const { csrfToken } = await this.getCsrfToken();
        return apiFetch(`${HOST}/portrait/projects/free-topic/analyze/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: JSON.stringify(projectInput)
        });
    }

    /* *** DUPLICATE ACCOUNTS *** */

    getDuplicateAccounts() {
        const promise = apiFetch(`${HOST}/portrait/duplicate-accounts/`);
        return promise;
    }

    getPossibleDuplicateAccounts() {
        const promise = apiFetch(`${HOST}/portrait/possible-duplicate-accounts/`);
        return promise;
    }

    getStudentInterests(studentId) {
        const params = new URLSearchParams({ student_id: String(studentId) });
        return apiFetch(`${HOST}/portrait/interests/get_student_interests/?${params}`);
    }

    async updateStudentInterests(studentId, changes) {
        const numericStudentId = Number(studentId);

        if (!Number.isInteger(numericStudentId) || numericStudentId <= 0) {
            throw new Error('Некорректный ID студента');
        }

        const { csrfToken } = await this.getCsrfToken();

        return apiFetch(`${HOST}/portrait/interests/update_student_interests/`, {
            method: 'PATCH',

            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                student_id: numericStudentId,
                changes
            })
        });
    }
}
export default new Api();
