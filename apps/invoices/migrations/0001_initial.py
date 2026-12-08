import uuid

import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='Invoice',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('title', models.CharField(default='My Invoice', max_length=255)),
                ('original_filename', models.CharField(max_length=255)),
                ('file_url', models.TextField()),
                ('file_key', models.CharField(max_length=500)),
                ('file_size', models.PositiveBigIntegerField()),
                ('uploaded_by', models.CharField(max_length=100)),
                ('phone_number', models.CharField(db_index=True, max_length=20)),
                ('uploaded_at', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'db_table': 'invoice_master',
                'ordering': ['-uploaded_at'],
            },
        ),
    ]
