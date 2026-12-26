"""Torna o numero da OS obrigatorio, unico e preenchido pelo banco."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('services', '0004_serviceorder_number')]

    operations = [
        migrations.AlterField(
            model_name='serviceorder',
            name='number',
            field=models.PositiveIntegerField(
                unique=True,
                editable=False,
                db_default=models.Func(
                    models.Value('services_serviceorder_number_seq'), function='nextval'
                ),
                verbose_name='Número',
            ),
        ),
    ]
