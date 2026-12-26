"""Numero sequencial da OS, gerado por uma sequence do Postgres.

As OS antigas recebem numero pela ordem de abertura. A sequence continua do ultimo.
"""

from django.db import migrations, models

SEQUENCE = 'services_serviceorder_number_seq'


def number_existing_orders(apps, schema_editor):
    schema_editor.execute(
        """
        UPDATE services_serviceorder AS target
        SET number = ranked.position
        FROM (
            SELECT id, ROW_NUMBER() OVER (ORDER BY created_at, id) AS position
            FROM services_serviceorder
        ) AS ranked
        WHERE ranked.id = target.id
        """
    )
    schema_editor.execute(
        f"SELECT setval('{SEQUENCE}', (SELECT COALESCE(MAX(number), 0) + 1 "
        'FROM services_serviceorder), false)'
    )


class Migration(migrations.Migration):
    # A numeracao (DML) e a constraint (DDL) precisam de transacoes separadas no Postgres:
    # por isso a constraint fica na migration seguinte.
    dependencies = [('services', '0003_non_negative_prices')]

    operations = [
        migrations.RunSQL(
            f'CREATE SEQUENCE {SEQUENCE}', reverse_sql=f'DROP SEQUENCE IF EXISTS {SEQUENCE}'
        ),
        migrations.AddField(
            model_name='serviceorder',
            name='number',
            field=models.PositiveIntegerField(null=True, editable=False, verbose_name='Número'),
        ),
        migrations.RunPython(number_existing_orders, migrations.RunPython.noop),
    ]
