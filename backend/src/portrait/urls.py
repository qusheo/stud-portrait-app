from portrait.endpoints import auth
from portrait.endpoints import science
from django.urls import path
from . import status

from .endpoints import (
    audit,
    dataload,
    datasesh,
    access,
)
from .endpoints.entities import students
from .endpoints.entities import student_interests
from .endpoints.entities import teachers
from .endpoints.generation import ainterp, gendox
from .endpoints.projects import projects
from .endpoints.projects import presets, source_analysis
from .endpoints.projects.recommendations import recommendations
from .endpoints.matchingService import matching
from .endpoints.parsers import curriculum_end
from .endpoints.selectionService import student_selection
from .endpoints.statisticsService import analysis_end, stat, statsresult
from .endpoints.upload import views as upload_views
from .endpoints.openapi import views as openapi_views

api_patterns = [
    path("auth/csrf/", auth.csrf_token, name="auth_csrf"),
    path("auth/login/", auth.login_view, name="auth_login"),
    path("auth/me/", auth.current_user, name="auth_current_user"),
    path("auth/logout/", auth.logout_view, name="auth_logout"),
    path("health/", status.health, name="health"),
    path("user/permissions/", auth.get_user_permissions, name="user_permissions"),

    # AUDIT module
    path('audit/schema/',      audit.get_database_schema,   name='audit_schema'),
    path('audit/table-data/',  audit.get_table_sample_data, name='audit_table_data'),
    path('audit/execute-sql/', audit.execute_raw_sql,       name='audit_sql'),
    path('audit/stats/',       audit.get_database_stats,    name='audit_stats'),

    # DATALOAD module
    path('dataload/import-excel/',                      dataload.import_excel,        name="dataload_import_excel"),
    path('dataload/expected-fields/',                   dataload.get_expected_fields, name='dataload_expected_fields'),
    path('dataload/templates/',                         dataload.get_templates,       name='dataload_templates'),
    path('dataload/template-save/',                     dataload.save_template,       name='dataload_template_save'),
    path('dataload/template-delete/<int:template_id>/', dataload.delete_template,     name='dataload_template_delete'),

    # DATASESH module
    path("datasesh/new/",             datasesh.create_data_session,     name="datasesh_new"),
    path("datasesh/extract-data/",    datasesh.extract_data,           name="datasesh_extract_data"),
    path("datasesh/update-filters/",  datasesh.update_session_filters,  name="datasesh_update_filters"),
    path("datasesh/update-columns/",  datasesh.update_session_columns,  name="datasesh_update_columns"),
    path("datasesh/update-window/",   datasesh.update_session_window,   name="datasesh_update_window"),
    path("datasesh/export-selected/", datasesh.export_selected_results, name="datasesh_export_selected"),
    path("datasesh/group-selected/",  datasesh.group_data,              name="datasesh_group_selected"),
    path("datasesh/count-stats/",     datasesh.stats_with_filters,      name="datasesh_count_stats"),

    # DATANAL module
    path('analyze-student-vam/', analysis_end.analyze_student_vam, name='analyze_student_vam'),
    path('analyze-cohort-lgm/',  analysis_end.analyze_cohort_lgm,  name='analyze_cohort_lgm'),
    path('get-vam-trend-data/',  analysis_end.get_vam_trend_data,  name='get_vam_trend_data'),
    path('get-lgm-growers/',  analysis_end.get_lgm_growers,  name='get_lgm_growers'),
    
    path('get-institutions/', analysis_end.get_institutions, name='get_institutions'),
    path('get-directions/',   analysis_end.get_directions,   name='get_directions'),

    path('analyze-all-disciplines-impact/',     analysis_end.analyze_all_disciplines_impact,     name='analyze_all_disciplines_impact'),
    path('analyze-discipline-impact-advanced/', analysis_end.analyze_discipline_impact_advanced, name='analyze_discipline_impact_advanced'),
    path('get-discipline-heatmap-data/',        analysis_end.get_discipline_heatmap_data,        name='get_discipline_heatmap_data'),
    path('analyze-student-discipline-impact/',  analysis_end.analyze_student_discipline_impact,  name='analyze_student_discipline_impact'),

    path('get-competency-level-flow/',        analysis_end.get_competency_level_flow,        name='get_competency_level_flow'),
    path('get-competency-level-flow-yearly/', analysis_end.get_competency_level_flow_yearly, name='get_competency_level_flow_yearly'),
    path('ai-analytics-summary/',             analysis_end.ai_analytics_summary,             name='ai_analytics_summary'),
    path('get-disciplines/',                  analysis_end.get_disciplines,                  name='get-disciplines'),   
    
    path('education-profiles-comparison/', analysis_end.get_education_profiles_comparison, name='education_profiles_comparison'),
    path('get-boxplot-data/',              analysis_end.get_boxplot_data,                  name='get_boxplot_data'),
    path('student-comparison-stats/',      analysis_end.get_student_comparison_stats,      name='student_comparison_stats'),

    path('analyze-transfers/',          students.analyze_transfers,          name='analyze_transfers'),
    path('analyze-transfer-students/',  students.analyze_transfer_students,  name='analyze_transfer_students'),
    path('student-interests-options/', students.get_interest_options, name='student_interests'),
    path('interests/get_student_interests/', student_interests.get_student_interests, name='get_student_interests'),
    path('interests/update_student_interests/', student_interests.update_student_interests, name='update_student_interests'),
    path('duplicate-accounts/', analysis_end.get_duplicate_accounts, name='duplicate_accounts'),
    path('possible-duplicate-accounts/', analysis_end.get_possible_duplicate_accounts, name='possible-duplicate-accounts/'),

    # STATSRESULT module
    path("courses/",                        statsresult.courses,                        name="courses"),
    path("get-institution-directions/",     statsresult.get_institution_directions,     name="get_institution_directions"),
    path("get-filter-options-with-counts/", statsresult.get_filter_options_with_counts, name="get_filter_options_with_counts"),
    path("centers-by-region/",              statsresult.centers_by_region,              name='centers_by_region'),
    path('students/by-requirements/',       student_selection.get_students_by_requirememnts, name='students_by_requirements'),
    path('motivator-statistics/',           statsresult.get_motivator_statistics,       name='motivator_statistics'),
	path("student-results/",                students.student_results,                   name="student_results"),
	path("student-education/", students.student_education, name="student_education"),
    path('students/list/',                  students.get_students_list,                 name='students_list'),
    path('students/portrait/',              students.get_student_portrait,              name='student_portrait'),
    path('students/byId/',                 students.get_student_by_id,                 name='student_by_id'),

    path('dashboard-stats/',   stat.get_dashboard_stats,   name='dashboard_stats'),
    path('motivation-counts/', stat.get_motivation_counts, name='motivation_counts'),
    path('Filter-options/',       stat.filter_options,           name='filter_options'),
    path('overall-stats/',     stat.overall_stats,         name='overall_stats'),
    path('scores-result/',     stat.get_scores_result,     name='scores_result'),
    path('get-available-years/', stat.get_available_years, name='available_years'),
    path('competency-average-by-years/', stat.get_competency_average_by_years, name='competency_average_by_years'),
    
    path('grades-competency-correlation/', stat.get_grades_competency_correlation, name='grades_competency_correlation'),
    path('competency-trend-by-year/',      stat.get_competency_trend_by_year,      name='competency_trend_by_year'),
    path('top-correlations/', stat.get_top_correlations, name='top_correlations'),
    path('competency-segmentation/', stat.get_competency_segmentation, name='competency_segmentation'),
    # Социальные проекты Добро.рф
    path(
        "projects/",
        projects.get_projects,
        name="dobro_projects",
    ),
    path(
        "projects/recommendations/",
        recommendations.get_project_recommendations,
        name="project_recommendations",
    ),
    path(
        "projects/presets/",
        presets.get_project_presets,
        name="project_presets",
    ),
    path("projects/passports/analyze/", source_analysis.analyze_passport, name="project_passport_analysis"),
    path("projects/free-topic/analyze/", source_analysis.analyze_free_topic, name="project_free_topic_analysis"),
    # teachers
    path('science/statistics/', science.statistics, name='science_statistics'),
    path('teachers/scientific-activity/', teachers.scientific_activity, name='teacher_scientific_activity'),
    path('teachers/get_teachers_table/', teachers.get_teachers_table, name='teachers_table'),
    path('teachers/byId/', teachers.get_teacher_by_id, name='teacher_by_id'),
    path('teachers/me/', teachers.get_my_teacher_profile, name='my_teacher_profile'),

    # matching
    path('matching/get_matching_teachers_by_student/', matching.get_matching_teachers_by_student, name='matching_teachers_by_student'),
    path('matching/get_match_groups/', matching.get_match_groups, name='match_groups'),
    path('matching/get_matching_students/', matching.get_matching_students, name='matching_students'),

    path('parse-curriculum/',          curriculum_end.parse_curriculum_view, name='parse_curriculum'),
    path('parse-curriculum/log/',      curriculum_end.get_parse_log,         name='parse_curriculum_log'),
    path('parse-curriculum/mappings/', curriculum_end.get_saved_mappings,    name='parse_curriculum_mappings'),

    # UPLOAD module
    path('upload/import/', upload_views.import_upload, name='upload_import'),
    path('upload/template/', upload_views.download_template, name='upload_template'),

    # GENDOX module
    path('gendox/generate-resume-docx/', gendox.generate_docx_resume,      name='gendox_generate_resume_docx'),
    path('gendox/student-resume-data/',  gendox.get_student_resume_data,   name='gendox_student_resume_data'),
    path('gendox/geography-report/',     gendox.generate_geography_report, name='gendox_geography_report'),
]

urlpatterns = [
    *api_patterns,
    path("openapi.json", openapi_views.schema, name="openapi_schema"),
    path("swagger/", openapi_views.swagger, name="swagger_ui"),
    path("swagger/assets/<str:filename>", openapi_views.swagger_asset, name="swagger_asset"),
]
