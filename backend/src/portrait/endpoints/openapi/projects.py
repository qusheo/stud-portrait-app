"""Каталог, ввод темы и паспорта, классификация и оба направления подбора."""

from studportrait_classifier.core import FIELDS
from studportrait_classifier.passports import UNIVERSITY_PASSPORT
from studportrait_classifier.specialties import SPECIALTY_ACTIVITY_NAMES
from studportrait_classifier.unified import FREE_TOPIC

from ..helpers.helpers import INDICATORS, LEVELS
from .contracts import (
    BOOL, FILE, FRACTION, ID, INT, MULTIPART, NULLABLE_STRING, NUMBER, OBJECT, STRING,
    array, choices, data, obj, ok, operation, param, ref,
)
from .people import STUDENT_ID

SCORES = {**OBJECT, "additionalProperties": FRACTION}
MATCH_SCORE = {**FRACTION, "nullable": True, "description": "При нехватке данных для оценки возвращается null."}
OFFSET = {**INT, "minimum": 0, "default": 0}
SOURCE_FIELDS = {**dict.fromkeys(FIELDS, STRING), "tasks": {"oneOf": [STRING, array(STRING)]}}
SOURCE_KIND = choices([FREE_TOPIC, UNIVERSITY_PASSPORT])
LEVEL = choices(LEVELS)
SEARCH_ACCESS = "Требуется право canViewSearch."
PROJECT_DATE = {**NULLABLE_STRING, "format": "date"}
TOPIC_EXAMPLE = {
    "title": "Сайт для волонтёров",
    "description": "Команда разработает сайт для размещения волонтёрских заявок.",
    "expected_product": "Работающий веб-сайт",
}
SCHEMAS = {
    "Project": obj(
        id=ID, title=STRING, description=NULLABLE_STRING, organization=NULLABLE_STRING, published_at=PROJECT_DATE,
        period_start=PROJECT_DATE, period_end=PROJECT_DATE, target_audience=NULLABLE_STRING, desired_product=NULLABLE_STRING,
        categories=array(STRING), url=STRING, matchScore=MATCH_SCORE, matchBreakdown=ref("MatchBreakdown"),
        matchCoverage=FRACTION,
    ),
    "MatchBreakdown": obj(
        interests=obj(score=MATCH_SCORE, reason=NULLABLE_STRING,
                      matches=array(obj(interest=STRING, topic=FRACTION, task=FRACTION))),
        specialty=obj(score=MATCH_SCORE, reason=NULLABLE_STRING,
                      matches=array(obj(activity=STRING, project=FRACTION, specialty=FRACTION, fit=FRACTION))),
        mcv=obj(score=MATCH_SCORE, projectType=NULLABLE_STRING),
    ),
    "Requirements": obj(**{
        category: obj(**dict.fromkeys(fields, LEVEL)) | {"additionalProperties": False}
        for category, fields in INDICATORS.items()
    }) | {
        "additionalProperties": False,
        "description": "Показатели РСВ по категориям. Пустая категория задаёт средний уровень по всем её показателям.",
        "example": {"competencies": {"res_comp_leadership": "medium"}},
    },
    "ProjectInput": obj("source_kind", source_kind=SOURCE_KIND, **SOURCE_FIELDS) | {
        "description": "Подтверждённые поля проекта. Заполните хотя бы одно текстовое поле. Общий предел 100 000 символов.",
    },
    "FreeTopic": obj("title", "description", **SOURCE_FIELDS, expected_product=STRING) | {
        "anyOf": [{"required": ["expected_product"]}, {"required": ["desired_product"]}],
        "description": "Название, описание и результат обязательны. При передаче обоих полей приоритет у expected_product.",
        "example": TOPIC_EXAMPLE,
    },
    "ProjectProfile": obj(
        project_id={**ID, "nullable": True}, source_kind=STRING, classifier_version=STRING,
        topic_classes=array(STRING), activity_labels=array(STRING), product_labels=array(STRING),
        matched_phrases=array(STRING), interests=SCORES, activities=SCORES, products=SCORES,
        product_topics=SCORES, task_interests=SCORES, unknown_categories=array(STRING),
        evidence={**OBJECT, "additionalProperties": array(obj(source=STRING, phrase=STRING, strength=NUMBER, signal_class=INT))},
    ),
    "Analysis": obj(
        source_kind=SOURCE_KIND, project_input=ref("ProjectInput"), profile=ref("ProjectProfile"),
        requirements=ref("Requirements"), suggested_mcv=OBJECT, warnings=array(STRING),
        passport={**OBJECT, "nullable": True}, org_recommended_theme_2025_2026={},
    ),
    "StudentSelection": obj(
        requirements=ref("Requirements"), specialtyIds=array(ID), courses=array(ID), institution=ID,
        specialtyActivities={
            **array(choices(SPECIALTY_ACTIVITY_NAMES)),
            "description": "Свободный поиск без projectId и projectInput. Достаточно одного совпадения по специальности. "
                           "Код other включает указанные специальности, которых нет в карте классификатора.",
        },
        limit={**ID, "maximum": 100, "default": 30}, offset=OFFSET, projectId=ID, projectInput=ref("ProjectInput"),
    ) | {
        "not": {"required": ["projectId", "projectInput"]},
        "example": {"requirements": {"competencies": {"res_comp_leadership": "medium"}}, "limit": 10, "offset": 0},
    },
}

PROJECTS = {
    "dobro_projects": operation(
        "get", "Найти актуальные проекты Добро.РФ", ok(data=array(ref("Project")), total=INT, limit=INT, offset=INT),
        query=[param("q", STRING, "Название, описание или организация"),
               param("limit", {**ID, "maximum": 200, "default": 50}), param("offset", OFFSET)],
        errors=(400, 500),
    ),
    "project_presets": operation(
        "get", "Получить предлагаемые уровни К–М–Ц",
        data(obj(requirements=ref("Requirements"), presetVersion=STRING,
                 profile={"type": "object", "nullable": True, "description": "Профиль проекта. Для темы возвращается null."})),
        query=[param("project_id", ID), param("theme", STRING, "Категория Добро.РФ")],
        description="Передайте project_id или theme. Если заданы оба параметра, используется проект.",
        errors=(400, 404, 500),
    ),
    "project_passport_analysis": operation(
        "post", "Разобрать паспорт проекта", data(ref("Analysis")), consumes=MULTIPART,
        body=obj("file", file={**FILE, "description": "DOCX, текстовый PDF до 40 страниц, TXT или MD в UTF-8. До 10 МиБ."}),
        description=SEARCH_ACCESS + " Файл разбирается без записи в каталог.", errors=(400, 403, 413, 422),
    ),
    "project_free_topic_analysis": operation(
        "post", "Распознать тему, деятельность и продукт по свободному тексту", data(ref("Analysis")),
        body=ref("FreeTopic"), errors=(400, 403),
        description=SEARCH_ACCESS + " После проверки полей передайте data.project_input в projectInput целевого поиска.",
    ),
    "students_by_requirements": operation(
        "post", "Подобрать студентов по требованиям или проекту",
        data(obj(total=INT, limit=INT, offset=INT, students=array(ref("Candidate")))),
        body=ref("StudentSelection"), errors=(400, 403, 404, 500),
        description="Передайте требования и при необходимости один источник — projectId актуальной карточки "
                    "или проверенный projectInput. Для projectInput требуется canViewSearch. "
                    "При отсутствии требований и проекта возвращается список без оценки соответствия.",
    ),
    "project_recommendations": operation(
        "get", "Подобрать проекты студенту",
        data(obj(studentId=ID, personalizationComplete=BOOL, total=INT, limit=INT, projects=array(ref("Project")))),
        query=[STUDENT_ID, param("limit", {**ID, "maximum": 100, "default": 20})],
        description="Пользователь со связанным участником получает только собственные рекомендации.",
        errors=(400, 403, 404, 500),
    ),
}
