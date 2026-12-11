from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone as dt_timezone
import json
from threading import Barrier
from unittest.mock import patch

from django.db import IntegrityError, connections, transaction
from django.test import Client, RequestFactory, TestCase, TransactionTestCase
from django.utils import timezone

from .models import AppUser, Challenge, Sport, Team
from .scheduling import ScheduleForm, locked_teams
from .challenge_views import challenge_action_view, create_challenge_view


class SchedulingTests(TestCase):
    def setUp(self):
        self.alice = AppUser.objects.create_user(username="alice", email="alice@example.com")
        self.bob = AppUser.objects.create_user(username="bob", email="bob@example.com")
        self.eve = AppUser.objects.create_user(username="eve", email="eve@example.com")
        self.sport = Sport.objects.get(sport_name="Football")
        self.home = Team.objects.create(team_name="Home", leader_user=self.alice, sport=self.sport)
        self.away = Team.objects.create(team_name="Away", leader_user=self.bob, sport=self.sport)
        self.third = Team.objects.create(team_name="Third", leader_user=self.eve, sport=self.sport)
        self.home.members.add(self.alice, self.eve)
        self.away.members.add(self.bob)
        self.client = Client(enforce_csrf_checks=True)
        self.day = (timezone.now() + timedelta(days=30)).date().isoformat()
        self.payload = {"opponent": str(self.away.pk), "match_date": self.day,
                        "match_time": "18:00", "match_timezone": "UTC",
                        "duration_minutes": "90", "venue": "Central Park, court 2"}

    def post(self, user, path, data):
        self.client.force_login(user)
        token = self.client.get('/api/auth/session/').json()['csrfToken']
        return self.client.post(path, data, content_type='application/json', HTTP_X_CSRFTOKEN=token)

    def create(self, **overrides):
        response = self.post(self.alice, f'/api/teams/{self.home.pk}/challenges/', {**self.payload, **overrides})
        self.assertEqual(response.status_code, 201, response.content)
        return Challenge.objects.get(pk=response.json()['challenge']['challenge_id'])

    def action(self, challenge, action, user=None, team=None, **overrides):
        challenge.refresh_from_db()
        return self.post(user or self.bob, f'/api/teams/{(team or self.away).pk}/challenges/{challenge.pk}/actions/',
                         {"action": action, "revision": str(challenge.revision), **overrides})

    def test_accept_requires_opposing_leader_and_final_states_are_terminal(self):
        match = self.create()
        self.assertEqual(self.action(match, 'accept', self.alice, self.home).status_code, 403)
        self.assertEqual(self.action(match, 'accept', self.eve, self.home).status_code, 403)
        self.assertEqual(self.action(match, 'accept', self.eve, self.third).status_code, 404)
        response = self.action(match, 'accept')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['challenge']['status'], 'accepted')
        self.assertEqual(self.action(match, 'accept').status_code, 409)
        self.assertEqual(self.action(match, 'cancel', self.alice, self.home).status_code, 200)
        self.assertEqual(self.action(match, 'accept').status_code, 409)
        self.assertEqual(self.action(match, 'reschedule', **self.payload).status_code, 409)

    def test_decline_pending_challenge(self):
        match = self.create()
        self.assertEqual(self.action(match, 'decline').status_code, 200)
        match.refresh_from_db()
        self.assertEqual(match.status, 'declined')
        self.assertEqual(self.action(match, 'cancel').status_code, 409)

    def test_reschedule_keeps_booking_until_other_team_accepts(self):
        match = self.create()
        self.action(match, 'accept')
        match.refresh_from_db()
        original = match.starts_at
        proposal = {**self.payload, 'match_time': '21:00', 'venue': 'New venue'}
        response = self.action(match, 'reschedule', self.alice, self.home, **proposal)
        self.assertEqual(response.status_code, 200, response.content)
        match.refresh_from_db()
        self.assertEqual(match.starts_at, original)
        self.assertEqual(match.status, 'accepted')
        self.assertEqual(match.proposed_schedule['venue'], 'New venue')
        self.assertEqual(self.action(match, 'accept', self.alice, self.home).status_code, 403)
        self.assertEqual(self.action(match, 'accept').status_code, 200)
        match.refresh_from_db()
        self.assertEqual(match.starts_at.hour, 21)
        self.assertEqual(match.venue, 'New venue')
        self.assertEqual(match.proposed_schedule, {})

    def test_decline_and_withdraw_reschedule_preserve_original(self):
        match = self.create()
        self.action(match, 'accept')
        for response_action in ['decline', 'withdraw']:
            self.assertEqual(self.action(match, 'reschedule', self.alice, self.home, **{**self.payload, 'match_time': '21:00'}).status_code, 200)
            if response_action == 'decline':
                response = self.action(match, 'decline')
            else:
                self.assertEqual(self.action(match, 'withdraw').status_code, 403)
                response = self.action(match, 'withdraw', self.alice, self.home)
            self.assertEqual(response.status_code, 200)
            match.refresh_from_db()
            self.assertEqual(match.status, 'accepted')
            self.assertEqual(match.starts_at.hour, 18)
            self.assertEqual(match.proposed_schedule, {})

    def test_pending_counterproposal_changes_who_must_approve(self):
        match = self.create()
        response = self.action(match, 'reschedule', **{**self.payload, 'match_time': '21:00'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.action(match, 'accept').status_code, 403)
        self.assertEqual(self.action(match, 'accept', self.alice, self.home).status_code, 200)
        match.refresh_from_db()
        self.assertEqual(match.starts_at.hour, 21)

    def test_stale_revision_cannot_accept_changed_proposal(self):
        match = self.create()
        self.action(match, 'reschedule', self.alice, self.home, **{**self.payload, 'match_time': '21:00'})
        response = self.action(match, 'accept', revision='1')
        self.assertEqual(response.status_code, 409)
        match.refresh_from_db()
        self.assertEqual(match.status, 'pending')

    def test_overlap_checked_for_both_teams_and_again_at_acceptance(self):
        first = self.create()
        second = self.create(opponent=str(self.third.pk))  # Pending offers do not reserve time.
        self.assertEqual(self.action(first, 'accept').status_code, 200)
        self.assertEqual(self.action(second, 'accept', self.eve, self.third).status_code, 409)
        response = self.post(self.eve, f'/api/teams/{self.third.pk}/challenges/',
                             {**self.payload, 'opponent': str(self.away.pk)})
        self.assertEqual(response.status_code, 409)
        # Adjacent intervals are allowed: the first match ends at 19:30 UTC.
        self.assertEqual(self.action(second, 'reschedule', self.alice, self.home,
                                     **{**self.payload, 'match_time': '19:30'}).status_code, 200)
        self.assertEqual(self.action(second, 'accept', self.eve, self.third).status_code, 200)

    def test_reschedule_conflict_rechecked_when_accepted(self):
        first = self.create()
        self.action(first, 'accept')
        self.action(first, 'reschedule', self.alice, self.home, **{**self.payload, 'match_time': '21:00'})
        second = self.create(opponent=str(self.third.pk), match_time='21:00')
        self.action(second, 'accept', self.eve, self.third)
        self.assertEqual(self.action(first, 'accept').status_code, 409)
        first.refresh_from_db()
        self.assertEqual(first.starts_at.hour, 18)
        self.assertTrue(first.proposed_schedule)

    def test_cancel_releases_booking_and_clears_proposal(self):
        first = self.create()
        self.action(first, 'accept')
        self.action(first, 'reschedule', self.alice, self.home, **{**self.payload, 'match_time': '21:00'})
        self.assertEqual(self.action(first, 'cancel').status_code, 200)
        first.refresh_from_db()
        self.assertFalse(first.proposed_schedule)
        second = self.create(opponent=str(self.third.pk))
        self.assertEqual(self.action(second, 'accept', self.eve, self.third).status_code, 200)

    def test_reverse_duplicate_is_rejected(self):
        self.create()
        response = self.post(self.bob, f'/api/teams/{self.away.pk}/challenges/',
                             {**self.payload, 'opponent': str(self.home.pk)})
        self.assertEqual(response.status_code, 409)

    def test_timezone_and_overnight_overlap(self):
        first = self.create(match_time='23:30', duration_minutes='120')
        self.action(first, 'accept')
        next_day = (datetime.fromisoformat(self.day) + timedelta(days=1)).date().isoformat()
        response = self.post(self.eve, f'/api/teams/{self.third.pk}/challenges/',
                             {**self.payload, 'opponent': str(self.home.pk), 'match_date': next_day,
                              'match_time': '06:00', 'match_timezone': 'Asia/Kolkata'})
        self.assertEqual(response.status_code, 409)  # 00:30 UTC falls inside the first match.

    def test_validation_of_time_duration_venue_and_timezone(self):
        for change in [{'match_time': ''}, {'venue': '   '}, {'duration_minutes': '0'},
                       {'duration_minutes': '1441'}, {'match_timezone': 'Invalid/Zone'},
                       {'match_time': '25:00'}, {'match_date': '2000-01-01'}]:
            with self.subTest(change=change):
                response = self.post(self.alice, f'/api/teams/{self.home.pk}/challenges/', {**self.payload, **change})
                self.assertEqual(response.status_code, 400)

    def test_dst_skipped_and_repeated_times_rejected(self):
        with patch('letico.scheduling.timezone.now', return_value=datetime(2030, 1, 1, tzinfo=dt_timezone.utc)):
            for day, clock in [('2030-03-10', '02:30'), ('2030-11-03', '01:30')]:
                form = ScheduleForm({**self.payload, 'match_date': day, 'match_time': clock, 'match_timezone': 'America/New_York'})
                self.assertFalse(form.is_valid(), form.cleaned_data)
            form = ScheduleForm({**self.payload, 'match_date': '2030-03-10', 'match_time': '03:30', 'match_timezone': 'America/New_York'})
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.cleaned_data['schedule']['starts_at'], '2030-03-10T07:30:00+00:00')

    def test_started_match_cannot_change(self):
        match = self.create()
        with patch('letico.challenge_views.timezone.now', return_value=match.ends_at + timedelta(seconds=1)):
            for action in ['accept', 'decline', 'cancel', 'reschedule']:
                response = self.action(match, action, **(self.payload if action == 'reschedule' else {}))
                self.assertIn(response.status_code, [400, 409])

    def test_legacy_challenges_can_be_scheduled_but_not_accepted_without_time(self):
        match = Challenge.objects.create(challenger_team=self.home, challenged_team=self.away,
                                         sport=self.sport, requested_by=self.alice)
        self.assertEqual(self.action(match, 'accept').status_code, 409)
        self.assertEqual(self.action(match, 'reschedule', self.alice, self.home, **self.payload).status_code, 200)
        self.assertEqual(self.action(match, 'accept').status_code, 200)
        match.refresh_from_db()
        self.assertIsNotNone(match.starts_at)
        self.assertEqual(match.venue, self.payload['venue'])

    def test_actions_require_authentication_csrf_post_and_revision(self):
        match = self.create()
        path = f'/api/teams/{self.away.pk}/challenges/{match.pk}/actions/'
        self.assertEqual(self.client.get(path).status_code, 405)
        self.assertEqual(self.client.post(path, {}, content_type='application/json').status_code, 403)
        self.assertEqual(self.action(match, 'accept', revision='').status_code, 400)
        self.assertEqual(self.action(match, 'unexpected').status_code, 400)
        self.client.logout()
        token = self.client.get('/api/auth/session/').json()['csrfToken']
        self.assertEqual(self.client.post(path, {}, content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 401)

    def test_open_requests_expose_out_of_month_proposals_and_no_member_controls(self):
        match = self.create()
        self.client.force_login(self.eve)
        result = self.client.get(f'/api/teams/{self.home.pk}/', {'month': '2020-01'}).json()
        self.assertFalse(result['team']['is_leader'])
        self.assertEqual(result['challenges'], [])
        self.assertEqual(result['open_requests'][0]['challenge_id'], match.pk)

    def test_interval_constraint_rejects_invalid_dates(self):
        match = self.create()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Challenge.objects.filter(pk=match.pk).update(ends_at=match.starts_at)


class ConcurrentSchedulingTests(TransactionTestCase):
    def setUp(self):
        self.users = [AppUser.objects.create_user(username=f'leader{i}', email=f'leader{i}@example.com') for i in range(3)]
        sport, _ = Sport.objects.get_or_create(sport_name='Football')
        self.teams = [Team.objects.create(team_name=f'Team {i}', sport=sport, leader_user=user) for i, user in enumerate(self.users)]
        self.start = (timezone.now() + timedelta(days=20)).replace(hour=18, minute=0, second=0, microsecond=0)

    def simultaneous(self, jobs):
        barrier = Barrier(2)

        @contextmanager
        def synchronized_lock(ids):
            barrier.wait(timeout=10)
            with locked_teams(ids):
                yield

        def run(job):
            try:
                return job()
            finally:
                connections.close_all()

        with patch('letico.challenge_views.locked_teams', synchronized_lock):
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(run, job) for job in jobs]
                return [future.result(timeout=15) for future in futures]

    def test_simultaneous_overlapping_accepts_only_book_one_match(self):
        matches = [Challenge.objects.create(
            challenger_team=self.teams[0], challenged_team=self.teams[i],
            sport=self.teams[0].sport, requested_by=self.users[0],
            match_date=self.start.date(), starts_at=self.start,
            ends_at=self.start + timedelta(minutes=90), venue='Park',
            proposed_by_team=self.teams[0],
        ) for i in (1, 2)]

        def accept(i):
            request = RequestFactory().post('/', json.dumps({'action': 'accept', 'revision': '1'}), content_type='application/json')
            request.user = self.users[i + 1]
            return challenge_action_view(request, self.teams[i + 1].pk, matches[i].pk).status_code

        statuses = self.simultaneous([lambda: accept(0), lambda: accept(1)])
        self.assertEqual(sorted(statuses), [200, 409])
        self.assertEqual(Challenge.objects.filter(status='accepted').count(), 1)

    def test_simultaneous_duplicate_creates_only_save_one_challenge(self):
        def create():
            request = RequestFactory().post('/', json.dumps({
                'opponent': str(self.teams[1].pk), 'match_date': self.start.date().isoformat(),
                'match_time': '18:00', 'match_timezone': 'UTC', 'duration_minutes': '90', 'venue': 'Park',
            }), content_type='application/json')
            request.user = self.users[0]
            return create_challenge_view(request, self.teams[0].pk).status_code

        statuses = self.simultaneous([create, create])
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual(Challenge.objects.count(), 1)
