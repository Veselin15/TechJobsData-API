"""Build the cached data behind landing, salary and company pages so the
first visitor (or crawler) never waits for it. Run after deploys; Celery
beat also runs it every few hours."""
import time

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Pre-build landing, salary and company page caches'

    def handle(self, *args, **options):
        from core.tasks import warm_caches
        t = time.time()
        summary = warm_caches()
        self.stdout.write(self.style.SUCCESS(f'{summary} in {time.time() - t:.1f}s'))
