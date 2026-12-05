from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_grandfather_photographer_credits"),
    ]

    operations = [
        migrations.AddField(
            model_name="adminuser",
            name="theme",
            field=models.CharField(
                choices=[("light", "Deschisă"), ("dark", "Închisă")],
                default="light",
                max_length=5,
            ),
        ),
    ]
