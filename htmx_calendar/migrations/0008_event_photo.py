# Generated manually for adding photo field to Event

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('htmx_calendar', '0007_add_show_time_to_event'),
    ]

    operations = [
        migrations.AddField(
            model_name='event',
            name='photo',
            field=models.ImageField(blank=True, upload_to='events/'),
        ),
    ]
