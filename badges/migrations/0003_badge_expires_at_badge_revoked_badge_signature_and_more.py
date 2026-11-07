import hmac
import hashlib
from datetime import timezone as dt_tz
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


def deduplicate_badges(apps, schema_editor):
    """
    Idempotent deduplication: keeps the badge with the highest score (and latest issue date)
    for each (user, skill_category) pair, deleting any duplicate badges.
    Works on empty databases and databases with duplicates.
    """
    Badge = apps.get_model('badges', 'Badge')
    from django.db.models import Count

    duplicates = (
        Badge.objects.values('user_id', 'skill_category_id')
        .annotate(c=Count('id'))
        .filter(c__gt=1)
    )

    for dup in duplicates:
        badges = list(
            Badge.objects.filter(
                user_id=dup['user_id'],
                skill_category_id=dup['skill_category_id']
            ).order_by('-score__overall_score', '-issued_at', '-id')
        )
        # Keep the first (highest score / newest), delete the remainder
        for b in badges[1:]:
            b.delete()


def backfill_badge_signatures(apps, schema_editor):
    """
    Computes and saves HMAC-SHA256 signature for any existing badge
    that does not have one yet.
    """
    Badge = apps.get_model('badges', 'Badge')
    key = getattr(settings, 'BADGE_SIGNING_KEY', None) or settings.SECRET_KEY
    secret = str(key).encode('utf-8')

    for badge in Badge.objects.filter(signature__isnull=True):
        score_val = badge.score.overall_score if badge.score else 0
        issued_at = badge.issued_at
        if hasattr(issued_at, 'astimezone'):
            utc_dt = issued_at.astimezone(dt_tz.utc)
            issued_str = utc_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        elif hasattr(issued_at, 'isoformat'):
            issued_str = issued_at.isoformat()
        else:
            issued_str = str(issued_at)

        msg = f"{badge.verification_id}|{badge.user_id}|{badge.skill_category_id}|{badge.badge_level}|{score_val}|{issued_str}".encode('utf-8')
        badge.signature = hmac.new(secret, msg, hashlib.sha256).hexdigest()
        badge.save(update_fields=['signature'])


class Migration(migrations.Migration):

    dependencies = [
        ('assessments', '0007_testattempt_failure_reason'),
        ('badges', '0002_userstats'),
        ('skills', '0004_skilltest_cooldown_days_skilltest_max_attempts'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='badge',
            name='expires_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='badge',
            name='revoked',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='badge',
            name='signature',
            field=models.CharField(blank=True, max_length=128, null=True),
        ),
        migrations.AlterField(
            model_name='badge',
            name='issued_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        # 1. Deduplicate existing badges before adding unique constraint
        migrations.RunPython(deduplicate_badges, reverse_code=migrations.RunPython.noop),
        # 2. Add UniqueConstraint
        migrations.AddConstraint(
            model_name='badge',
            constraint=models.UniqueConstraint(fields=('user', 'skill_category'), name='unique_user_skill_badge'),
        ),
        # 3. Backfill signatures
        migrations.RunPython(backfill_badge_signatures, reverse_code=migrations.RunPython.noop),
    ]
