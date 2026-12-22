"""Сессия пользователя, профили, научная деятельность и документы."""

from ..auth import ACCESS_PERMISSION_KEYS
from ..helpers.helpers import INDICATORS
from .contracts import (
    BOOL, DOCX, FILE, FRACTION, ID, INT, NULLABLE_INT, NULLABLE_NUMBER, NULLABLE_STRING, NUMBER, OBJECT, STRING, YEAR,
    array, data, obj, ok, operation, param, ref,
)

STUDENT_ID = param("student_id", ID, "ID участника диагностики", required=True)
STUD_ID = param("stud_id", ID, "ID участника диагностики", required=True)
TEACHER_ID = param("teacher_id", ID, "ID преподавателя", required=True)
WITH_AI = param("with_ai", {**BOOL, "default": True}, "Добавить автоматическую интерпретацию результатов")
ACCOUNT = dict(user_id=ID, username=STRING, account_type=STRING, participant_id={**ID, "nullable": True},
               is_authenticated=BOOL)
INTERESTS = data(obj(studentId=ID, interests=array(STRING)))
SCIENCE_QUERY = [
    param("institution_id", ID, "Подразделение преподавателя"),
    param("year", {**INT, "minimum": 1500, "maximum": 2200}, "Год публикации"),
    param("page", {**ID, "default": 1}),
]
SCIENCE_ACCESS = "Доступно администраторам, Центру компетенций и администраторам подразделений."
TEACHER_DATA = data(ref("Teacher"))
STUB = "Заглушка. Возвращает пустой объект data."
EDUCATION = dict(institution=NULLABLE_STRING, specialty=NULLABLE_STRING, edu_level=NULLABLE_STRING,
                 study_form=NULLABLE_STRING)
SCORES = {field: NULLABLE_INT for group in ("competencies", "values") for field in INDICATORS[group]}
# Подбор отдаёт Decimal через DjangoJSONEncoder, а эндпоинт результатов приводит мотиваторы к float.
MOTIVATOR = {**NULLABLE_STRING, "example": "540.00"}
PERCENT = {**NUMBER, "minimum": 0, "maximum": 100}
TERM_COUNTS = array(obj(name=STRING, count=INT))
SCHEMAS = {
    "Student": obj(id=ID, rsv_id=NULLABLE_STRING, name=STRING, institution=STRING,
                   specialty=STRING, course=NULLABLE_INT, gender=NULLABLE_STRING),
    "Participant": obj(stud_id=ID, stud_rsv=STRING, stud_name=STRING, stud_gender=NULLABLE_STRING,
                       course_num=NULLABLE_INT, **EDUCATION),
    "Diagnostic": obj(
        res_id=ID, res_year=YEAR, res_course=NULLABLE_INT, res_potential=NULLABLE_STRING,
        res_report=NULLABLE_STRING, center=NULLABLE_STRING, **EDUCATION, **SCORES,
        **dict.fromkeys(INDICATORS["motivators"], NUMBER),
    ),
    "Performance": obj(
        id=ID, year=YEAR, discipline=STRING, current=NULLABLE_NUMBER, digital=NULLABLE_NUMBER,
        main=NULLABLE_STRING, first_retake=NULLABLE_STRING, second_retake=NULLABLE_STRING,
        grade_retake=NULLABLE_STRING, final=NULLABLE_STRING,
    ),
    "Teacher": obj(
        id=ID, teacher_id=ID, name=STRING, gender=STRING, position=STRING, institution=STRING, institution_id=NULLABLE_INT,
        source_row=NULLABLE_INT, experience=NULLABLE_INT, education_details=array(STRING),
        education=array(obj(education_type=STRING, direction=STRING, qualification=STRING)), disciplines=array(STRING),
        academic_degree=STRING, academic_title=STRING, qualification=STRING, edu_level=STRING,
        professional_development=array({}), professional_retraining=array({}), interests=array(STRING),
    ),
    "Science": obj(
        publications_count=INT, teachers_count=INT, directions_count=INT,
        coverage=obj(with_keywords=INT, with_topics=INT, unknown_year=INT),
        topic_groups=obj(all=TERM_COUNTS, ru=TERM_COUNTS, latin=TERM_COUNTS),
        direction_groups={**OBJECT, "additionalProperties": obj(count=INT, items=TERM_COUNTS)},
        popular_topics=TERM_COUNTS, directions=TERM_COUNTS, by_year=array(obj(year=INT, count=INT)),
        page=ID, page_size=ID, match_status=STRING, available_years=array(INT),
        publications=array(obj(id=ID, title=STRING, year=NULLABLE_INT, keywords=array(STRING), topics=OBJECT,
                               url=NULLABLE_STRING, teacher_ids=array(ID))),
        institutions=array(obj(inst_id=ID, inst_name=STRING)),
    ),
    "Candidate": obj(
        studentId=ID, resultId=ID, studentName=NULLABLE_STRING, studentCode=NULLABLE_STRING, institution=NULLABLE_STRING,
        specialty=NULLABLE_STRING, specialtyId=NULLABLE_INT, course=NULLABLE_INT, year=YEAR,
        matchScore={**PERCENT, "nullable": True}, matchCoverage=FRACTION, matchBreakdown=ref("MatchBreakdown"),
        similarity=obj(overall=PERCENT, coverage=PERCENT, **dict.fromkeys(INDICATORS, {**PERCENT, "nullable": True})),
        **SCORES, **dict.fromkeys(INDICATORS["motivators"], MOTIVATOR),
    ),
}

ACCESS = {
    "health": operation("get", "Проверить доступность API", obj("status", status=STRING)),
    "auth_csrf": operation("get", "Получить CSRF-токен", ok(csrfToken=STRING),
                           description="Сохраняйте cookie ответа и передавайте csrfToken в заголовке X-CSRFToken."),
    "auth_login": operation(
        "post", "Создать сессию", ok(**ACCOUNT, message=STRING), errors=(400, 401, 403),
        body=obj("username", "password", username=STRING, password={**STRING, "format": "password", "writeOnly": True}),
        description="После входа Django обновляет CSRF-токен. Для следующего запроса получите новый токен.",
    ),
    "auth_current_user": operation("get", "Получить текущую учётную запись",
                                   ok(**ACCOUNT, email=STRING, first_name=STRING, last_name=STRING), errors=(403,)),
    "auth_logout": operation("post", "Завершить текущую сессию", ok(message=STRING, is_authenticated=BOOL),
                             errors=(403,)),
    "user_permissions": operation("get", "Получить права текущего пользователя",
                                  ok(**ACCOUNT, permissions=obj(**dict.fromkeys(ACCESS_PERMISSION_KEYS, BOOL))),
                                  errors=(403,)),
}

STUDENTS = {
    "student_results": operation(
        "get", "Получить диагностики РСВ студента", ok(student=ref("Participant"), results=array(ref("Diagnostic"))),
        query=[STUD_ID], errors=(400, 403, 404, 500),
        description="Студент может запросить только свои результаты. Этот обработчик заменяет отсутствующие мотиваторы нулём.",
    ),
    "student_education": operation(
        "get", "Получить историю обучения и успеваемость",
        ok(student=ref("Participant"), performances=array(ref("Performance")),
           education_history=array(obj(year=YEAR, result_course=NULLABLE_INT, center=NULLABLE_STRING, **EDUCATION))),
        query=[STUD_ID], errors=(400, 403, 404, 500),
    ),
    "students_list": operation(
        "get", "Найти студентов", ok(data=array(ref("Student")), total=INT),
        description="Студенту доступна только своя запись по student_id. Для поиска по списку требуется canViewPortrait.",
        query=[param("search", STRING, "ФИО или идентификатор"), param("student_id", ID),
               param("limit", {**INT, "default": 50})], errors=(500,),
    ),
    "student_portrait": operation(
        "get", "Получить индивидуальный профиль студента",
        data(obj(student_info=OBJECT, test_results=array(OBJECT), academic_performance=array(OBJECT), courses=array(OBJECT))),
        query=[STUDENT_ID], errors=(400, 404, 500),
    ),
    "student_by_id": operation(
        "get", "Проверить образовательную траекторию и интересы", data(obj(
            student_id=ID, transfer={}, duplicate_account={}, repeated_year={}, expelled={"nullable": True},
            education=array(OBJECT), interests=array(STRING),
        )), query=[STUDENT_ID], errors=(400, 404, 500),
    ),
    "student_interests": operation("get", "Получить варианты интересов", data(array(STRING)),
                                   description="Заглушка. Список пока пуст.", errors=(500,)),
    "get_student_interests": operation("get", "Получить выбранные интересы", INTERESTS,
                                       query=[STUDENT_ID], errors=(400, 404, 500)),
    "update_student_interests": operation(
        "patch", "Изменить собственные интересы", INTERESTS,
        body=obj("student_id", "changes", student_id=ID,
                 changes={**OBJECT, "additionalProperties": BOOL, "example": {"programming": True}}),
        description="Ключи changes — коды интересов. Значение true добавляет интерес, false удаляет его. "
                    "Разрешено изменять только профиль связанного участника.", errors=(400, 403, 404, 500),
    ),
    "duplicate_accounts": operation("get", "Проверить дубли учётных записей", ok(message=STRING, students=array(OBJECT)),
                                    description="Заглушка. Сейчас возвращает пустой список."),
    "possible-duplicate-accounts/": operation("get", "Найти возможные дубли участников",
                                             ok(students=array(OBJECT)), errors=(500,)),
}

TEACHERS = {
    "teachers_table": operation("get", "Получить список преподавателей", data(array(ref("Teacher")))),
    "teacher_by_id": operation("get", "Открыть профиль преподавателя", TEACHER_DATA,
                               query=[TEACHER_ID], errors=(400, 404)),
    "my_teacher_profile": operation("get", "Открыть свой профиль преподавателя", TEACHER_DATA, errors=(403, 404)),
    "science_statistics": operation("get", "Сводка научной деятельности", data(ref("Science")),
                                    query=SCIENCE_QUERY, description=SCIENCE_ACCESS, errors=(400, 403, 503)),
    "teacher_scientific_activity": operation(
        "get", "Получить публикации и статистику преподавателя", data(ref("Science")),
        query=[TEACHER_ID, *SCIENCE_QUERY], description=SCIENCE_ACCESS, errors=(400, 403, 404, 503),
    ),
}

MATCHING = {
    "matching_teachers_by_student": operation(
        "get", "Подобрать преподавателей для студента", data(OBJECT),
        query=[param("student_id", ID, "Студенту нужно указать собственный ID участника диагностики")],
        description=STUB, errors=(400, 500),
    ),
    "match_groups": operation("get", "Подобрать учебные команды", data(OBJECT), description=STUB, errors=(500,)),
    "matching_students": operation(
        "get", "Найти похожих студентов", data(obj(sourceStudentId=ID, total=INT, students=array(ref("Candidate")))),
        query=[STUDENT_ID, param("amount", {**ID, "maximum": 100, "default": 1}),
               param("sameGroup", {**BOOL, "default": False}, "Ограничить поиск той же специальностью"),
               param("course", ID), *[param(field, {**BOOL, "default": True})
                                     for field in ("motivators", "competences", "values")]],
        errors=(400, 404, 500), description="Для сравнения включите хотя бы одну группу показателей.",
    ),
}

DOCUMENTS = {
    "gendox_generate_resume_docx": operation("get", "Скачать резюме студента", FILE, produces=DOCX,
                                             query=[STUDENT_ID, WITH_AI], errors=(400, 404, 500)),
    "gendox_student_resume_data": operation(
        "get", "Получить данные резюме", data(obj(
            personal_info=obj(student_id=STRING, name=STRING, gender=STRING, rsv_id=STRING),
            education=obj(institution=STRING, direction=STRING, form=STRING, level=STRING, course=NULLABLE_INT),
            competencies=array(obj(field=STRING, name=STRING, score=NUMBER, max_score=NUMBER, percentage=NUMBER, ai=OBJECT)),
            general_interpretation=NULLABLE_STRING, generated_at=STRING, year={**YEAR, "nullable": True},
            has_data=BOOL, message=STRING,
        )),
        query=[STUDENT_ID, param("year", YEAR), WITH_AI], errors=(400, 404, 500),
    ),
    "gendox_geography_report": operation("get", "Скачать отчёт о географии участников", FILE,
                                         query=[param("year", {**YEAR, "default": "2024/2025"})], produces=DOCX,
                                         errors=(400, 500)),
}
