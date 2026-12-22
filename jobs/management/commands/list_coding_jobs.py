from django.core.management.base import BaseCommand
from jobs.models import JobListing


class Command(BaseCommand):
    help = 'List all active and inactive JobListings that require coding assessments.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--all',
            action='store_true',
            help='Include inactive job listings in the output.',
        )

    def handle(self, *args, **options):
        show_all = options.get('all', False)
        qs = JobListing.objects.filter(required_tests__test_type='coding')
        if not show_all:
            qs = qs.filter(is_active=True)
        jobs = qs.distinct().prefetch_related('required_tests', 'recruiter')

        count = jobs.count()
        status_label = "all" if show_all else "active"
        if not count:
            self.stdout.write(self.style.SUCCESS(f"No {status_label} job listings require coding tests."))
            return

        self.stdout.write(self.style.WARNING(f"\nFound {count} {status_label} JobListing(s) requiring coding tests:\n"))
        self.stdout.write("-" * 95)
        self.stdout.write(f"{'ID':<5} {'Role Title':<32} {'Company':<25} {'Active':<8} {'Required Coding Tests'}")
        self.stdout.write("-" * 95)

        for job in jobs:
            coding_tests = [t.title for t in job.required_tests.filter(test_type='coding')]
            tests_str = ", ".join(coding_tests) if coding_tests else "None"
            active_str = "Yes" if job.is_active else "No"
            self.stdout.write(
                f"{job.id:<5} {job.role_title[:30]:<32} {job.company_name[:23]:<25} {active_str:<8} {tests_str}"
            )
        self.stdout.write("-" * 95)

