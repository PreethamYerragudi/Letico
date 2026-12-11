from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from .models import AppUser, Challenge, Sport, Team, TeamMember


class DatabaseDesignTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alex = AppUser.objects.create_user(
            username="alex", email="alex@example.com", password="test-password"
        )
        cls.sam = AppUser.objects.create_user(username="sam", email="sam@example.com")
        cls.sport = Sport.objects.get_or_create(sport_name="Football")[0]
        cls.home = Team.objects.create(
            team_name="Home", sport=cls.sport, leader_user=cls.alex
        )
        cls.away = Team.objects.create(
            team_name="Away", sport=cls.sport, leader_user=cls.sam
        )

    def test_account_model_and_password_hashing(self):
        self.assertIs(get_user_model(), AppUser)
        self.assertTrue(self.alex.check_password("test-password"))
        self.assertNotEqual(self.alex.password, "test-password")
        with self.assertRaises(IntegrityError), transaction.atomic():
            AppUser.objects.create_user(username="other", email=self.alex.email)

    def test_many_to_many_membership_and_duplicate_rejection(self):
        self.home.members.add(self.alex, self.sam)
        self.away.members.add(self.alex)
        self.assertEqual(self.home.members.count(), 2)
        self.assertEqual(self.alex.teams.count(), 2)
        self.assertTrue(TeamMember.objects.filter(pk=(self.home.pk, self.alex.pk)).exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            TeamMember.objects.create(team=self.home, user=self.alex)

    def test_membership_has_real_composite_primary_key_and_foreign_keys(self):
        with connection.cursor() as cursor:
            constraints = connection.introspection.get_constraints(cursor, "team_member")
        primary_keys = [c["columns"] for c in constraints.values() if c["primary_key"]]
        self.assertEqual(primary_keys, [["team_id", "user_id"]])
        foreign_keys = {c["foreign_key"] for c in constraints.values() if c["foreign_key"]}
        self.assertEqual(foreign_keys, {("team", "team_id"), ("app_user", "user_id")})

    def test_challenge_references_and_default_status(self):
        challenge = Challenge.objects.create(
            challenger_team=self.home, challenged_team=self.away,
            sport=self.sport, requested_by=self.alex,
        )
        challenge.refresh_from_db()
        self.assertEqual(challenge.status, "pending")
        self.assertEqual(self.home.sent_challenges.get(), challenge)
        self.assertEqual(self.away.received_challenges.get(), challenge)
        self.assertEqual(self.alex.requested_challenges.get(), challenge)
        with self.assertRaises(ProtectedError):
            self.away.delete()

    def test_challenge_rejects_self_challenge_and_unknown_status(self):
        for opponent, status in [(self.home, "pending"), (self.away, "unknown")]:
            with self.subTest(status=status):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Challenge.objects.create(
                        challenger_team=self.home, challenged_team=opponent,
                        sport=self.sport, requested_by=self.alex, status=status,
                    )

    def test_membership_cascades_when_team_deleted(self):
        self.home.members.add(self.sam)
        self.home.delete()
        self.assertEqual(TeamMember.objects.count(), 0)
        self.assertTrue(AppUser.objects.filter(pk=self.sam.pk).exists())


class AuthenticationTests(TestCase):
    def setUp(self):
        from django.test import Client
        self.client = Client(enforce_csrf_checks=True)
        self.details = {
            "username": "new_player",
            "email": "Player@example.com",
            "password": "Cedar!Court-73-Sprint",
        }

    def post(self, action, data):
        token = self.client.get("/api/auth/session/").json()["csrfToken"]
        return self.client.post(
            f"/api/auth/{action}/", data, content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
            HTTP_ORIGIN="http://localhost:5173",
            HTTP_HOST="localhost:5173",
        )

    def test_signup_persists_user_hashes_password_and_starts_session(self):
        response = self.post("signup", self.details)
        self.assertEqual(response.status_code, 201)
        user = AppUser.objects.get(username=self.details["username"])
        self.assertEqual(user.email, "player@example.com")
        self.assertTrue(user.check_password(self.details["password"]))
        self.assertNotEqual(user.password, self.details["password"])
        self.assertNotIn("password", response.json()["user"])
        session = self.client.get("/api/auth/session/").json()
        self.assertEqual(session["user"]["user_id"], user.pk)
        self.assertEqual(session["user"]["username"], self.details["username"])

    def test_login_and_logout(self):
        AppUser.objects.create_user(**self.details)
        response = self.post("login", self.details)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/session/").json()["user"]["username"], "new_player")
        self.assertEqual(self.post("logout", {}).status_code, 200)
        self.assertIsNone(self.client.get("/api/auth/session/").json()["user"])

    def test_wrong_username_and_password_have_identical_errors(self):
        AppUser.objects.create_user(**self.details)
        for credentials in [
            {"username": "unknown", "password": self.details["password"]},
            {"username": "new_player", "password": "wrong"},
            {"username": "new_player", "password": ""},
        ]:
            with self.subTest(credentials=credentials["username"]):
                response = self.post("login", credentials)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["error"], "Username / password is incorrect.")
                self.assertIsNone(self.client.get("/api/auth/session/").json()["user"])

    def test_inactive_user_cannot_login(self):
        AppUser.objects.create_user(**self.details, is_active=False)
        self.assertEqual(self.post("login", self.details).status_code, 401)

    def test_signup_rejects_duplicate_username_and_email(self):
        self.assertEqual(self.post("signup", self.details).status_code, 201)
        for data in [
            {**self.details, "email": "different@example.com"},
            {**self.details, "username": "different_player", "email": "PLAYER@EXAMPLE.COM"},
        ]:
            self.assertEqual(self.post("signup", data).status_code, 400)
        self.assertEqual(AppUser.objects.count(), 1)

    def test_signup_validates_input(self):
        for replacement in [
            {"username": ""}, {"username": "invalid name"},
            {"email": "not-an-email"}, {"password": "123"},
        ]:
            with self.subTest(replacement=replacement):
                response = self.post("signup", {**self.details, **replacement})
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json())
        self.assertEqual(AppUser.objects.count(), 0)

    def test_auth_endpoints_require_csrf_and_post(self):
        for action in ["signup", "login", "logout"]:
            response = self.client.post(f"/api/auth/{action}/", self.details, content_type="application/json")
            self.assertEqual(response.status_code, 403)
            self.assertEqual(self.client.get(f"/api/auth/{action}/").status_code, 405)

    def test_cross_origin_auth_is_rejected(self):
        token = self.client.get("/api/auth/session/").json()["csrfToken"]
        response = self.client.post(
            "/api/auth/signup/", self.details, content_type="application/json",
            HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="https://untrusted.example",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AppUser.objects.count(), 0)

    def test_malformed_payload_returns_error(self):
        for action in ["signup", "login"]:
            for data in [[], {"username": None}, "invalid json"]:
                self.assertEqual(self.post(action, data).status_code, 400)


class DashboardTeamTests(TestCase):
    def setUp(self):
        from django.test import Client
        self.client = Client(enforce_csrf_checks=True)
        self.user = AppUser.objects.create_user(username="player", email="player@example.com")
        self.other = AppUser.objects.create_user(username="captain", email="captain@example.com")
        self.sport = Sport.objects.get(sport_name="Football")
        self.team = Team.objects.create(team_name="Sunday Club", sport=self.sport, leader_user=self.other)
        self.team.members.add(self.other)
        self.client.force_login(self.user)

    def post(self, path, data=None):
        token = self.client.get("/api/auth/session/").json()["csrfToken"]
        return self.client.post(path, data or {}, content_type="application/json", HTTP_X_CSRFTOKEN=token)

    def test_dashboard_only_returns_own_teams_and_full_member_count(self):
        self.assertEqual(self.client.get("/api/dashboard/").json()["teams"], [])
        self.team.members.add(self.user)
        data = self.client.get("/api/dashboard/").json()
        self.assertEqual(len(data["teams"]), 1)
        self.assertEqual(data["teams"][0]["member_count"], 2)
        self.assertFalse(data["teams"][0]["is_leader"])
        self.assertEqual(len(data["sports"]), 6)

    def test_create_team_adds_creator_as_leader_and_member(self):
        response = self.post("/api/teams/create/", {
            "team_name": "  New Crew  ", "sport": str(self.sport.pk),
            "leader_user": str(self.other.pk),
        })
        self.assertEqual(response.status_code, 201)
        team = Team.objects.get(pk=response.json()["team"]["team_id"])
        self.assertEqual(team.team_name, "New Crew")
        self.assertEqual(team.leader_user, self.user)
        self.assertEqual(list(team.members.all()), [self.user])
        self.assertTrue(response.json()["team"]["is_leader"])
        self.assertEqual(response.json()["team"]["member_count"], 1)
        self.assertEqual(len(self.client.get("/api/dashboard/").json()["teams"]), 1)

    def test_join_persists_membership_and_is_idempotent(self):
        path = f"/api/teams/{self.team.pk}/join/"
        self.assertEqual(len(self.client.get("/api/teams/available/").json()["teams"]), 1)
        self.assertEqual(self.post(path).status_code, 201)
        self.assertEqual(self.post(path).status_code, 200)
        self.assertEqual(TeamMember.objects.filter(team=self.team, user=self.user).count(), 1)
        self.assertEqual(self.client.get("/api/teams/available/").json()["teams"], [])
        self.assertEqual(self.client.get("/api/dashboard/").json()["teams"][0]["member_count"], 2)

    def test_invalid_create_and_missing_team(self):
        for data in [
            {"team_name": " ", "sport": str(self.sport.pk)},
            {"team_name": "Crew", "sport": "999999"},
            {"team_name": "x" * 151, "sport": str(self.sport.pk)},
        ]:
            self.assertEqual(self.post("/api/teams/create/", data).status_code, 400)
        self.assertEqual(Team.objects.count(), 1)
        self.assertEqual(self.post("/api/teams/999999/join/").status_code, 404)

    def test_team_operations_require_authentication(self):
        self.client.logout()
        for path in ["/api/dashboard/", "/api/teams/available/"]:
            self.assertEqual(self.client.get(path).status_code, 401)
        for path in ["/api/teams/create/", f"/api/teams/{self.team.pk}/join/"]:
            self.assertEqual(self.post(path).status_code, 401)

    def test_team_mutations_require_csrf_and_post(self):
        for path in ["/api/teams/create/", f"/api/teams/{self.team.pk}/join/"]:
            self.assertEqual(self.client.post(path, {}, content_type="application/json").status_code, 403)
            self.assertEqual(self.client.get(path).status_code, 405)


class TeamChallengeTests(TestCase):
    def setUp(self):
        from django.test import Client
        from django.utils import timezone
        from datetime import timedelta
        self.client = Client(enforce_csrf_checks=True)
        self.lead = AppUser.objects.create_user(username="leader", email="leader@example.com")
        self.member = AppUser.objects.create_user(username="member", email="member@example.com")
        self.other = AppUser.objects.create_user(username="opponent", email="opponent@example.com")
        self.sport = Sport.objects.get(sport_name="Football")
        self.home = Team.objects.create(team_name="Home", sport=self.sport, leader_user=self.lead)
        self.away = Team.objects.create(team_name="Away", sport=self.sport, leader_user=self.other)
        self.different = Team.objects.create(team_name="Tennis", sport=Sport.objects.get(sport_name="Tennis"), leader_user=self.other)
        self.home.members.add(self.lead, self.member)
        self.away.members.add(self.other)
        self.date = (timezone.localdate() + timedelta(days=10)).isoformat()
        self.client.force_login(self.lead)

    def send(self, **overrides):
        token = self.client.get("/api/auth/session/").json()["csrfToken"]
        return self.client.post(
            f"/api/teams/{self.home.pk}/challenges/",
            {"opponent": str(self.away.pk), "match_date": self.date, "match_time": "18:00", "match_timezone": "UTC", "duration_minutes": "90", "venue": "Community Park", **overrides},
            content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )

    def test_challenge_persists_and_appears_on_both_calendars(self):
        response = self.send(requested_by=str(self.member.pk), sport=str(self.different.sport_id), status="accepted")
        self.assertEqual(response.status_code, 201)
        challenge = Challenge.objects.get()
        self.assertEqual(challenge.requested_by, self.lead)
        self.assertEqual(challenge.sport, self.sport)
        self.assertEqual(challenge.status, "pending")
        self.assertEqual(challenge.match_date.isoformat(), self.date)
        own = self.client.get(f"/api/teams/{self.home.pk}/", {"month": self.date[:7]}).json()["challenges"][0]
        self.assertEqual((own["opponent"], own["direction"], own["match_date"]), ("Away", "Sent", self.date))
        self.client.force_login(self.other)
        received = self.client.get(f"/api/teams/{self.away.pk}/", {"month": self.date[:7]}).json()["challenges"][0]
        self.assertEqual((received["opponent"], received["direction"], received["match_date"]), ("Home", "Received", self.date))

    def test_members_can_view_but_only_leader_can_challenge(self):
        self.client.force_login(self.member)
        response = self.client.get(f"/api/teams/{self.home.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["opponents"], [])
        self.assertEqual(self.send().status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/api/teams/{self.home.pk}/").status_code, 403)
        self.assertEqual(self.send().status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(f"/api/teams/{self.home.pk}/").status_code, 401)
        self.assertEqual(self.send().status_code, 401)

    def test_only_same_sport_opponents_and_valid_dates(self):
        data = self.client.get(f"/api/teams/{self.home.pk}/").json()
        self.assertEqual([t["team_id"] for t in data["opponents"]], [self.away.pk])
        for change in [
            {"opponent": str(self.home.pk)}, {"opponent": str(self.different.pk)},
            {"opponent": "999999"}, {"match_date": "2000-01-01"},
            {"match_date": "invalid"}, {"match_date": ""},
        ]:
            with self.subTest(change=change):
                self.assertEqual(self.send(**change).status_code, 400)
        self.assertEqual(Challenge.objects.count(), 0)

    def test_duplicate_challenge_is_rejected(self):
        self.assertEqual(self.send().status_code, 201)
        self.assertEqual(self.send().status_code, 409)
        self.assertEqual(Challenge.objects.count(), 1)

    def test_csrf_and_method_protection(self):
        path = f"/api/teams/{self.home.pk}/challenges/"
        self.assertEqual(self.client.post(path, {}, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.get(path).status_code, 405)
        self.assertEqual(self.client.get('/api/teams/999999/').status_code, 404)

    def test_legacy_undated_challenges_remain_readable(self):
        Challenge.objects.create(challenger_team=self.home, challenged_team=self.away, sport=self.sport, requested_by=self.lead)
        data = self.client.get(f"/api/teams/{self.home.pk}/").json()
        self.assertEqual(data["challenges"], [])
        self.assertTrue(data["has_undated"])
        self.assertIsNone(Challenge.objects.get().match_date)


class TeamManagementTests(TestCase):
    def setUp(self):
        from django.test import Client
        self.client = Client(enforce_csrf_checks=True)
        self.lead = AppUser.objects.create_user(username="lead", email="lead@example.com")
        self.member = AppUser.objects.create_user(username="member", email="member@example.com")
        self.other = AppUser.objects.create_user(username="other", email="other@example.com")
        sport = Sport.objects.get(sport_name="Football")
        self.team = Team.objects.create(team_name="Original", sport=sport, leader_user=self.lead)
        self.away = Team.objects.create(team_name="Away", sport=sport, leader_user=self.other)
        self.third = Team.objects.create(team_name="Third", sport=sport, leader_user=self.other)
        self.team.members.add(self.lead, self.member)
        self.away.members.add(self.other)
        self.outgoing = Challenge.objects.create(challenger_team=self.team, challenged_team=self.away, sport=sport, requested_by=self.lead)
        self.incoming = Challenge.objects.create(challenger_team=self.away, challenged_team=self.team, sport=sport, requested_by=self.other)
        self.unrelated = Challenge.objects.create(challenger_team=self.away, challenged_team=self.third, sport=sport, requested_by=self.other)
        self.client.force_login(self.lead)

    def post(self, action, data):
        token = self.client.get('/api/auth/session/').json()['csrfToken']
        return self.client.post(f'/api/teams/{self.team.pk}/{action}/', data, content_type='application/json', HTTP_X_CSRFTOKEN=token)

    def test_rename_preserves_relationships_and_updates_opponent_calendar(self):
        from django.utils import timezone
        Challenge.objects.update(match_date=timezone.localdate())
        response = self.post('rename', {'team_name': '  New Name  ', 'leader_user': str(self.other.pk), 'sport': '999'})
        self.assertEqual(response.status_code, 200)
        self.team.refresh_from_db()
        self.assertEqual(self.team.team_name, 'New Name')
        self.assertEqual(self.team.leader_user, self.lead)
        self.assertEqual(self.team.members.count(), 2)
        self.assertEqual(Challenge.objects.count(), 3)
        self.assertEqual(self.client.get('/api/dashboard/').json()['teams'][0]['team_name'], 'New Name')
        self.client.force_login(self.other)
        calendar = self.client.get(f'/api/teams/{self.away.pk}/').json()['challenges']
        self.assertEqual([item['opponent'] for item in calendar if item['opponent_id'] == self.team.pk], ['New Name', 'New Name'])

    def test_invalid_names_are_rejected(self):
        for name in ['', '  ', 'a' * 151, None]:
            self.assertEqual(self.post('rename', {'team_name': name}).status_code, 400)
        self.team.refresh_from_db()
        self.assertEqual(self.team.team_name, 'Original')

    def test_delete_removes_only_team_memberships_and_related_challenges(self):
        team_id = self.team.pk
        response = self.post('delete', {'team_name': 'Original'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Team.objects.filter(pk=team_id).exists())
        self.assertFalse(TeamMember.objects.filter(team_id=team_id).exists())
        self.assertEqual(list(Challenge.objects.values_list('pk', flat=True)), [self.unrelated.pk])
        self.assertEqual(Team.objects.count(), 2)
        self.assertEqual(AppUser.objects.count(), 3)
        self.assertEqual(self.away.members.count(), 1)
        self.assertEqual(self.client.get('/api/dashboard/').json()['teams'], [])
        self.assertEqual(self.client.get(f'/api/teams/{team_id}/').status_code, 404)

    def test_delete_requires_current_name_confirmation(self):
        for data in [{}, {'team_name': 'wrong'}, {'team_name': None}]:
            self.assertEqual(self.post('delete', data).status_code, 400)
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())
        self.assertEqual(Challenge.objects.count(), 3)

    def test_only_leader_can_manage_team(self):
        for user in [self.member, self.other]:
            self.client.force_login(user)
            for action in ['rename', 'delete']:
                self.assertEqual(self.post(action, {'team_name': 'Original'}).status_code, 403)
        self.client.logout()
        for action in ['rename', 'delete']:
            self.assertEqual(self.post(action, {'team_name': 'Original'}).status_code, 401)
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())

    def test_post_csrf_and_missing_team(self):
        for action in ['rename', 'delete']:
            path = f'/api/teams/{self.team.pk}/{action}/'
            self.assertEqual(self.client.get(path).status_code, 405)
            self.assertEqual(self.client.post(path, {'team_name': 'Original'}, content_type='application/json').status_code, 403)
            token = self.client.get('/api/auth/session/').json()['csrfToken']
            self.assertEqual(self.client.post(f'/api/teams/999999/{action}/', {}, content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 404)


class TeamLocationTests(TestCase):
    def setUp(self):
        from django.test import Client
        self.client = Client(enforce_csrf_checks=True)
        self.lead = AppUser.objects.create_user(username="location_lead", email="location_lead@example.com")
        self.member = AppUser.objects.create_user(username="location_member", email="location_member@example.com")
        self.team = Team.objects.create(team_name="Local Team", sport=Sport.objects.get(sport_name="Football"), leader_user=self.lead)
        self.team.members.add(self.lead, self.member)
        self.client.force_login(self.lead)

    def post(self, path, data):
        token = self.client.get('/api/auth/session/').json()['csrfToken']
        return self.client.post(path, data, content_type='application/json', HTTP_X_CSRFTOKEN=token)

    def update(self, data):
        return self.post(f'/api/teams/{self.team.pk}/location/', data)

    def test_leader_can_set_update_and_clear_location(self):
        response = self.update({'location_name': '  Riverside  ', 'latitude': '0', 'longitude': '-86.15', 'team_name': 'Ignored'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['team']['latitude'], 0)
        self.team.refresh_from_db()
        self.assertEqual(self.team.location_name, 'Riverside')
        self.assertEqual(self.team.longitude, -86.15)
        self.assertEqual(self.team.team_name, 'Local Team')
        self.assertEqual(self.team.members.count(), 2)
        self.assertEqual(self.update({'location_name': '', 'latitude': '', 'longitude': ''}).status_code, 200)
        self.team.refresh_from_db()
        self.assertIsNone(self.team.latitude)
        self.assertIsNone(self.team.longitude)

    def test_invalid_coordinates_do_not_change_team(self):
        for data in [
            {'latitude': '91', 'longitude': '0'}, {'latitude': '0', 'longitude': '-181'},
            {'latitude': '10', 'longitude': ''}, {'latitude': '', 'longitude': '10'},
            {'latitude': 'nan', 'longitude': '0'}, {'latitude': 'inf', 'longitude': '0'},
            {'latitude': 'invalid', 'longitude': '0'}, {'location_name': 'x' * 151},
        ]:
            with self.subTest(data=data):
                self.assertEqual(self.update(data).status_code, 400)
        self.team.refresh_from_db()
        self.assertIsNone(self.team.latitude)

    def test_create_team_with_optional_location(self):
        payload = {'team_name': 'New Local Team', 'sport': str(self.team.sport_id), 'location_name': 'Park', 'latitude': '39.77', 'longitude': '-86.15'}
        response = self.post('/api/teams/create/', payload)
        self.assertEqual(response.status_code, 201)
        team = Team.objects.get(pk=response.json()['team']['team_id'])
        self.assertEqual(team.latitude, 39.77)
        self.assertEqual(team.location_name, 'Park')
        self.assertEqual(self.post('/api/teams/create/', {**payload, 'latitude': '100'}).status_code, 400)
        self.assertEqual(Team.objects.count(), 2)

    def test_locations_are_available_for_discovery_and_old_teams_still_work(self):
        self.assertIsNone(self.client.get(f'/api/teams/{self.team.pk}/').json()['team']['latitude'])
        self.update({'location_name': 'Park', 'latitude': '39', 'longitude': '-86'})
        outsider = AppUser.objects.create_user(username='searcher', email='searcher@example.com')
        self.client.force_login(outsider)
        result = self.client.get('/api/teams/available/').json()['teams'][0]
        self.assertEqual((result['latitude'], result['longitude'], result['member_count']), (39, -86, 2))

    def test_location_updates_require_leader_post_and_csrf(self):
        path = f'/api/teams/{self.team.pk}/location/'
        self.assertEqual(self.client.get(path).status_code, 405)
        self.assertEqual(self.client.post(path, {}, content_type='application/json').status_code, 403)
        self.client.force_login(self.member)
        self.assertEqual(self.update({}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.update({}).status_code, 401)


class SearchOptimizationTests(TestCase):
    def setUp(self):
        self.user = AppUser.objects.create_user(username="search", email="search@example.com")
        self.leader = AppUser.objects.create_user(username="host", email="host@example.com")
        self.sport = Sport.objects.get(sport_name="Football")
        self.client.force_login(self.user)

    def team(self, name, **kwargs):
        team = Team.objects.create(team_name=name, sport=self.sport, leader_user=self.leader, **kwargs)
        team.members.add(self.leader)
        return team

    def search(self, **filters):
        return self.client.get("/api/teams/available/", filters)

    def test_combined_filters_and_membership_exclusion(self):
        chosen = self.team("Sunday Club")
        self.team("Saturday Club")
        joined = self.team("Sunday Joined")
        joined.members.add(self.user)
        oversized = self.team("Sunday Large")
        for i in range(5):
            oversized.members.add(AppUser.objects.create_user(username=f"member{i}", email=f"member{i}@example.com"))
        result = self.search(search="  SUNDAY  ", sport="Football", members="1-5").json()
        self.assertEqual([t["team_id"] for t in result["teams"]], [chosen.pk])
        self.assertEqual(result["teams"][0]["member_count"], 1)
        self.assertFalse(result["has_more"])
        self.assertEqual(len(self.search(members="6-10").json()["teams"]), 1)
        self.assertEqual(self.search(sport="Tennis").json()["teams"], [])
        self.assertEqual(self.search(search="' OR 1=1 --").json()["teams"], [])

    def test_pagination_is_bounded_and_stable_for_duplicate_names(self):
        expected = [self.team("Same name").pk for _ in range(25)]
        first, second = self.search().json(), self.search(page=2).json()
        self.assertEqual([t["team_id"] for t in first["teams"]], expected[:24])
        self.assertEqual([t["team_id"] for t in second["teams"]], expected[24:])
        self.assertTrue(first["has_more"])
        self.assertFalse(second["has_more"])
        self.assertEqual(self.search(page=3).json()["teams"], [])

    def test_distance_excludes_missing_and_far_locations(self):
        near = self.team("Near", latitude=39.77, longitude=-86.15)
        self.team("Far", latitude=40.77, longitude=-86.15)
        self.team("Unknown")
        result = self.search(radius=5, latitude=39.77, longitude=-86.15).json()
        self.assertEqual([t["team_id"] for t in result["teams"]], [near.pk])

    def test_distance_handles_date_line_and_poles(self):
        across = self.team("Across", latitude=0, longitude=-179.99)
        pole = self.team("Pole", latitude=90, longitude=170)
        result = self.search(radius=5, latitude=0, longitude=179.99).json()
        self.assertEqual([t["team_id"] for t in result["teams"]], [across.pk])
        result = self.search(radius=5, latitude=90, longitude=-170).json()
        self.assertEqual([t["team_id"] for t in result["teams"]], [pole.pk])

    def test_invalid_filters_return_400(self):
        for filters in [{"page": 0}, {"page": "abc"}, {"members": "invalid"}, {"radius": 5},
                        {"radius": "nan"}, {"latitude": "inf"}, {"latitude": 91},
                        {"longitude": -181}, {"search": "a" * 151}]:
            with self.subTest(filters=filters):
                self.assertEqual(self.search(**filters).status_code, 400)

    def test_search_query_count_does_not_grow_with_results(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.team("One")
        with CaptureQueriesContext(connection) as one:
            self.search()
        for i in range(10):
            self.team(f"Team {i}")
        with CaptureQueriesContext(connection) as many:
            self.search()
        self.assertEqual(len(one), len(many))

    def test_calendar_month_boundaries_both_directions_and_undated(self):
        home, away = self.team("Home"), self.team("Away")
        home.members.add(self.user)
        for day in ["2024-02-01", "2024-02-29", "2024-03-01", None]:
            Challenge.objects.create(challenger_team=home, challenged_team=away,
                                     sport=self.sport, requested_by=self.leader, match_date=day)
        Challenge.objects.create(challenger_team=away, challenged_team=home,
                                 sport=self.sport, requested_by=self.leader, match_date="2024-02-15")
        result = self.client.get(f"/api/teams/{home.pk}/", {"month": "2024-02"}).json()
        self.assertEqual([c["match_date"] for c in result["challenges"]], ["2024-02-01", "2024-02-15", "2024-02-29"])
        self.assertTrue(result["has_undated"])
        self.assertEqual(result["month"], "2024-02")
        for month in ["2024-13", "2024-00", "invalid", "0000-01", "2024-2"]:
            self.assertEqual(self.client.get(f"/api/teams/{home.pk}/", {"month": month}).status_code, 400)
