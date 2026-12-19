from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0007_search_vector'),
    ]

    operations = [
        migrations.AddField(
            model_name='job',
            name='language',
            field=models.CharField(blank=True, db_index=True, default='', max_length=5),
        ),
        migrations.AddField(
            model_name='job',
            name='experience_years',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='job',
            name='visa_sponsorship',
            field=models.BooleanField(db_index=True, default=False),
        ),
        # Database-level defaults too, so code still running from before this
        # migration (scrapers mid-run during a deploy) can keep inserting rows
        migrations.RunSQL(
            "ALTER TABLE jobs_job ALTER COLUMN language SET DEFAULT '';"
            "ALTER TABLE jobs_job ALTER COLUMN visa_sponsorship SET DEFAULT false;",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
