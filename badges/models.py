import uuid
import hmac
import hashlib
from datetime import timezone as dt_tz
from django.db import models
from django.conf import settings
from django.utils import timezone
from skills.models import SkillCategory
from assessments.models import SkillScore


def compute_canonical_signature(verification_id, user_id, skill_id, badge_level, score_val, issued_at, key=None) -> str:
    """
    Computes an HMAC-SHA256 signature over a canonicalized credential payload.
    Timestamp is strictly formatted in UTC as %Y-%m-%dT%H:%M:%SZ.
    Uses dedicated BADGE_SIGNING_KEY (or fallback in DEBUG).
    """
    if key is None:
        key = getattr(settings, 'BADGE_SIGNING_KEY', None) or settings.SECRET_KEY
    secret = str(key).encode('utf-8')

    if hasattr(issued_at, 'astimezone'):
        utc_dt = issued_at.astimezone(dt_tz.utc)
        issued_str = utc_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    elif hasattr(issued_at, 'isoformat'):
        issued_str = issued_at.isoformat()
    else:
        issued_str = str(issued_at)

    msg = f"{verification_id}|{user_id}|{skill_id}|{badge_level}|{score_val}|{issued_str}".encode('utf-8')
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


class Badge(models.Model):
    LEVEL_CHOICES = (
        ('bronze', 'Bronze'),
        ('silver', 'Silver'),
        ('gold', 'Gold'),
        ('platinum', 'Platinum'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='badges')
    skill_category = models.ForeignKey(SkillCategory, on_delete=models.CASCADE, related_name='badges')
    score = models.ForeignKey(SkillScore, on_delete=models.CASCADE)
    badge_level = models.CharField(max_length=20, choices=LEVEL_CHOICES)
    issued_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked = models.BooleanField(default=False)
    certificate_pdf_url = models.URLField(max_length=500, null=True, blank=True)
    verification_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    signature = models.CharField(max_length=128, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'skill_category'], name='unique_user_skill_badge')
        ]

    def compute_signature(self) -> str:
        score_val = self.score.overall_score if self.score else 0
        return compute_canonical_signature(
            verification_id=self.verification_id,
            user_id=self.user_id,
            skill_id=self.skill_category_id,
            badge_level=self.badge_level,
            score_val=score_val,
            issued_at=self.issued_at
        )

    def is_signature_valid(self) -> bool:
        if not self.signature:
            return False
        expected = self.compute_signature()
        return hmac.compare_digest(self.signature, expected)

    def save(self, *args, **kwargs):
        if not self.issued_at:
            self.issued_at = timezone.now()
        if not self.signature:
            self.signature = self.compute_signature()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email} - {self.skill_category.name} ({self.badge_level})"


class UserStats(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='gamification_stats')
    total_points = models.IntegerField(default=0)
    current_streak = models.IntegerField(default=0)
    highest_streak = models.IntegerField(default=0)
    global_rank = models.IntegerField(null=True, blank=True)
    last_activity_date = models.DateField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} - Points: {self.total_points}"
