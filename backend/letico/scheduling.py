"""Validated match schedules and serialized scheduling writes."""
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django import forms
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import Challenge, Team


class ScheduleError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


class ScheduleForm(forms.Form):
    match_date = forms.DateField(input_formats=["%Y-%m-%d"])
    match_time = forms.TimeField(input_formats=["%H:%M"])
    match_timezone = forms.CharField(max_length=100)
    duration_minutes = forms.IntegerField(min_value=15, max_value=1440)
    venue = forms.CharField(max_length=250)

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        try:
            zone = ZoneInfo(data["match_timezone"])
        except (ZoneInfoNotFoundError, ValueError):
            raise forms.ValidationError("Choose a valid IANA timezone, such as America/Indiana/Indianapolis.")
        local = datetime.combine(data["match_date"], data["match_time"])
        candidates = set()
        try:
            for fold in (0, 1):
                utc = local.replace(tzinfo=zone, fold=fold).astimezone(dt_timezone.utc)
                if utc.astimezone(zone).replace(tzinfo=None) == local:
                    candidates.add(utc)
        except OverflowError:
            raise forms.ValidationError("Choose a date within the supported range.")
        if len(candidates) != 1:
            raise forms.ValidationError("This local time is skipped or repeated by daylight saving. Choose another time.")
        start = candidates.pop()
        if start <= timezone.now():
            raise forms.ValidationError("Choose a start time in the future.")
        try:
            end = start + timedelta(minutes=data["duration_minutes"])
        except OverflowError:
            raise forms.ValidationError("Choose a date within the supported range.")
        data["schedule"] = {
            "match_date": data["match_date"].isoformat(),
            "match_time": data["match_time"].strftime("%H:%M"),
            "match_timezone": data["match_timezone"],
            "duration_minutes": data["duration_minutes"],
            "venue": data["venue"],
            "starts_at": start.isoformat(), "ends_at": end.isoformat(),
        }
        return data


def form_error(form):
    return " ".join(str(message) for messages in form.errors.values() for message in messages)


def stored_schedule(challenge):
    if challenge.starts_at is None:
        return None
    local = challenge.starts_at.astimezone(ZoneInfo(challenge.match_timezone))
    return {
        "match_date": local.date().isoformat(), "match_time": local.strftime("%H:%M"),
        "match_timezone": challenge.match_timezone, "venue": challenge.venue,
        "duration_minutes": int((challenge.ends_at - challenge.starts_at).total_seconds() / 60),
        "starts_at": challenge.starts_at.isoformat(), "ends_at": challenge.ends_at.isoformat(),
    }


def apply_schedule(challenge, schedule):
    challenge.match_date = date.fromisoformat(schedule["match_date"])
    challenge.starts_at = datetime.fromisoformat(schedule["starts_at"])
    challenge.ends_at = datetime.fromisoformat(schedule["ends_at"])
    challenge.match_timezone = schedule["match_timezone"]
    challenge.venue = schedule["venue"]


@contextmanager
def locked_teams(team_ids):
    """Acquire locks BEFORE any transactional reads (including on SQLite).

    SQLite SELECT FOR UPDATE is a no-op. A no-op UPDATE takes its writer lock;
    databases with row locks lock each team in deterministic order. All create,
    respond and reschedule operations must enter here before checking conflicts.
    """
    with transaction.atomic():
        for team_id in sorted(set(team_ids)):
            if not Team.objects.filter(pk=team_id).update(team_name=F("team_name")):
                raise ScheduleError("A team no longer exists.", 404)
        yield


def check_schedule(challenge, schedule):
    start, end = datetime.fromisoformat(schedule["starts_at"]), datetime.fromisoformat(schedule["ends_at"])
    if start <= timezone.now():
        raise ScheduleError("This proposal has already started. Propose a future time.")
    teams = [challenge.challenger_team_id, challenge.challenged_team_id]
    # Half-open intervals permit one match to start exactly when another ends.
    conflicts = Challenge.objects.exclude(pk=challenge.pk).filter(
        Q(challenger_team_id__in=teams, status="accepted", starts_at__lt=end, ends_at__gt=start)
        | Q(challenged_team_id__in=teams, status="accepted", starts_at__lt=end, ends_at__gt=start)
    )
    if conflicts.exists():
        raise ScheduleError("One of these teams already has a confirmed match during that time.")
    # Preserve the application's one-active-challenge-per-opponent/day rule,
    # including reverse invitations and outstanding reschedule proposals.
    pair = (Q(challenger_team_id=teams[0], challenged_team_id=teams[1])
            | Q(challenger_team_id=teams[1], challenged_team_id=teams[0]))
    duplicates = Challenge.objects.exclude(pk=challenge.pk).filter(pair, status__in=["pending", "accepted"])
    if duplicates.filter(Q(match_date=schedule["match_date"]) | Q(proposed_schedule__match_date=schedule["match_date"])).exists():
        raise ScheduleError("There is already an active challenge between these teams on that date.")
