"""Close quick-match trials whose 24-hour answer window has passed."""
from django.core.management.base import BaseCommand

from matches.quick import expire_stale_trials


class Command(BaseCommand):
    help = 'Expire quick-match trials nobody answered within 24 hours.'

    def handle(self, *args, **options):
        closed = expire_stale_trials()
        self.stdout.write(f'Expired {closed} quick-match trial(s).')
