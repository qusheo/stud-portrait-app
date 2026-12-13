from django.db import models
from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.utils import timezone

class Academicperformances(models.Model):
    perf_id = models.AutoField(primary_key=True)
    perf_participant = models.ForeignKey(
        'Participants', models.DO_NOTHING, db_column='perf_part_id'
    )
    perf_year = models.CharField(max_length=9)
    perf_discipline = models.CharField(max_length=200)
    perf_current = models.DecimalField(
        max_digits=5, decimal_places=2, blank=True, null=True,
        db_column='perf_current_avg'
    )
    perf_digital = models.DecimalField(
        max_digits=5, decimal_places=2, blank=True, null=True,
        db_column='perf_digital_culture'
    )
    perf_main = models.CharField(
        max_length=16, blank=True, null=True, db_column='perf_main_attestation'
    )
    perf_first_retake = models.CharField(max_length=16, blank=True, null=True)
    perf_second_retake = models.CharField(max_length=16, blank=True, null=True)
    perf_grade_retake = models.CharField(
        max_length=16, blank=True, null=True, db_column='perf_high_grade_retake'
    )
    perf_final = models.CharField(
        max_length=16, blank=True, null=True, db_column='perf_final_grade'
    )

    class Meta:
        managed = False
        db_table = 'academicperformance'
        unique_together = (('perf_participant', 'perf_year', 'perf_discipline'),)

class Competencecenters(models.Model):
    center_id = models.AutoField(primary_key=True)
    center_name = models.TextField()

    class Meta:
        managed = False
        db_table = 'competencecenters'


class Courseresults(models.Model):
    course_id = models.AutoField(primary_key=True)
    course_participant = models.ForeignKey('Participants', models.DO_NOTHING, db_column='course_participant')
    course_an_dec = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_client_focus = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_communication = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_leadership = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_result_orientation = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_planning_org = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_rules_culture = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_self_dev = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_collaboration = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_stress_resistance = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_emotions_communication = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_negotiations = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_digital_comm = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_effective_learning = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_entrepreneurship = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_creativity_tech = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_trendwatching = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_conflict_management = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_career_management = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_burnout = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_cross_cultural_comm = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    course_mentoring = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'courseresults'


class Datauploadtemplate(models.Model):
    template_id = models.AutoField(primary_key=True)
    template_name = models.CharField(unique=True, max_length=256)
    template_description = models.TextField(blank=True, null=True)
    template_config = models.JSONField()  # This field type is a guess. // Switched to JSONField manually
    template_created_at = models.DateTimeField(blank=True, null=True)
    template_updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'datauploadtemplate'


class Educationdisciplines(models.Model):
    edu_disc_id = models.AutoField(primary_key=True)
    edu_disc_name = models.CharField(max_length=1024)

    class Meta:
        managed = False
        db_table = 'educationdisciplines'


class Educationforms(models.Model):
    edu_form_id = models.AutoField(primary_key=True)
    edu_form_name = models.CharField(max_length=64)

    class Meta:
        managed = False
        db_table = 'educationforms'


class Educationlevels(models.Model):
    edu_level_id = models.AutoField(primary_key=True)
    edu_level_name = models.CharField(max_length=512)

    class Meta:
        managed = False
        db_table = 'educationlevels'


class Educationspecialties(models.Model):
    edu_spec_id = models.AutoField(primary_key=True)
    edu_spec_name = models.CharField(max_length=1024)

    class Meta:
        managed = False
        db_table = 'educationspecialties'


class Institutions(models.Model):
    inst_id = models.AutoField(primary_key=True)
    inst_name = models.TextField()

    class Meta:
        managed = False
        db_table = 'institutions'


class Participants(models.Model):
    part_id = models.AutoField(primary_key=True)
    part_rsv_id = models.CharField(unique=True, max_length=512)
    part_uni_id = models.CharField(max_length=512, blank=True, null=True)
    part_course_num = models.IntegerField(blank=True, null=True)
    part_gender = models.CharField(max_length=16, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'participants'

class ParticipantsWithNames(models.Model):
    part_id = models.AutoField(primary_key=True)
    part_rsv_id = models.CharField(max_length=512, unique=True)
    student_name = models.CharField(max_length=512)
    part_gender = models.CharField(max_length=16, blank=True, null=True)
    part_institution = models.ForeignKey('Institutions', models.DO_NOTHING, db_column='part_institution', blank=True, null=True)
    part_spec = models.ForeignKey('Specialties', models.DO_NOTHING, db_column='part_spec', blank=True, null=True)
    part_edu_level = models.ForeignKey('Educationlevels', models.DO_NOTHING, db_column='part_edu_level', blank=True, null=True)
    part_form = models.ForeignKey('Studyforms', models.DO_NOTHING, db_column='part_form', blank=True, null=True)
    part_course_num = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'participants_with_names'

class Studentmapping(models.Model):
    mapping_id = models.AutoField(primary_key=True)
    mapping_rsv = models.CharField(max_length=512, unique=True, db_column='rsv_id')
    mapping_stud_name = models.CharField(max_length=512, db_column='student_name')
    mapping_stud_gender = models.CharField(
        max_length=16, blank=True, null=True, db_column='student_gender'
    )
    mapping_created_at = models.DateTimeField(
        blank=True, null=True, db_column='created_at'
    )

    class Meta:
        managed = False
        db_table = 'studentmapping'


class Results(models.Model):
    res_id = models.AutoField(primary_key=True)
    res_participant = models.ForeignKey(Participants, models.DO_NOTHING, db_column='res_participant')
    res_center = models.ForeignKey(Competencecenters, models.DO_NOTHING, db_column='res_center', blank=True, null=True)
    res_institution = models.ForeignKey(Institutions, models.DO_NOTHING, db_column='res_institution', blank=True, null=True)
    res_edu_level = models.ForeignKey(Educationlevels, models.DO_NOTHING, db_column='res_edu_level', blank=True, null=True)
    res_edu_form = models.ForeignKey('Studyforms', models.DO_NOTHING, db_column='res_form', blank=True, null=True)
    res_edu_specialty = models.ForeignKey('Specialties', models.DO_NOTHING, db_column='res_edu_specialty', blank=True, null=True)
    res_course = models.IntegerField(blank=True, null=True)
    res_year = models.CharField(max_length=16)
    res_potential = models.TextField(blank=True, null=True, db_column='res_high_potential')
    res_report = models.TextField(blank=True, null=True, db_column='res_summary_report')
    res_comp_info_analysis = models.IntegerField(blank=True, null=True)
    res_comp_planning = models.IntegerField(blank=True, null=True)
    res_comp_result_orientation = models.IntegerField(blank=True, null=True)
    res_comp_stress_resistance = models.IntegerField(blank=True, null=True)
    res_comp_partnership = models.IntegerField(blank=True, null=True)
    res_comp_rules_compliance = models.IntegerField(blank=True, null=True)
    res_comp_self_development = models.IntegerField(blank=True, null=True)
    res_comp_leadership = models.IntegerField(blank=True, null=True)
    res_comp_emotional_intel = models.IntegerField(blank=True, null=True)
    res_comp_client_focus = models.IntegerField(blank=True, null=True)
    res_comp_communication = models.IntegerField(blank=True, null=True)
    res_comp_passive_vocab = models.IntegerField(blank=True, null=True)
    res_mot_autonomy = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_altruism = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_challenge = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_salary = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_career = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_creativity = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_relationships = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_recognition = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_affiliation = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_self_development = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_purpose = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_cooperation = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_stability = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_tradition = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_management = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_mot_work_conditions = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    res_val_honesty_justice = models.IntegerField(blank=True, null=True)
    res_val_humanism = models.IntegerField(blank=True, null=True)
    res_val_patriotism = models.IntegerField(blank=True, null=True)
    res_val_family = models.IntegerField(blank=True, null=True)
    res_val_health = models.IntegerField(blank=True, null=True)
    res_val_environment = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'results'
        unique_together = (('res_participant', 'res_year', 'res_course'),)


class Specialties(models.Model):
    spec_id = models.AutoField(primary_key=True)
    spec_name = models.CharField(max_length=512)

    class Meta:
        managed = False
        db_table = 'specialties'

class Teacher(models.Model):
    id = models.AutoField(primary_key=True)
    source_row = models.IntegerField(blank=True, null=True)
    name = models.CharField(max_length=512)
    gender = models.CharField(max_length=16, blank=True, null=True)
    position = models.CharField(max_length=512, blank=True, null=True)
    institution = models.ForeignKey(Institutions, on_delete=models.PROTECT, db_column='institution_id', related_name='teachers')
    academic_degree = models.CharField(max_length=256, blank=True, null=True)
    academic_title = models.CharField(max_length=256, blank=True, null=True)
    experience = models.IntegerField(blank=True, null=True)
    professional_development = models.JSONField(default=list, blank=True)
    professional_retraining = models.JSONField(default=list, blank=True)
    source_url = models.TextField(default='')
    parsed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'teacher'

    def __str__(self):
        return self.name


class TeacherEducation(models.Model):
    id = models.BigAutoField(primary_key=True)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='educations')
    education_type = models.CharField(max_length=512)
    direction = models.TextField(blank=True)
    qualification = models.TextField(blank=True)

    class Meta:
        db_table = 'teacher_education'
        constraints = [models.UniqueConstraint(fields=['teacher', 'education_type', 'direction', 'qualification'], name='unique_teacher_education')]


class TeacherDiscipline(models.Model):
    id = models.BigAutoField(primary_key=True)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='discipline_rows')
    name = models.TextField()

    class Meta:
        db_table = 'teacher_discipline'
        constraints = [models.UniqueConstraint(fields=['teacher', 'name'], name='unique_teacher_discipline')]

class Studyforms(models.Model):
    form_id = models.AutoField(primary_key=True)
    form_name = models.CharField(max_length=256)

    class Meta:
        managed = False
        db_table = 'studyforms'

class StudentsAmount(models.Model):
    id = models.AutoField(primary_key=True)

    institution = models.ForeignKey(
        "Institutions",
        on_delete=models.CASCADE,
        db_column="inst_id",
        related_name="student_amounts",
    )

    year = models.IntegerField()
    amount_of_students = models.IntegerField()

    class Meta:
        managed = False
        db_table = "students_amounts"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "year"],
                name="unique_institution_year",
            )
        ]

class DisciplineCompetencyMapping(models.Model):
    disc_name = models.CharField(
        max_length=1024,
        unique=True,
        db_index=True,
        verbose_name="Название дисциплины",
    )
    # ['res_comp_leadership', 'res_comp_planning', …]
    rsv_competencies = models.JSONField(
        default=list,
        verbose_name="РСВ-компетенции (res_comp_*)",
    )
    # ['УК-1', 'УК-3', 'ОПК-2', …]
    standard_competencies = models.JSONField(
        default=list,
        verbose_name="Стандартные компетенции ФГОС",
    )
    semester = models.IntegerField(
        null=True,
        blank=True,
        verbose_name="Семестр",
    )
    parsed_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Дата последнего парсинга",
    )
 
    class Meta:
        managed = False
        db_table = "disciplinecompetencymapping"
        verbose_name = "Маппинг дисциплин → компетенции"
        verbose_name_plural = "Маппинг дисциплин → компетенции"
 
    def __str__(self) -> str:
        return f"{self.disc_name} → {self.rsv_competencies}"


class User(models.Model):
    class AccountType(models.TextChoices):
        ADMIN = "admin", "Администратор"
        CENTRE = "centre", "Центр"
        INSTITUTION_ADMIN = "institution_admin", "Администратор учреждения"
        TEACHER = "teacher", "Преподаватель"
        STUDENT = "student", "Студент"

    django_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="portrait_account",
    )
    account_type = models.CharField(
        max_length=32,
        choices=AccountType.choices,
        default=AccountType.ADMIN,
    )
    participant = models.OneToOneField(
        "Participants",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="portrait_account",
        db_column="participant_id",
    )
    teacher = models.OneToOneField(
        "Teacher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="portrait_account",
        db_column="teacher_id",
    )
    
    class Meta:
        db_table = "portrait_user"

    def __str__(self):
        return self.django_user.get_username()
 
 
class CurriculumParseLog(models.Model):
    STATUS_RUNNING = "running"
    STATUS_SUCCESS = "success"
    STATUS_ERROR   = "error"
    STATUS_CHOICES = [
        (STATUS_RUNNING, "Выполняется"),
        (STATUS_SUCCESS, "Успешно"),
        (STATUS_ERROR,   "Ошибка"),
    ]
 
    started_at         = models.DateTimeField(auto_now_add=True)
    finished_at        = models.DateTimeField(null=True, blank=True)
    status             = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_RUNNING)
    disciplines_found  = models.IntegerField(default=0)
    disciplines_saved  = models.IntegerField(default=0)
    source_url         = models.URLField(max_length=512, blank=True)
    error_message      = models.TextField(blank=True)
 
    class Meta:
        managed = False
        db_table = "curriculumparselog"
        ordering = ["-started_at"]
        verbose_name = "Лог парсинга учебного плана"
        verbose_name_plural = "Логи парсинга учебного плана"
 
    def __str__(self) -> str:
        return f"[{self.status}] {self.started_at:%Y-%m-%d %H:%M}"


class ServiceLearningProject(models.Model):
    """Социальный проект из каталога Добро.рф."""

    id = models.BigIntegerField(primary_key=True)

    title = models.TextField()
    description = models.TextField(blank=True, null=True)
    organization = models.TextField(blank=True, null=True)

    published_at = models.DateField(blank=True, null=True)
    period_start = models.DateField(blank=True, null=True)
    period_end = models.DateField(blank=True, null=True)

    target_audience = models.TextField(blank=True, null=True)
    desired_product = models.TextField(blank=True, null=True)

    categories = ArrayField(
        models.TextField(),
        default=list,
        blank=True,
    )

    url = models.TextField(unique=True)

    source = models.TextField(
        default="https://sl.dobro.ru/catalog"
    )

    first_imported_at = models.DateTimeField(
        default=timezone.now
    )

    last_imported_at = models.DateTimeField(
        default=timezone.now
    )

    class Meta:
        db_table = "service_learning_projects"

    def __str__(self):
        return self.title
'''
class ProjectPassport(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        ACTIVE = "active", "В работе"
        COMPLETED = "completed", "Завершён"
        CANCELLED = "cancelled", "Отменён"

    project = models.ForeignKey(
        ServiceLearningProject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passports",
    )

    # Снимок исходных данных Добро.рф
    dobro_project_id = models.BigIntegerField(db_index=True)
    title = models.TextField()
    source_url = models.TextField(blank=True)

    # Учебный контекст
    academic_year = models.CharField(max_length=9)
    academic_group = models.CharField(
        max_length=100,
        blank=True,
    )

    # Содержание паспорта
    goal = models.TextField(blank=True)
    tasks = models.JSONField(default=list, blank=True)
    expected_result = models.TextField(blank=True)

    # Выполнение
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    started_at = models.DateField(null=True, blank=True)
    completed_at = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["academic_year", "status"]),
        ]

class ProjectParticipant(models.Model):
    class Role(models.TextChoices):
        LEADER = "leader", "Руководитель команды"
        MEMBER = "member", "Участник"

    class Status(models.TextChoices):
        ACTIVE = "active", "Участвует"
        COMPLETED = "completed", "Завершил участие"
        LEFT = "left", "Выбыл"

    passport = models.ForeignKey(
        ProjectPassport,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    teacher = models.ForeignKey(
        "Teacher",
        on_delete=models.PROTECT,
        related_name="discipline_teacher", 
    )

    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="project_participations",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    joined_at = models.DateTimeField(
        default=timezone.now,
    )

    left_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    contribution = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["passport", "student"],
                name="unique_project_passport_student",
            ),
        ]
'''
