from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('badges', '0004_deduplicate_and_backfill_badges'),
    ]

    operations = [
        migrations.AddConstraint(
            model_name='badge',
            constraint=models.UniqueConstraint(fields=('user', 'skill_category'), name='unique_user_skill_badge'),
        ),
    ]

