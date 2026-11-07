from django.core.management.base import BaseCommand
from assessments.tasks import cleanup_stuck_attempts


class Command(BaseCommand):
    help = 'Clean up stuck assessment attempts (in_progress or processing past duration + grace period).'

    def handle(self, *args, **options):
        self.stdout.write("Scanning for timed-out or stuck assessment attempts...")
        cleaned = cleanup_stuck_attempts()
        if cleaned > 0:
            self.stdout.write(self.style.SUCCESS(f"✓ Successfully marked {cleaned} stuck attempt(s) as failed (timeout)."))
        else:
            self.stdout.write(self.style.SUCCESS("✓ No stuck attempts found. All attempts are healthy."))

