import uuid

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TestCase

from ..models import (
    Academicperformances,
    Competencecenters,
    Courseresults,
    CurriculumParseLog,
    Datauploadtemplate,
    DisciplineCompetencyMapping,
    Educationdisciplines,
    Educationforms,
    Educationlevels,
    Educationspecialties,
    Institutions,
    Participants,
    ParticipantsWithNames,
    Results,
    Specialties,
    Studentmapping,
    StudentsAmount,
    Studyforms,
    User as PortraitUser,
)


def create_test_tables():
    existing_tables = set(connection.introspection.table_names())
    test_models = (
        Competencecenters,
        Institutions,
        Educationlevels,
        Educationforms,
        Educationspecialties,
        Specialties,
        Studyforms,
        Educationdisciplines,
        Participants,
        Studentmapping,
        ParticipantsWithNames,
        Results,
        Courseresults,
        Academicperformances,
        Datauploadtemplate,
        StudentsAmount,
        DisciplineCompetencyMapping,
        CurriculumParseLog,
    )

    with connection.schema_editor() as schema_editor:
        for model in test_models:
            if model._meta.db_table not in existing_tables:
                schema_editor.create_model(model)


class BaseTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        create_test_tables()


def create_account(account_type="admin", participant=None):
    django_user = get_user_model().objects.create_user(
        username=f"test_{uuid.uuid4().hex[:8]}", password="password"
    )
    PortraitUser.objects.create(
        django_user=django_user,
        account_type=account_type,
        participant=participant,
    )
    return django_user


def authorized_client(account_type="admin", participant=None) -> Client:
    client = Client()
    client.force_login(create_account(account_type, participant))
    return client
