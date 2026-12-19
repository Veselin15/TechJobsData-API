import secrets

from django.db import migrations, models


def fill_tokens(apps, schema_editor):
    JobAlert = apps.get_model('core', 'JobAlert')
    for alert in JobAlert.objects.filter(token__isnull=True):
        alert.token = secrets.token_urlsafe(32)
        alert.save(update_fields=['token'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.AddField(model_name='jobalert', name='remote_only', field=models.BooleanField(default=False)),
        migrations.AddField(model_name='jobalert', name='frequency', field=models.CharField(choices=[('daily', 'Daily'), ('weekly', 'Weekly')], default='daily', max_length=10)),
        migrations.AddField(model_name='jobalert', name='token', field=models.CharField(blank=True, max_length=64, null=True, unique=True)),
        migrations.AddField(model_name='jobalert', name='confirmed', field=models.BooleanField(default=False)),
        migrations.RunPython(fill_tokens, migrations.RunPython.noop),
    ]
