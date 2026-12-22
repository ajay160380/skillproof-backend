import hmac
import hashlib
from datetime import timezone as dt_tz
from django.conf import settings
from django.db import migrations
from django.core.exceptions import ImproperlyConfigured


def _inlined_compute_signature(verification_id, user_id, category_id, badge_level, score, issued_at):
    """
    Inlined canonical HMAC-SHA256 signature function for badges.
    Self-contained in this migration so future changes to models.py cannot break migration history.
    """
    key = getattr(settings, 'BADGE_SIGNING_KEY', None)
    if not key:
        if not getattr(settings, 'DEBUG', True):
            raise ImproperlyConfigured(
                "BADGE_SIGNING_KEY environment variable is required in production to sign and verify badges."
            )
        key = settings.SECRET_KEY

    secret = str(key).encode('utf-8')
    if hasattr(issued_at, 'astimezone'):
        utc_dt = issued_at.astimezone(dt_tz.utc)
        issued_str = utc_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    elif hasattr(issued_at, 'isoformat'):
        issued_str = issued_at.isoformat()
    else:
        issued_str = str(issued_at)

    msg = f"{verification_id}|{user_id}|{category_id}|{badge_level}|{score}|{issued_str}".encode('utf-8')
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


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
    that does not have one yet using the inlined signing function.
    """
    Badge = apps.get_model('badges', 'Badge')

    for badge in Badge.objects.filter(signature__isnull=True):
        score_val = badge.score.overall_score if badge.score else 0
        badge.signature = _inlined_compute_signature(
            verification_id=badge.verification_id,
            user_id=badge.user_id,
            category_id=badge.skill_category_id,
            badge_level=badge.badge_level,
            score=score_val,
            issued_at=badge.issued_at
        )
        badge.save(update_fields=['signature'])


class Migration(migrations.Migration):

    dependencies = [
        ('badges', '0003_badge_expires_at_badge_revoked_badge_signature_and_more'),
    ]

    operations = [
        migrations.RunPython(deduplicate_badges, reverse_code=migrations.RunPython.noop),
        migrations.RunPython(backfill_badge_signatures, reverse_code=migrations.RunPython.noop),
    ]

