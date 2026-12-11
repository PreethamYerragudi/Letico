import calendar
from datetime import date

from django import forms
from django.db import OperationalError
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import Challenge, Team
from .team_views import account_required, team_data, team_query
from .views import read_payload
from .scheduling import (ScheduleError, ScheduleForm, apply_schedule, check_schedule,
                         form_error, locked_teams, stored_schedule)


def challenge_data(challenge, team):
    outgoing = challenge.challenger_team_id == team.pk
    opponent = challenge.challenged_team if outgoing else challenge.challenger_team
    return {
        "challenge_id": challenge.pk,
        "opponent": opponent.team_name,
        "opponent_id": opponent.pk,
        "match_date": challenge.match_date.isoformat() if challenge.match_date else None,
        "status": challenge.status,
        "direction": "Sent" if outgoing else "Received",
        "schedule": stored_schedule(challenge),
        "proposed_schedule": challenge.proposed_schedule or None,
        "proposal_from_us": (challenge.proposed_by_team_id or challenge.challenger_team_id) == team.pk,
        "revision": challenge.revision,
        "can_change": challenge.status in ["pending", "accepted"] and (challenge.starts_at is None or challenge.starts_at > timezone.now()),
    }


@never_cache
@require_GET
@account_required
def team_detail_view(request, team_id):
    try:
        team = team_query().get(pk=team_id)
    except Team.DoesNotExist:
        return JsonResponse({"error": "Team not found."}, status=404)
    is_leader = team.leader_user_id == request.user.pk
    if not is_leader and not team.members.filter(pk=request.user.pk).exists():
        return JsonResponse({"error": "Join this team to view its page."}, status=403)
    challenges = Challenge.objects.filter(
        Q(challenger_team=team) | Q(challenged_team=team)
    )
    has_undated = challenges.filter(match_date__isnull=True).exists()
    open_requests = challenges.filter(status__in=["pending", "accepted"]).filter(
        Q(status="pending") | ~Q(proposed_schedule={}) | Q(starts_at__isnull=True)
    ).select_related("challenger_team", "challenged_team").order_by("match_date", "challenge_id")
    month = request.GET.get("month", timezone.localdate().strftime("%Y-%m"))
    try:
        if len(month) != 7 or month[4] != "-":
            raise ValueError
        year, month_number = map(int, month.split("-"))
        start = date(year, month_number, 1)
        end = date(year, month_number, calendar.monthrange(year, month_number)[1])
    except (ValueError, TypeError):
        return JsonResponse({"error": "Provide a valid month (YYYY-MM)."}, status=400)
    # Keep the date range inside each OR branch so SQLite can use both
    # (team, date) indexes rather than scanning all challenges for each team.
    challenges = Challenge.objects.filter(
        Q(challenger_team=team, match_date__range=(start, end))
        | Q(challenged_team=team, match_date__range=(start, end))
    ).select_related("challenger_team", "challenged_team").order_by("match_date", "challenge_id")
    opponents = Team.objects.filter(sport_id=team.sport_id).exclude(pk=team.pk).order_by("team_name", "team_id")
    return JsonResponse({
        "team": team_data(team, request.user),
        "opponents": list(opponents.values("team_id", "team_name")) if is_leader else [],
        "challenges": [challenge_data(challenge, team) for challenge in challenges],
        "today": timezone.localdate().isoformat(),
        "has_undated": has_undated,
        "open_requests": [challenge_data(item, team) for item in open_requests],
        "month": month,
    })


class ChallengeForm(ScheduleForm):
    opponent = forms.ModelChoiceField(queryset=Team.objects.none())

    def __init__(self, team, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["opponent"].queryset = Team.objects.filter(sport_id=team.sport_id).exclude(pk=team.pk)


def scheduling_error(error):
    if isinstance(error, ScheduleError):
        return JsonResponse({"error": str(error)}, status=error.status)
    if "locked" in str(error).lower() or "deadlock" in str(error).lower():
        return JsonResponse({"error": "Another scheduling change is in progress. Refresh and try again."}, status=409)
    raise error


@never_cache
@require_POST
@account_required
def create_challenge_view(request, team_id):
    try:
        team = Team.objects.get(pk=team_id)
    except Team.DoesNotExist:
        return JsonResponse({"error": "Team not found."}, status=404)
    if team.leader_user_id != request.user.pk:
        return JsonResponse({"error": "Only the team leader can send challenges."}, status=403)
    data = read_payload(request)
    form = ChallengeForm(team, data if data is not None else {})
    if not form.is_valid():
        return JsonResponse({"error": form_error(form)}, status=400)
    opponent = form.cleaned_data["opponent"]
    try:
        with locked_teams([team.pk, opponent.pk]):
            team.refresh_from_db()
            opponent.refresh_from_db()
            if team.leader_user_id != request.user.pk:
                raise ScheduleError("Only the team leader can send challenges.", 403)
            if team.sport_id != opponent.sport_id:
                raise ScheduleError("Choose an opponent playing the same sport.", 400)
            challenge = Challenge(challenger_team=team, challenged_team=opponent,
                                  sport_id=team.sport_id, requested_by=request.user,
                                  proposed_by_team=team)
            schedule = form.cleaned_data["schedule"]
            check_schedule(challenge, schedule)
            apply_schedule(challenge, schedule)
            challenge.save()
    except (ScheduleError, OperationalError) as error:
        return scheduling_error(error)
    return JsonResponse({"challenge": challenge_data(challenge, team)}, status=201)


class ChallengeActionForm(forms.Form):
    action = forms.ChoiceField(choices=[(a, a) for a in ("accept", "decline", "cancel", "reschedule", "withdraw")])
    revision = forms.IntegerField(min_value=1)


@never_cache
@require_POST
@account_required
def challenge_action_view(request, team_id, challenge_id):
    try:
        snapshot = Challenge.objects.select_related("challenger_team", "challenged_team").get(pk=challenge_id)
    except Challenge.DoesNotExist:
        return JsonResponse({"error": "Challenge not found."}, status=404)
    if team_id not in (snapshot.challenger_team_id, snapshot.challenged_team_id):
        return JsonResponse({"error": "Challenge not found for this team."}, status=404)
    team = snapshot.challenger_team if team_id == snapshot.challenger_team_id else snapshot.challenged_team
    if team.leader_user_id != request.user.pk:
        return JsonResponse({"error": "Only the team leader can manage matches."}, status=403)
    data = read_payload(request)
    form = ChallengeActionForm(data if data is not None else {})
    if not form.is_valid():
        return JsonResponse({"error": form_error(form)}, status=400)
    action = form.cleaned_data["action"]
    schedule_form = ScheduleForm(data) if action == "reschedule" else None
    if schedule_form is not None and not schedule_form.is_valid():
        return JsonResponse({"error": form_error(schedule_form)}, status=400)
    try:
        with locked_teams([snapshot.challenger_team_id, snapshot.challenged_team_id]):
            challenge = Challenge.objects.select_related("challenger_team", "challenged_team").get(pk=challenge_id)
            team.refresh_from_db()
            if team.leader_user_id != request.user.pk:
                raise ScheduleError("Only the team leader can manage matches.", 403)
            if challenge.revision != form.cleaned_data["revision"]:
                raise ScheduleError("This match changed. Review the latest details before responding.")
            if challenge.status not in ["pending", "accepted"]:
                raise ScheduleError("This challenge is no longer active.")
            if challenge.starts_at is not None and challenge.starts_at <= timezone.now():
                raise ScheduleError("A match that has already started cannot be changed.")
            proposer = challenge.proposed_by_team_id or challenge.challenger_team_id
            has_proposal = bool(challenge.proposed_schedule)
            if action in ["accept", "decline"]:
                if team_id == proposer:
                    raise ScheduleError("Only the other team can respond to this proposal.", 403)
                if challenge.status == "accepted" and not has_proposal:
                    raise ScheduleError("There is no pending proposal to respond to.")
                if action == "accept":
                    schedule = challenge.proposed_schedule or stored_schedule(challenge)
                    if not schedule:
                        raise ScheduleError("Propose a time, timezone and venue before accepting this older challenge.")
                    check_schedule(challenge, schedule)
                    apply_schedule(challenge, schedule)
                    challenge.status = "accepted"
                elif challenge.status == "pending":
                    challenge.status = "declined"
                challenge.proposed_schedule = {}
                challenge.proposed_by_team = None
            elif action == "cancel":
                challenge.status = "cancelled"
                challenge.proposed_schedule = {}
                challenge.proposed_by_team = None
            elif action == "withdraw":
                if not has_proposal or team_id != proposer:
                    raise ScheduleError("Only the proposing team can withdraw its reschedule request.", 403)
                challenge.proposed_schedule = {}
                # Restore the original invitation's responding side if pending.
                challenge.proposed_by_team_id = challenge.challenger_team_id if challenge.status == "pending" else None
            else:
                schedule = schedule_form.cleaned_data["schedule"]
                check_schedule(challenge, schedule)
                challenge.proposed_schedule = schedule
                challenge.proposed_by_team = team
            challenge.revision += 1
            challenge.save()
    except Challenge.DoesNotExist:
        return JsonResponse({"error": "Challenge no longer exists."}, status=404)
    except (ScheduleError, OperationalError) as error:
        return scheduling_error(error)
    return JsonResponse({"challenge": challenge_data(challenge, team)})
