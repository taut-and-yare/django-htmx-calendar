from django.db import migrations

OLD_APP = "calendrier"
NEW_APP = "htmx_calendar"

TABLES = [
    "boundoccurence",
    "calendar",
    "event",
    "eventcategory",
    "eventincalendar",
    "eventincalendarcategory",
    "eventoccurrenceoverride",
    "recurrence",
]


def _rename_tables_forward(apps, schema_editor):
    existing = schema_editor.connection.introspection.table_names()
    for model in TABLES:
        old = f"{OLD_APP}_{model}"
        new = f"{NEW_APP}_{model}"
        if old in existing:
            schema_editor.execute(f"ALTER TABLE {old} RENAME TO {new}")


def _rename_tables_backward(apps, schema_editor):
    existing = schema_editor.connection.introspection.table_names()
    for model in TABLES:
        old = f"{OLD_APP}_{model}"
        new = f"{NEW_APP}_{model}"
        if new in existing:
            schema_editor.execute(f"ALTER TABLE {new} RENAME TO {old}")


class Migration(migrations.Migration):

    dependencies = [
        ("htmx_calendar", "0009_add_calendar_plugin_model"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(
                    code=_rename_tables_forward,
                    reverse_code=_rename_tables_backward,
                ),
            ],
            state_operations=[
                migrations.AlterModelTable("boundoccurence", None),
                migrations.AlterModelTable("calendar", None),
                migrations.AlterModelTable("event", None),
                migrations.AlterModelTable("eventcategory", None),
                migrations.AlterModelTable("eventincalendar", None),
                migrations.AlterModelTable("eventincalendarcategory", None),
                migrations.AlterModelTable("eventoccurrenceoverride", None),
                migrations.AlterModelTable("recurrence", None),
            ],
        ),
        migrations.RunSQL(
            sql="UPDATE django_content_type SET app_label='htmx_calendar' WHERE app_label='calendrier'",
            reverse_sql="UPDATE django_content_type SET app_label='calendrier' WHERE app_label='htmx_calendar'",
        ),
    ]
