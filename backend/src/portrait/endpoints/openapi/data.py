"""Импорт, работа с выборкой, аудит и учебные планы."""

from ..upload.views import UPLOAD_TYPES
from .contracts import (
    BOOL, DATE_TIME, FILE, ID, INT, MULTIPART, NULLABLE_NUMBER, NULLABLE_STRING, NUMBER, OBJECT, STRING, XLSX,
    array, choices, data, obj, ok, operation, param, ref,
)

SESSION_ID = {**STRING, "format": "uuid"}
FILTERS = array(ref("DataFilter"))
COLUMNS = {**array(STRING), "nullable": True}
GROUP_COLUMN = choices(["part_gender", "center", "institution", "edu_level", "study_form", "specialty", "res_year", "res_course_num"])
YEAR_SERIES = array(obj(name=STRING, years=array(STRING), values=array(NUMBER)))
SELECTED = {**array(ID), "minItems": 1, "description": "Идентификаторы результатов диагностики res_id"}
SESSION = ok(session=ref("DataSession"))
UPLOAD_TYPE = choices(UPLOAD_TYPES, description="Результаты РСВ, оценки или преподаватели")
CONFIG_EXAMPLE = '{"sheets":[{"name":"Связь ФИО и ID","start_row":2,"columns":{"rsv_id":"A","student_name":"B"}}]}'
SHEET_FIELDS = dict(
    name=STRING, start_row=ID, columns={**OBJECT, "additionalProperties": STRING, "example": {"student_name": "B"}},
)

SCHEMAS = {
    "DataFilter": obj(
        "id", "field", "type", id=STRING, field=STRING, type=choices(["categorial", "numeric", "basic"]),
        categories={**array({}), "nullable": True}, selectedValues=array({}), min=NULLABLE_NUMBER, max=NULLABLE_NUMBER,
    ) | {
        "description": "Для categorial нужны categories, для numeric — min и max, для basic — selectedValues.",
        "oneOf": [
            obj("categories", type=choices(["categorial"]), categories=array({})),
            obj("min", "max", type=choices(["numeric"]), min=NUMBER, max=NUMBER),
            obj("selectedValues", type=choices(["basic"])),
        ],
        "example": {"id": "level", "field": "res_comp_leadership", "type": "numeric", "min": 400, "max": 800},
    },
    "DataSession": obj(id=SESSION_ID, created_at=DATE_TIME, last_activity=DATE_TIME, filters=FILTERS,
                       columns=COLUMNS, start=INT, end=INT, total_count=INT),
    "WorkbookConfig": obj("sheets", sheets=array(obj("name", "start_row", "columns", **SHEET_FIELDS))),
    "WorkbookTemplate": obj(sheets=array(obj(**SHEET_FIELDS))) | {
        "minProperties": 1,
        "description": "Можно сохранить неполный шаблон. Для импорта заполните поля по схеме WorkbookConfig.",
    },
}

AUDIT = {
    "audit_schema": operation(
        "get", "Посмотреть структуру таблиц",
        ok(schema=obj(total_tables=INT, total_rows=INT, tables=array(obj(name=STRING, full_name=STRING, verbose_name=STRING,
                                                        row_count=INT, column_count=INT, columns=array(OBJECT))))),
        query=[param("table_name", STRING, "Физическое имя таблицы")],
    ),
    "audit_table_data": operation(
        "get", "Посмотреть строки одной таблицы",
        ok(sample=obj(table_name=STRING, limit=INT, rows=array(OBJECT), total_rows=INT, columns=array(STRING))),
        query=[param("table_name", STRING, required=True), param("limit", {**INT, "default": 10, "minimum": 0})],
        errors=(400, 404, 500),
    ),
    "audit_sql": operation(
        "post", "Выполнить SQL-запрос",
        data(obj(rows=array(OBJECT), row_count=INT, columns=array(STRING), message=STRING, rows_affected=INT)),
        body=obj("query", query={**STRING, "example": "SELECT 1 AS result"}), errors=(400, 500),
        description="Запрос выполняется на подключённой базе. Учитывайте ограничения обработчика аудита.",
    ),
    "audit_stats": operation("get", "Получить статистику базы данных",
                             ok(info=obj(total_tables=INT, total_models=INT, total_rows=INT, db_size_mb=NUMBER, db_engine=STRING))),
}

IMPORT = {
    "upload_import": operation(
        "post", "Импортировать Excel по стандартному шаблону",
        ok(type=UPLOAD_TYPE, created=INT, updated=INT, skipped=INT, mapped=INT,
           participants_created=INT, participants_updated=INT),
        body=obj("file", "type", file=FILE, type=UPLOAD_TYPE), consumes=MULTIPART, errors=(400, 403, 500),
        description="Импорт записывает данные. Используйте шаблон для выбранного типа загрузки.",
    ),
    "upload_template": operation("get", "Скачать шаблон XLSX", FILE, produces=XLSX,
                                 query=[param("type", UPLOAD_TYPE, required=True)], errors=(400, 403)),
    "dataload_import_excel": operation(
        "post", "Загрузить Excel с сопоставлением столбцов",
        ok(created=INT, updated=INT, mapped=INT, participants_created=INT, participants_updated=INT),
        body=obj("file", "config_json", file=FILE,
                 config_json={**STRING, "example": CONFIG_EXAMPLE, "description": "Строка JSON по схеме WorkbookConfig"}),
        consumes=MULTIPART, errors=(400, 500),
        description="Импорт записывает данные. В config_json укажите листы, первую строку данных и буквы столбцов.",
    ),
    "dataload_expected_fields": operation(
        "get", "Получить ожидаемые поля листов Excel",
        ok() | {"description": "Ключи кроме ok — названия листов, значения — массивы кодов полей.",
                "additionalProperties": array(STRING)},
    ),
    "dataload_templates": operation(
        "get", "Получить сохранённые схемы импорта",
        ok(templates=array(obj(id=ID, name=STRING, description=NULLABLE_STRING, config=ref("WorkbookTemplate"),
                               updated_at={**DATE_TIME, "nullable": True}))),
    ),
    "dataload_template_save": operation(
        "post", "Создать или обновить схему по имени", ok(id=ID, name=STRING, created=BOOL),
        body=obj("name", "config", name=STRING, description=STRING, config=ref("WorkbookTemplate")), errors=(400, 500),
    ),
    "dataload_template_delete": operation("delete", "Удалить схему импорта", ok(status=STRING, id=ID), errors=(404,)),
}

SESSIONS = {
    "datasesh_new": operation("post", "Создать сессию выборки", SESSION,
                              description="Возвращает session.id. Срок хранения сессии обновляется при обращении."),
    "datasesh_extract_data": operation(
        "post", "Получить окно результатов по фильтрам",
        ok(results=array(OBJECT), filtered_count=INT, shown_count=INT, available_values=OBJECT),
        body=obj(filters=FILTERS, start={**INT, "minimum": 0, "default": 0}, end={**INT, "minimum": 0, "default": 1000}),
        errors=(400, 500), description="Границы окна задаются от нуля. Конец окна не может быть меньше начала.",
    ),
    "datasesh_update_filters": operation("post", "Обновить фильтры сессии", SESSION, errors=(400, 404),
                                        body=obj("session_id", session_id=SESSION_ID, filters=FILTERS)),
    "datasesh_update_columns": operation("post", "Выбрать столбцы сессии", SESSION, errors=(400, 404),
                                        body=obj("session_id", session_id=SESSION_ID, columns=COLUMNS)),
    "datasesh_update_window": operation("post", "Изменить границы окна сессии", SESSION, errors=(400, 404),
                                       body=obj("session_id", "start", "end", session_id=SESSION_ID, start=INT, end=INT)),
    "datasesh_export_selected": operation("post", "Выгрузить выбранные результаты в XLSX", FILE, produces=XLSX,
                                         body=obj("selected_ids", selected_ids=SELECTED), errors=(400, 500)),
    "datasesh_group_selected": operation(
        "post", "Сгруппировать выбранные результаты", ok(groups=array({}), grouped_data=OBJECT),
        body=obj("selected_ids", "groupping_column", selected_ids=SELECTED, groupping_column=GROUP_COLUMN, filters=FILTERS),
        description="Имя groupping_column соответствует написанию в обработчике.", errors=(400, 500),
    ),
    "datasesh_count_stats": operation(
        "post", "Рассчитать статистику сессии",
        ok(stats=obj(totalParticipants=INT, totalTests=INT, uniqueInstitutions=INT, uniqueCenters=INT,
                     participantsByFirstYear=OBJECT, participantsByCenter=OBJECT, participantsByInstitution=OBJECT,
                     specialtiesDistribution=OBJECT, testsByYear=OBJECT, competencesByYear=YEAR_SERIES,
                     motivatorsByYear=YEAR_SERIES, valuesByYear=YEAR_SERIES, available_values=OBJECT)),
        body=obj("session_id", session_id=SESSION_ID), errors=(400, 404, 500),
    ),
}

CURRICULUM = {
    "parse_curriculum": operation(
        "post", "Запустить фоновый разбор учебного плана",
        obj(status=choices(["started", "already_running"]), message=STRING, log_id=ID),
        body=obj(specialty_name=STRING), optional_body=True,
        description="Запускает внешний парсер. При активном задании возвращает его log_id.",
    ),
    "parse_curriculum_log": operation(
        "get", "Проверить десять последних запусков",
        ok(logs=array(obj(id=ID, status=STRING, started_at=DATE_TIME, finished_at={**DATE_TIME, "nullable": True},
                          disciplines_found=INT, disciplines_saved=INT, source_url=STRING, error_message=STRING))),
    ),
    "parse_curriculum_mappings": operation(
        "get", "Получить сохранённые связи дисциплин с компетенциями",
        ok(count=INT, mappings=array(obj(discipline=STRING, rsv_competencies=array(STRING),
                                         standard_competencies=array(STRING), semester=INT, parsed_at=DATE_TIME))),
    ),
}
