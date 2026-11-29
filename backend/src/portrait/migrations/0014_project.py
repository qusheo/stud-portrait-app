
from django.db import migrations, models
from django.contrib.postgres.fields import ArrayField
import django.utils.timezone


class Migration(migrations.Migration):

    replaces = [("portrait", "0014_service_learning_project")]

    dependencies = [
        ("portrait", "0013_normalize_teachers"),
    ]

    operations = [
        migrations.CreateModel(
            name="ServiceLearningProject",
            fields=[
                (
                    "id",
                    models.BigIntegerField(
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("title", models.TextField()),
                (
                    "description",
                    models.TextField(blank=True, null=True),
                ),
                (
                    "organization",
                    models.TextField(blank=True, null=True),
                ),
                (
                    "published_at",
                    models.DateField(blank=True, null=True),
                ),
                (
                    "period_start",
                    models.DateField(blank=True, null=True),
                ),
                (
                    "period_end",
                    models.DateField(blank=True, null=True),
                ),
                (
                    "target_audience",
                    models.TextField(blank=True, null=True),
                ),
                (
                    "desired_product",
                    models.TextField(blank=True, null=True),
                ),
                (
                    "categories",
                    ArrayField(
                        base_field=models.TextField(),
                        default=list,
                        blank=True,
                        size=None,
                    ),
                ),
                ("url", models.TextField(unique=True)),
                (
                    "source",
                    models.TextField(
                        default="https://sl.dobro.ru/catalog"
                    ),
                ),
                (
                    "first_imported_at",
                    models.DateTimeField(
                        default=django.utils.timezone.now
                    ),
                ),
                (
                    "last_imported_at",
                    models.DateTimeField(
                        default=django.utils.timezone.now
                    ),
                ),
            ],
            options={
                "db_table": "service_learning_projects",
            },
        ),
    ]
