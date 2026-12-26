"""A quick-match trial stops taking answers 24 hours after its call ends."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from users.models import Language
from .models import Match
from .quick import (
    DECISION_WINDOW, QuickMatchError, decide, decision_deadline,
    expire_if_stale, expire_stale_trials,
)

User = get_user_model()


class TrialExpiryTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user('te1', 'te1@x.com', 'pw12345!')
        self.b = User.objects.create_user('te2', 'te2@x.com', 'pw12345!')
        en = Language.objects.create(name='English', code='en')
        ko = Language.objects.create(name='Korean', code='ko')
        self.match = Match.objects.create(
            user1=self.a, user2=self.b,
            user1_teaches=en, user1_learns=ko, status='trial',
            trial_ends_at=timezone.now() - timedelta(minutes=1))

    def _age_trial(self, hours):
        self.match.trial_ends_at = timezone.now() - timedelta(hours=hours)
        self.match.save()

    def test_window_is_24_hours_after_the_call(self):
        self.assertEqual(DECISION_WINDOW, timedelta(hours=24))
        self.assertEqual(decision_deadline(self.match),
                         self.match.trial_ends_at + timedelta(hours=24))

    def test_keep_inside_the_window_still_activates(self):
        self._age_trial(23)
        decide(self.match, self.a, True)
        match = decide(self.match, self.b, True)
        self.assertEqual(match.status, 'active')

    def test_late_keep_is_rejected_and_does_not_activate(self):
        self._age_trial(25)
        with self.assertRaises(QuickMatchError):
            decide(self.match, self.a, True)
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, 'ended')
        self.assertIsNone(self.match.user1_keep)
        self.assertIn('24 hours', self.match.end_reason)

    def test_late_skip_is_rejected_too(self):
        self._age_trial(25)
        with self.assertRaises(QuickMatchError):
            decide(self.match, self.a, False)
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, 'ended')

    def test_a_keep_already_recorded_does_not_survive_expiry(self):
        self._age_trial(25)
        Match.objects.filter(pk=self.match.pk).update(user1_keep=True)
        with self.assertRaises(QuickMatchError):
            decide(self.match, self.b, True)
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, 'ended')
        self.assertIsNone(self.match.user2_keep)

    def test_expire_if_stale_closes_an_old_trial_once(self):
        self._age_trial(30)
        match = expire_if_stale(self.match)
        self.assertEqual(match.status, 'ended')
        self.assertIn('24 hours', match.end_reason)
        self.assertIsNotNone(match.ended_at)
        # A second pass leaves the finished match alone.
        match = expire_if_stale(match)
        self.assertEqual(match.status, 'ended')

    def test_expire_if_stale_leaves_a_live_trial(self):
        self._age_trial(1)
        match = expire_if_stale(self.match)
        self.assertEqual(match.status, 'trial')

    def test_sweep_closes_only_stale_trials(self):
        self._age_trial(25)
        other = Match.objects.create(
            user1=self.b, user2=self.a,
            user1_teaches=self.match.user1_teaches,
            user1_learns=self.match.user1_learns,
            status='trial', trial_ends_at=timezone.now() - timedelta(minutes=5))
        closed = expire_stale_trials()
        self.assertEqual(closed, 1)
        self.match.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(self.match.status, 'ended')
        self.assertEqual(other.status, 'trial')

    def test_result_endpoint_reports_expiry(self):
        self._age_trial(25)
        self.client.force_login(self.a)
        response = self.client.get(
            reverse('matches:quick_match_result', args=[self.match.id]))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['status'], 'ended')
        self.assertIn('24 hours', payload['reason'])

    def test_decide_endpoint_rejects_a_late_keep(self):
        self._age_trial(25)
        self.client.force_login(self.a)
        response = self.client.post(
            reverse('matches:quick_match_decide', args=[self.match.id]),
            {'choice': 'keep'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()['success'])
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, 'ended')

    def test_call_page_shows_an_expired_trial_as_over(self):
        self._age_trial(25)
        self.client.force_login(self.a)
        response = self.client.get(
            reverse('matches:quick_match_call', args=[self.match.id]))
        self.assertEqual(response.status_code, 200)
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, 'ended')
