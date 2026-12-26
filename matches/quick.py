"""Quick match: pair two waiting users with a mirrored language pair, give them
a timed first call, then let both choose keep-in-touch or skip."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from users.models import UserBlock, UserLanguage
from .models import Match, QuickMatchEntry

TRIAL_MINUTES = 5
WAIT_TTL_MINUTES = 3  # a waiting entry older than this is treated as abandoned
# How long after the trial call someone may still answer keep or skip. Past
# this the request is closed, so a match cannot sit unanswered forever and a
# late keep cannot activate it.
DECISION_WINDOW = timedelta(hours=24)


class QuickMatchError(Exception):
    pass


def default_language_pair(user):
    """First language the user can teach and first they are learning, or None."""
    teach = UserLanguage.objects.filter(user=user, language_type__in=['native', 'fluent']).order_by('id').first()
    learn = UserLanguage.objects.filter(user=user, language_type='learning').order_by('id').first()
    if teach and learn and teach.language_id != learn.language_id:
        return teach.language, learn.language
    return None


def can_quick_match(user):
    """Single hook for gating. Requires a verified email unless disabled in settings."""
    if not user.is_authenticated:
        return False
    if getattr(settings, 'QUICK_MATCH_REQUIRE_VERIFIED_EMAIL', True):
        return bool(getattr(user, 'email_verified', False))
    return True


def _already_connected(a, b):
    return Match.objects.filter(
        Q(user1=a, user2=b) | Q(user1=b, user2=a)
    ).exists()


@transaction.atomic
def join_queue(user):
    """Join the queue, or pair immediately. Returns (match_or_None)."""
    if not can_quick_match(user):
        raise QuickMatchError('Verify your email first. Check your inbox or resend the link from your profile.')
    pair = default_language_pair(user)
    if not pair:
        raise QuickMatchError('Add a language you can teach and one you are learning to your profile first.')
    teaches, learns = pair

    # drop my stale entry (and any already-paired leftover is handled in status())
    QuickMatchEntry.objects.filter(user=user, match__isnull=True).delete()

    cutoff = timezone.now() - timedelta(minutes=WAIT_TTL_MINUTES)
    candidates = (QuickMatchEntry.objects.select_for_update()
                  .filter(match__isnull=True, created_at__gte=cutoff,
                          teaches=learns, learns=teaches, user__is_active=True)
                  .exclude(user=user).select_related('user').order_by('created_at'))
    for entry in candidates:
        other = entry.user
        if UserBlock.either_way(user, other) or _already_connected(user, other):
            continue
        match = Match.objects.create(
            user1=other, user2=user,
            user1_teaches=entry.teaches, user1_learns=entry.learns,
            status='trial',
            trial_ends_at=timezone.now() + timedelta(minutes=TRIAL_MINUTES),
        )
        entry.match = match
        entry.save(update_fields=['match'])
        return match

    QuickMatchEntry.objects.update_or_create(
        user=user, defaults={'teaches': teaches, 'learns': learns, 'match': None})
    return None


def leave_queue(user):
    QuickMatchEntry.objects.filter(user=user, match__isnull=True).delete()


@transaction.atomic
def poll(user):
    """Return the paired Match for a waiting user (consuming the entry), else None."""
    entry = QuickMatchEntry.objects.select_for_update().filter(user=user).first()
    if entry and entry.match_id:
        match = entry.match
        entry.delete()
        return match
    return None


def decision_deadline(match):
    """When an unanswered trial stops taking answers, or None if it never started."""
    if not match.trial_ends_at:
        return None
    return match.trial_ends_at + DECISION_WINDOW


def expire_if_stale(match, now=None):
    """Close a trial whose answer window has passed. Returns the match."""
    now = now or timezone.now()
    if match.status != 'trial':
        return match
    deadline = decision_deadline(match)
    if deadline is None or now < deadline:
        return match
    match.status = 'ended'
    match.ended_at = now
    match.end_reason = 'Quick match: no answer within 24 hours'
    match.save(update_fields=['status', 'ended_at', 'end_reason', 'updated_at'])
    return match


def expire_stale_trials(now=None):
    """Close every trial past its answer window. Returns how many were closed."""
    now = now or timezone.now()
    cutoff = now - DECISION_WINDOW
    stale = Match.objects.filter(
        status='trial', trial_ends_at__isnull=False, trial_ends_at__lt=cutoff)
    closed = 0
    for match in stale:
        expire_if_stale(match, now)
        closed += 1
    return closed


def decide(match, user, keep):
    """Record a keep/skip choice. Only valid on a trial after its timer has run
    out, and only within the 24-hour window after the call ended."""
    match = Match.objects.get(pk=match.pk)
    if match.status == 'trial':
        deadline = decision_deadline(match)
        if deadline is not None and timezone.now() >= deadline:
            # Close it first, then refuse: the raise below must not roll the
            # expiry back, so it happens outside the atomic block.
            expire_if_stale(match)
            raise QuickMatchError(
                'This quick match expired. Requests only stay open for 24 hours.')
    return _apply_decision(match, user, keep)


@transaction.atomic
def _apply_decision(match, user, keep):
    match = Match.objects.select_for_update().get(pk=match.pk)
    if match.status != 'trial':
        return match
    if match.trial_ends_at and timezone.now() < match.trial_ends_at:
        raise QuickMatchError('The trial call is still running.')
    if user == match.user1:
        match.user1_keep = bool(keep)
    else:
        match.user2_keep = bool(keep)
    if match.user1_keep is False or match.user2_keep is False:
        match.status = 'ended'
        match.ended_at = timezone.now()
        match.ended_by = user
        match.end_reason = 'Quick match: skipped'
    elif match.user1_keep and match.user2_keep:
        match.status = 'active'
    match.save()
    return match
