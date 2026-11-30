from io import BytesIO

import openpyxl
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from portrait.models import (
    Academicperformances,
    Institutions,
    Participants,
    Results,
    Studentmapping,
    Teacher,
    User as PortraitUser,
)

from ..base import BaseTestCase


def make_xlsx(sheets):
    workbook = openpyxl.Workbook()
    for index, (name, rows) in enumerate(sheets.items()):
        worksheet = workbook.active if index == 0 else workbook.create_sheet()
        worksheet.title = name
        for row in rows:
            worksheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return SimpleUploadedFile(
        "upload.xlsx",
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def post_upload(client, excel_file, upload_type):
    return client.post(
        reverse("upload_import"),
        data={"file": excel_file, "type": upload_type},
    )


def create_account(account_type="admin", username="uploader"):
    django_user = get_user_model().objects.create_user(
        username=username, password="password"
    )
    PortraitUser.objects.create(
        django_user=django_user, account_type=account_type
    )
    return django_user


class UploadPermissionTests(BaseTestCase):
    def setUp(self):
        self.client = Client()

    def test_anonymous(self):
        response = post_upload(self.client, make_xlsx({"Лист": [["name"]]}), "rsv")
        self.assertEqual(response.status_code, 401)

    def test_student_forbidden(self):
        user = create_account(
            account_type=PortraitUser.AccountType.STUDENT, username="student"
        )
        self.client.force_login(user)
        response = post_upload(self.client, make_xlsx({"Лист": [["name"]]}), "rsv")
        self.assertEqual(response.status_code, 403)

    def test_allowed_roles(self):
        for index, role in enumerate(("admin", "centre", "institution_admin")):
            with self.subTest(role=role):
                user = create_account(
                    account_type=role, username=f"allowed_{index}"
                )
                self.client.force_login(user)
                response = post_upload(
                    self.client, make_xlsx({"Лист": [["name"]]}), "teachers"
                )
                self.assertNotEqual(response.status_code, 403)
                self.assertNotEqual(response.status_code, 401)


class UploadValidationTests(BaseTestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(create_account())

    def test_no_file(self):
        response = self.client.post(reverse("upload_import"), data={"type": "rsv"})
        self.assertEqual(response.status_code, 400)

    def test_unknown_type(self):
        response = post_upload(self.client, make_xlsx({"Лист": [["name"]]}), "weird")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unknown upload type", response.json()["message"])

    def test_wrong_method(self):
        response = self.client.get(reverse("upload_import"))
        self.assertEqual(response.status_code, 405)


class UploadRsvTests(BaseTestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(create_account())

    def make_rsv_file(self):
        return make_xlsx({
            "Связь ФИО и ID": [
                ["RSV ID", "Student Name", "Student Gender"],
                ["RSV-1", "Иванов Иван Иванович", "М"],
            ],
            "Сравнение по компетенциям": [
                [
                    "Center Name", "Inst Name", "Part RSV ID", "RES Year",
                    "RES Course Num", "RES Comp Leadership", "res_comp_planning",
                ],
                ["Центр 1", "ТюмГУ", "RSV-1", "2024/2025", 2, 550, 610],
            ],
            "Мотивационный профиль": [
                ["part_rsv_id", "res_year", "res_mot_purpose"],
                ["RSV-1", "2024/2025", 620],
            ],
        })

    def test_import(self):
        response = post_upload(self.client, self.make_rsv_file(), "rsv")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["mapped"], 1)
        self.assertEqual(payload["participants_created"], 1)

        mapping = Studentmapping.objects.get(mapping_rsv="RSV-1")
        self.assertEqual(mapping.mapping_stud_name, "Иванов Иван Иванович")
        self.assertEqual(mapping.mapping_stud_gender, "1")

        participant = Participants.objects.get(part_rsv_id="RSV-1")
        result = Results.objects.get(res_participant=participant)
        self.assertEqual(result.res_comp_leadership, 550)
        self.assertEqual(result.res_comp_planning, 610)
        self.assertEqual(float(result.res_mot_purpose), 620.0)
        self.assertEqual(result.res_institution.inst_name, "ТюмГУ")
        self.assertEqual(result.res_course, 2)

    def test_missing_sheet_is_skipped(self):
        excel = make_xlsx({
            "Связь ФИО и ID": [
                ["rsv_id", "student_name"],
                ["RSV-9", "Сидоров Сидор"],
            ]
        })
        response = post_upload(self.client, excel, "rsv")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["mapped"], 1)

    def test_wide_single_sheet_format(self):
        from portrait.endpoints.upload.rsv_results import load_rsv_records, parse_rsv_excel

        excel = make_xlsx({
            "Лист1": [
                ["Данные об участнике", "", "", "", "", "", "", "", "", "Уровни проявленности компетенций", "Мотивационный профиль", "Ценностный профиль"],
                [
                    "ID участника проекта", "ID Корпоративный Email", "Вуз", "ЦК",
                    "Пол", "Курс", "Уровень подготовки", "Специальность/направление",
                    "Высокопотенциальный участник", "Лидерство", "Зарплата", "Здоровье",
                ],
                [
                    "555001", "0000000001", "ТюмГУ", "ЦК ТюмГУ",
                    "М", "Первый", "Бакалавриат", "44.04.01 Педагогическое образование",
                    "да", 500, "620,5", "abc",
                ],
            ]
        })
        excel.seek(0)
        parsed = parse_rsv_excel(excel)

        self.assertIn("_wide", parsed)
        stats = load_rsv_records(parsed, {"res_year": "2026/2027"})
        self.assertEqual(stats["created"], 1)
        self.assertEqual(stats["participants_created"], 1)

        participant = Participants.objects.get(part_rsv_id="555001")
        self.assertEqual(participant.part_course_num, 1)
        self.assertEqual(participant.part_uni_id, "0000000001")
        self.assertEqual(participant.part_gender, "1")
        result = Results.objects.get(res_participant=participant)
        self.assertEqual(result.res_year, "2026/2027")
        self.assertEqual(result.res_comp_leadership, 500)
        # запятая как разделитель дробной части
        self.assertEqual(float(result.res_mot_salary), 620.5)
        # некорректное значение → 0
        self.assertEqual(result.res_val_health, 0)
        # пустая ячейка → 0
        self.assertEqual(result.res_comp_planning, 0)
        self.assertEqual(result.res_potential, "1")
        self.assertEqual(result.res_institution.inst_name, "ТюмГУ")
        self.assertEqual(result.res_center.center_name, "ЦК ТюмГУ")

    def test_wide_sheet_with_courses_sheet(self):
        from portrait.endpoints.upload.rsv_results import load_rsv_records, parse_rsv_excel
        from portrait.models import Courseresults

        excel = make_xlsx({
            "РСВ": [
                [
                    "ID участника проекта", "Вуз", "Курс",
                    "Лидерство", "Зарплата", "Здоровье",
                ],
                ["555002", "ТюмГУ", 2, 500, 600, 700],
            ],
            "Образовательные курсы": [
                [
                    "ID участника проекта", "Лидерство:основы",
                    "Трендвотчинг: работа с трендами",
                ],
                ["555002", 1, "0,5"],
            ],
        })
        excel.seek(0)
        parsed = parse_rsv_excel(excel)

        self.assertIn("_wide", parsed)
        self.assertIn("Образовательные курсы", parsed)
        stats = load_rsv_records(parsed, {"res_year": "2026/2027"})
        self.assertEqual(stats["created"], 2)  # результат + курсы

        participant = Participants.objects.get(part_rsv_id="555002")
        courses = Courseresults.objects.get(course_participant=participant)
        self.assertEqual(float(courses.course_leadership), 1.0)
        self.assertEqual(float(courses.course_trendwatching), 0.5)


class UploadGradesTests(BaseTestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(create_account())
        Studentmapping.objects.create(
            mapping_rsv="GR001", mapping_stud_name="Иванов Иван", mapping_stud_gender="1"
        )
        self.participant = Participants.objects.create(part_rsv_id="GR001")

    def test_import(self):
        excel = make_xlsx({
            "Оценки": [
                [
                    "Student Name", "Perf Year", "Perf Discipline",
                    "Perf Main Attestation", "perf_current",
                ],
                ["Иванов Иван", "2024/2025", "Математика", "отл.", 4.7],
                ["Иванов Иван", "2024/2025", "Физика", "4,0", None],
                ["Иванов Иван", "2024/2025", "Информатика", 5, None],
                ["Нет Такого", "2024/2025", "Химия", "5", 5.0],
            ]
        })

        response = post_upload(self.client, excel, "grades")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["created"], 3)
        self.assertEqual(payload["skipped"], 1)

        performance = Academicperformances.objects.get(
            perf_participant=self.participant, perf_discipline="Математика"
        )
        self.assertEqual(performance.perf_main, "отл.")
        self.assertEqual(float(performance.perf_current), 4.7)

        # оценка текстом с запятой и числовой ячейкой → канонический текст
        physics = Academicperformances.objects.get(
            perf_participant=self.participant, perf_discipline="Физика"
        )
        self.assertEqual(physics.perf_main, "хор.")
        informatics = Academicperformances.objects.get(
            perf_participant=self.participant, perf_discipline="Информатика"
        )
        self.assertEqual(informatics.perf_main, "отл.")

    def test_import_russian_headers(self):
        excel = make_xlsx({
            "Оценки": [
                ["ФИО студента", "Учебный год", "Дисциплина", "Основная аттестация"],
                ["Иванов Иван", "2024/2025", "Математика", "хор."],
            ]
        })

        response = post_upload(self.client, excel, "grades")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["created"], 1)
        performance = Academicperformances.objects.get(
            perf_participant=self.participant, perf_discipline="Математика"
        )
        self.assertEqual(performance.perf_main, "хор.")


class UploadTeachersTests(BaseTestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(create_account())

    def test_import(self):
        excel = make_xlsx({
            "Преподаватели": [
                [
                    "Name", "Gender", "Position", "Institution",
                    "Academic Degree", "Disciplines", "Education Type",
                    "Direction", "Qualification", "Experience",
                ],
                [
                    "Иванова Анна Петровна", "Ж", "Доцент", "ТюмГУ",
                    "Кандидат наук", "Математика; Физика",
                    "Высшее образование", "Математика", "Математик", 10,
                ],
                ["Петров Пётр", "М", "Профессор", "ТюмГУ", None, None, None, None, None, None],
            ]
        })

        response = post_upload(self.client, excel, "teachers")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["created"], 2)

        teacher = Teacher.objects.get(name="Иванова Анна Петровна")
        self.assertEqual(teacher.gender, "Ж")
        self.assertEqual(teacher.experience, 10)
        self.assertEqual(teacher.institution.inst_name, "ТюмГУ")
        self.assertEqual(
            [row.name for row in teacher.discipline_rows.all()],
            ["Математика", "Физика"],
        )
        education = teacher.educations.get()
        self.assertEqual(education.education_type, "Высшее образование")
        self.assertEqual(education.direction, "Математика")
        self.assertEqual(education.qualification, "Математик")

    def test_import_russian_headers(self):
        excel = make_xlsx({
            "Преподаватели": [
                ["ФИО", "Пол", "Вуз", "Должность", "Дисциплины"],
                ["Сидорова Мария", "Ж", "ТюмГУ", "Доцент", "Химия; Биология"],
            ]
        })

        response = post_upload(self.client, excel, "teachers")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["created"], 1)
        teacher = Teacher.objects.get(name="Сидорова Мария")
        self.assertEqual(teacher.gender, "Ж")
        self.assertEqual(teacher.position, "Доцент")
        self.assertEqual(teacher.institution.inst_name, "ТюмГУ")
        self.assertEqual(
            [row.name for row in teacher.discipline_rows.all()],
            ["Химия", "Биология"],
        )

    def test_skips_rows_without_institution(self):
        excel = make_xlsx({
            "Преподаватели": [
                ["name", "institution"],
                ["Без Вуза", None],
            ]
        })

        response = post_upload(self.client, excel, "teachers")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["skipped"], 1)
        self.assertFalse(
            Teacher.objects.filter(name="Без Вуза").exists()
        )


class UploadTemplateTests(BaseTestCase):
    def setUp(self):
        self.client = Client()

    def test_anonymous(self):
        response = self.client.get(reverse("upload_template"), {"type": "rsv"})
        self.assertEqual(response.status_code, 401)

    def test_student_forbidden(self):
        user = create_account(
            account_type=PortraitUser.AccountType.STUDENT, username="tpl_student"
        )
        self.client.force_login(user)
        response = self.client.get(reverse("upload_template"), {"type": "rsv"})
        self.assertEqual(response.status_code, 403)

    def read_headers(self, response):
        workbook = openpyxl.load_workbook(BytesIO(response.content))
        worksheet = workbook.active
        return [list(row) for row in worksheet.iter_rows(values_only=True)]

    def test_rsv_template(self):
        self.client.force_login(create_account(username="tpl_rsv"))
        response = self.client.get(reverse("upload_template"), {"type": "rsv"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"PK"))
        self.assertIn("template_rsv.xlsx", response["Content-Disposition"])

        workbook = openpyxl.load_workbook(BytesIO(response.content))
        self.assertIn("Образовательные курсы", workbook.sheetnames)

        rows = self.read_headers(response)
        self.assertEqual(rows[0][0], "Данные об участнике")
        headers = rows[1]
        self.assertIn("ID участника проекта", headers)
        self.assertIn("Вуз", headers)
        self.assertIn("ЦК", headers)
        self.assertIn("Пол", headers)
        self.assertIn("Высокопотенциальный участник", headers)
        self.assertNotIn("Подразделение", headers)
        # названия показателей — как на фронте (constants)
        self.assertIn("Лидерство", headers)
        self.assertIn("Зарплата", headers)
        self.assertIn("Здоровье", headers)
        self.assertIn("Соблюдение правил", headers)

        courses = workbook["Образовательные курсы"]
        course_headers = [cell.value for cell in courses[1]]
        self.assertEqual(course_headers[0], "ID участника проекта")
        self.assertIn("Лидерство:основы", course_headers)
        self.assertIn("Трендвотчинг: работа с трендами", course_headers)

    def test_grades_template(self):
        self.client.force_login(create_account(username="tpl_grades"))
        response = self.client.get(reverse("upload_template"), {"type": "grades"})
        self.assertEqual(response.status_code, 200)
        rows = self.read_headers(response)
        self.assertIn("ФИО студента", rows[0])
        self.assertIn("Основная аттестация", rows[0])
        self.assertIn("Итоговая оценка", rows[0])
        self.assertNotIn("student_name", rows[0])

    def test_teachers_template(self):
        self.client.force_login(create_account(username="tpl_teachers"))
        response = self.client.get(reverse("upload_template"), {"type": "teachers"})
        self.assertEqual(response.status_code, 200)
        rows = self.read_headers(response)
        self.assertIn("ФИО", rows[0])
        self.assertIn("Вуз", rows[0])
        self.assertIn("Дисциплины", rows[0])
        self.assertNotIn("name", rows[0])

    def test_unknown_type(self):
        self.client.force_login(create_account(username="tpl_unknown"))
        response = self.client.get(reverse("upload_template"), {"type": "weird"})
        self.assertEqual(response.status_code, 400)

    def test_wrong_method(self):
        self.client.force_login(create_account(username="tpl_method"))
        response = self.client.post(reverse("upload_template"), {"type": "rsv"})
        self.assertEqual(response.status_code, 405)
