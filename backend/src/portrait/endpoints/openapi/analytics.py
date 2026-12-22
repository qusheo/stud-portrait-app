"""Статистика, образовательные траектории и аналитические отчёты."""

from ...constants import RsvCompetencies, RsvCourses
from .contracts import (
    BOOL, ID, INT, NULLABLE_NUMBER, NULLABLE_STRING, NUMBER, OBJECT, STRING, YEAR,
    array, choices, data, obj, ok, operation, param,
)
from .people import EDUCATION, STUDENT_ID

COMPETENCY = choices(RsvCompetencies.list)
DEFAULT_COMPETENCY = {**COMPETENCY, "default": RsvCompetencies.LEADERSHIP}
UNIT = param("institute", ID, "ID института")
SPECIALTY = param("specialty", ID, "ID направления")
PERIOD = param("year", YEAR)
FILTERS = [UNIT, SPECIALTY, PERIOD]
INSTITUTIONS = param("institution_ids[]", array(ID), "ID институтов")
DIRECTIONS = param("directions[]", array(ID), "ID направлений")
GROUP_BY = choices(["institution", "direction"], default="institution")
COHORT = dict(institution_ids=array(ID), direction_ids=array(ID))
FLOW = ok(nodes=array(OBJECT), links=array(obj(source={}, target={}, value=NUMBER)))
FLOW_BODY = obj("competency", competency=COMPETENCY, **COHORT)
TRANSFER = dict(institution_id=ID, competency=DEFAULT_COMPETENCY,
                transfer_type=choices(["institution", "direction", "both", ""], default=""))
OPTIONS = array(obj(value={}, label=STRING))
COURSE_GROWTH = obj(course=INT, value_added=NUMBER, ci_lower=NUMBER, ci_upper=NUMBER, n=INT)
GROWER = obj(student_id=ID, name=STRING, slope=NUMBER, intercept=NUMBER, institution=STRING, direction=STRING)
COHORT_RESULT = obj(
    group_id=ID, group_name=STRING, group_type=STRING, n_students=INT,
    mean_intercept=NUMBER, mean_slope=NUMBER, mean_r_squared=NUMBER, std_intercept=NUMBER, std_slope=NUMBER,
    actual_by_course=array(obj(course=INT, avg_score=NUMBER, n=INT)), interpretation=OBJECT,
    trajectories=array(obj(student_id=ID, intercept=NUMBER, slope=NUMBER, r_squared=NUMBER, measurements=INT)),
)

REFERENCE = {
    "get_institutions": operation("get", "Перечислить институты",
                                  ok(institutions=array(obj(inst_id=ID, inst_name=STRING))), errors=(500,)),
    "get_directions": operation("get", "Перечислить направления обучения",
                                ok(directions=array(obj(edu_spec_id=ID, edu_spec_name=STRING))), errors=(500,)),
    "get-disciplines": operation("get", "Получить дисциплины с числом участников",
                                 ok(disciplines=array(obj(id=ID, name=STRING, count=INT)), total_count=INT), errors=(500,)),
    "get_institution_directions": operation(
        "get", "Найти направления выбранных институтов", ok(directions=array(obj(id=ID, name=STRING))),
        query=[param("institution_ids", array(ID)), INSTITUTIONS],
        description="Используйте один вариант параметра. Приоритет у institution_ids без скобок.",
    ),
    "get_filter_options_with_counts": operation(
        "get", "Подсчитать доступные значения связанных фильтров",
        data(obj(institutions=array(OBJECT), directions=array(OBJECT), courses=array(OBJECT),
                 test_attempts=array(OBJECT), competencies=array(OBJECT), students=array(OBJECT), max_attempts=INT)),
        query=[param("institution_ids[]", array(STRING), "ID или названия институтов"),
               param("directions[]", array(STRING), "ID или названия направлений"),
               param("courses[]", array(ID)), param("test_attempts[]", array(ID))],
    ),
    "filter_options": operation("get", "Получить значения фильтров дашборда",
                                data(obj(institutes=OPTIONS, specialties=OPTIONS, years=OPTIONS,
                                         specialtyActivities=array(obj(value=STRING, label=STRING)))),
                                query=[UNIT], errors=(400, 500)),
    "available_years": operation("get", "Перечислить доступные учебные годы", data(OPTIONS), errors=(500,)),
}

STATISTICS = {
    "overall_stats": operation("get", "Получить общие показатели базы РСВ",
                               ok(unis=INT, centers=INT, results=INT, years=obj(min=INT, max=INT)), errors=(500,)),
    "dashboard_stats": operation(
        "get", "Сравнить показатели дашборда за два года",
        ok(col1=OBJECT, col2=OBJECT, col3=OBJECT, year=STRING, radar=array(OBJECT)), query=FILTERS, errors=(500,),
    ),
    "motivation_counts": operation("get", "Распределение мотиваторов по курсам",
                                   data(array(OBJECT)), query=FILTERS, errors=(500,)),
    "motivator_statistics": operation(
        "get", "Сравнить мотиваторы по направлениям и курсам", ok(group_by=STRING, data=array(OBJECT)),
        query=[*FILTERS, param("group_by", choices(["specialty", "course", "specialty_course"], default="specialty"))],
        errors=(400, 500),
    ),
    "courses": operation(
        "get", "Получить результаты прохождения курсов",
        ok(courses=array(obj(
            course_id=ID, participant=obj(part_id=ID, part_rsv_id=STRING, part_gender=NULLABLE_STRING, **EDUCATION),
            **dict.fromkeys(RsvCourses.list, NUMBER),
        ))), query=[INSTITUTIONS, DIRECTIONS],
    ),
    "centers_by_region": operation(
        "get", "Распределение результатов по регионам",
        ok(year=YEAR, data=array(obj(name=STRING, value=INT)), max_value=INT, total_centers=INT, available_years=array(YEAR)),
        query=[param("year", {**YEAR, "default": "2024/2025"})], errors=(400, 500),
    ),
    "scores_result": operation(
        "get", "Сопоставить оценки и компетенции по дисциплинам",
        ok(data=array(obj(discipline=STRING, participants=array(OBJECT))), names=array(STRING)), query=FILTERS, errors=(500,),
    ),
    "competency_average_by_years": operation("get", "Сравнить средние компетенции по годам",
                                              data(array(OBJECT)), query=[UNIT, SPECIALTY], errors=(500,)),
    "grades_competency_correlation": operation(
        "get", "Рассчитать корреляции оценок и компетенций",
        ok(correlations=array(obj(discipline=STRING, competency=STRING, value=NUMBER, n=INT)),
           scatter=array(OBJECT), disciplines=array(STRING), competencies=array(STRING)),
        query=[param("discipline", STRING), param("competency", COMPETENCY)], errors=(500,),
        description="Задайте дисциплину и компетенцию вместе для выбора точек диаграммы рассеяния.",
    ),
    "competency_trend_by_year": operation(
        "get", "Проследить динамику компетенций по курсам",
        ok(trends=array(obj(competency=STRING, points=array(obj(course=INT, avg=NUMBER, n=INT)))), competencies=array(STRING)),
        query=[UNIT, SPECIALTY], errors=(500,),
    ),
    "top_correlations": operation(
        "get", "Получить пары с наиболее выраженной корреляцией",
        ok(top=array(OBJECT), params=OBJECT, total_pairs=INT, total_disciplines=INT, message=STRING),
        query=[*FILTERS, param("top_n", {**ID, "maximum": 500, "default": 20}), param("min_n", {**INT, "minimum": 3, "default": 30}),
               param("sort_by", choices(["abs", "positive", "negative"], default="abs"))], errors=(500,),
    ),
    "competency_segmentation": operation(
        "get", "Сравнить группы с разным уровнем компетенции",
        ok(competency=STRING, competency_name=STRING, q1=NULLABLE_NUMBER, q3=NULLABLE_NUMBER, total_n=INT, message=STRING,
           motivator_threshold=INT, params=OBJECT, groups=array(OBJECT)),
        query=[param("competency", COMPETENCY, required=True), *FILTERS, param("motivator_threshold", {**INT, "default": 600})],
        errors=(400, 500),
    ),
}

TRAJECTORIES = {
    "analyze_student_vam": operation(
        "get", "Оценить индивидуальную динамику по модели VAM",
        obj("ok", ok=BOOL, has_data=BOOL, message=STRING, measurements=INT, average_value_added=NUMBER,
            total_growth=NUMBER, expected_growth_per_period=NUMBER, performance=STRING, performance_label=STRING,
            student_info=obj(student_id=STRING, rsv_id=STRING, name=STRING, competency=STRING),
            growth_by_period=array(obj(year=YEAR, course=INT, actual_growth=NUMBER, expected_growth=NUMBER, value_added=NUMBER))),
        query=[STUDENT_ID, param("competency", DEFAULT_COMPETENCY)], errors=(400, 500),
        description="При недостатке наблюдений ответ содержит has_data=false и пояснение.",
    ),
    "analyze_cohort_lgm": operation(
        "post", "Оценить рост компетенции в когортах по модели LGM",
        ok(competency=STRING, group_by=STRING, total_qualified_students=INT, data=array(COHORT_RESULT)),
        body=obj(competency=DEFAULT_COMPETENCY, group_by=GROUP_BY, **COHORT), errors=(404, 500),
    ),
    "get_vam_trend_data": operation(
        "post", "Рассчитать тренд VAM по группам и курсам",
        ok(competency=STRING, group_by=STRING, data=array(obj(group_id=ID, group_name=STRING, courses=array(COURSE_GROWTH)))),
        body=obj(group_by=GROUP_BY, competency=DEFAULT_COMPETENCY, selected_groups=array(ID),
                 filter_institutions=array(ID), filter_directions=array(ID), filter_courses=array(ID)), errors=(404, 500),
    ),
    "get_lgm_growers": operation(
        "post", "Сравнить быстрый и медленный рост в группе LGM",
        ok(group_id=ID, mean_slope=NUMBER, fast_growers=array(GROWER), slow_growers=array(GROWER),
           fast_count=INT, slow_count=INT),
        body=obj("group_id", group_id=ID, competency=DEFAULT_COMPETENCY, group_by=GROUP_BY, **COHORT),
        errors=(400, 404, 500),
    ),
    "get_competency_level_flow": operation("post", "Переходы между уровнями компетенции по курсам",
                                           FLOW, body=FLOW_BODY, errors=(400, 404, 500)),
    "get_competency_level_flow_yearly": operation("post", "Переходы между уровнями компетенции по годам",
                                                  FLOW, body=FLOW_BODY, errors=(400, 404, 500)),
    "analyze_transfers": operation(
        "get", "Оценить динамику компетенций при переводах",
        ok(summary=OBJECT, sankey=OBJECT, dynamics=array(OBJECT), by_type=OBJECT, competency=STRING, competency_name=STRING),
        query=[param(key, schema) for key, schema in TRANSFER.items()], errors=(500,),
    ),
    "analyze_transfer_students": operation(
        "post", "Получить студентов с историей переводов",
        ok(students=array(obj(part_id=ID, rsv_id=STRING, transfers=array(OBJECT), trajectory=array(OBJECT))),
           total=INT, competency=STRING, competency_name=STRING),
        body=obj(**TRANSFER, limit={**ID, "default": 50}), errors=(500,),
    ),
}

ANALYSIS = {
    "analyze_all_disciplines_impact": operation(
        "get", "Построить матрицу влияния всех дисциплин",
        ok(impact_matrix=array(obj(competency=STRING, competency_label=STRING, discipline=STRING,
                                   impact_data=OBJECT)), competencies_analyzed=INT), errors=(500,),
    ),
    "analyze_discipline_impact_advanced": operation(
        "post", "Проанализировать влияние выбранных дисциплин", ok(competencies_analyzed=INT, results=array(OBJECT)),
        body=obj(competencies={**array(COMPETENCY), "default": [RsvCompetencies.LEADERSHIP]},
                 disciplines=array(STRING), min_students={**ID, "default": 5}, **COHORT), errors=(500,),
    ),
    "get_discipline_heatmap_data": operation(
        "post", "Построить тепловую карту дисциплин и компетенций",
        ok(data=array(OBJECT), disciplines=array(STRING), competencies=array(STRING)), body=obj(**COHORT), errors=(500,),
    ),
    "analyze_student_discipline_impact": operation(
        "get", "Сравнить компетенции студента до и после дисциплин",
        data(array(obj(discipline=STRING, year=YEAR, grade={}, competencies_before=OBJECT, competencies_after=OBJECT))),
        query=[STUDENT_ID], errors=(400, 404, 500),
    ),
    "education_profiles_comparison": operation(
        "get", "Сравнить образовательные профили",
        data(obj(specialties=array(OBJECT), deltas=OBJECT, fields=OBJECT)),
        query=[param("specialties", {**STRING, "example": "1,2"}, "ID направлений через запятую"), PERIOD,
               param("include_motivators", {**BOOL, "default": True}), param("include_values", {**BOOL, "default": True})],
        errors=(500,),
    ),
    "get_boxplot_data": operation(
        "post", "Рассчитать квартили и выбросы компетенции",
        ok(competency=STRING, grouped=BOOL, group_by=STRING, groups=array(OBJECT), statistics=OBJECT,
           outliers=array(OBJECT), all_students=array(OBJECT)),
        body=obj("competency", competency=COMPETENCY, group_by=choices(["auto", "institution", "direction"], default="auto"),
                 **COHORT), errors=(400, 500),
    ),
    "student_comparison_stats": operation(
        "get", "Сравнить студента с институтом, направлением и курсом",
        data(obj(student_info=OBJECT, comparison_context=OBJECT, competencies=array(OBJECT), motivators=array(OBJECT))),
        query=[STUDENT_ID, PERIOD], errors=(400, 404, 500),
    ),
    "ai_analytics_summary": operation(
        "post", "Запросить текстовую сводку аналитики", ok(summary=STRING, context_type=STRING),
        body=obj(context_type=choices(["general", "institution_comparison", "discipline_impact", "vam_trend"], default="general"),
                 filters=obj(institutions=array(ID), directions=array(ID), courses=array(ID), competency=DEFAULT_COMPETENCY, year=YEAR)),
        description="Генерация сводки отключена. Обработчик сообщает о недоступности модели.", errors=(500,),
    ),
}
