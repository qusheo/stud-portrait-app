from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("portrait", "0013_normalize_teachers"),
    ]

    operations = [
        migrations.RunSQL(
            sql='ALTER TABLE "participants" ADD COLUMN IF NOT EXISTS "part_uni_id" varchar(512)',
            reverse_sql='ALTER TABLE "participants" DROP COLUMN IF EXISTS "part_uni_id"',
        ),
    ]
