from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_existing_accounts_become_superadmins"),
    ]

    operations = [
        migrations.AddField(
            model_name="adminuser",
            name="wedding_credits",
            field=models.PositiveIntegerField(
                default=0,
                help_text="Galerii pe care contul le mai poate crea (plată per nuntă).",
            ),
        ),
        migrations.AddField(
            model_name="adminuser",
            name="subscription_until",
            field=models.DateField(
                blank=True,
                null=True,
                help_text="Ultima zi de abonament. Gol = fără abonament.",
            ),
        ),
    ]
