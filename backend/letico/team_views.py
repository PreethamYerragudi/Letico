from functools import wraps
import math

from django import forms
from django.db import transaction
from django.db.models import Count, F, IntegerField, OuterRef, Subquery
from django.db.models.functions import ASin, Coalesce, Cos, Greatest, Least, Power, Radians, Sin, Sqrt
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import Sport, Team, TeamMember
from .views import read_payload


def account_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Please log in to continue."}, status=401)
        return view(request, *args, **kwargs)
    return wrapped


def team_data(team, user):
    return {
        "team_id": team.pk,
        "team_name": team.team_name,
        "sport": team.sport.sport_name,
        "leader": team.leader_user.username,
        "is_leader": team.leader_user_id == user.pk,
        "member_count": team.member_count,
        "location_name": team.location_name,
        "latitude": team.latitude,
        "longitude": team.longitude,
    }


def team_query():
    # Count via the membership index without grouping/sorting the entire team
    # result. Each team/user pair is unique, so DISTINCT is unnecessary.
    memberships = TeamMember.objects.filter(team_id=OuterRef("pk")).order_by().values("team_id").annotate(total=Count("user_id")).values("total")
    return Team.objects.select_related("sport", "leader_user").annotate(
        member_count=Coalesce(Subquery(memberships, output_field=IntegerField()), 0)
    ).order_by("team_name", "team_id")


class TeamLocationForm(forms.ModelForm):
    latitude = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitude = forms.FloatField(required=False, min_value=-180, max_value=180)

    class Meta:
        model = Team
        fields = ("location_name", "latitude", "longitude")

    def clean(self):
        data = super().clean()
        latitude, longitude = data.get("latitude"), data.get("longitude")
        if (latitude is None) != (longitude is None):
            raise forms.ValidationError("Provide both latitude and longitude, or clear the location.")
        return data


class CreateTeamForm(TeamLocationForm):
    class Meta:
        model = Team
        fields = ("team_name", "sport", "location_name", "latitude", "longitude")


@never_cache
@require_GET
@account_required
def dashboard_view(request):
    teams = team_query().filter(pk__in=request.user.teams.values("pk"))
    return JsonResponse({
        "teams": [team_data(team, request.user) for team in teams],
        "sports": list(Sport.objects.order_by("sport_name").values("sport_id", "sport_name")),
    })


class TeamSearchForm(forms.Form):
    search = forms.CharField(required=False, max_length=150)
    sport = forms.CharField(required=False, max_length=100)
    members = forms.ChoiceField(required=False, choices=[(value, value) for value in ("", "1-5", "6-10", "11-20", "21+")])
    radius = forms.FloatField(required=False, min_value=0.1, max_value=100)
    latitude = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitude = forms.FloatField(required=False, min_value=-180, max_value=180)
    page = forms.IntegerField(required=False, min_value=1, max_value=1000000)

    def clean(self):
        data = super().clean()
        if data.get("radius") is not None and (data.get("latitude") is None or data.get("longitude") is None):
            raise forms.ValidationError("Choose your location before filtering by distance.")
        return data


@never_cache
@require_GET
@account_required
def available_teams_view(request):
    form = TeamSearchForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"error": " ".join(str(message) for messages in form.errors.values() for message in messages)}, status=400)
    filters = form.cleaned_data
    teams = team_query().exclude(pk__in=request.user.teams.values("pk"))
    if filters["search"]:
        teams = teams.filter(team_name__icontains=filters["search"])
    if filters["sport"]:
        teams = teams.filter(sport__sport_name=filters["sport"])
    ranges = {"1-5": (1, 5), "6-10": (6, 10), "11-20": (11, 20), "21+": (21, None)}
    if filters["members"]:
        minimum, maximum = ranges[filters["members"]]
        teams = teams.filter(member_count__gte=minimum)
        if maximum is not None:
            teams = teams.filter(member_count__lte=maximum)
    if filters["radius"] is not None:
        latitude, longitude, radius = filters["latitude"], filters["longitude"], filters["radius"]
        # An indexed latitude band cheaply excludes distant teams before exact
        # great-circle distance. It also works across the date line and poles.
        delta = math.degrees(radius / 3958.7613)
        teams = teams.filter(latitude__gte=max(-90, latitude - delta), latitude__lte=min(90, latitude + delta), longitude__isnull=False)
        haversine = (Power(Sin(Radians(F("latitude") - latitude) / 2.0), 2.0)
                     + math.cos(math.radians(latitude)) * Cos(Radians("latitude"))
                     * Power(Sin(Radians(F("longitude") - longitude) / 2.0), 2.0))
        teams = teams.alias(distance=7917.5226 * ASin(Sqrt(Least(1.0, Greatest(0.0, haversine))))).filter(distance__lte=radius)
    page = filters["page"] or 1
    page_size = 24
    # Fetch one extra row instead of running an expensive total-count query.
    rows = list(teams[(page - 1) * page_size:page * page_size + 1])
    return JsonResponse({
        "teams": [team_data(team, request.user) for team in rows[:page_size]],
        "page": page, "has_more": len(rows) > page_size,
    })

@never_cache
@require_POST
@account_required
def create_team_view(request):
    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Please provide a team name and sport."}, status=400)
    form = CreateTeamForm(data)
    if not form.is_valid():
        return JsonResponse({"error": " ".join(
            str(message) for messages in form.errors.values() for message in messages
        )}, status=400)
    with transaction.atomic():
        team = form.save(commit=False)
        team.leader_user = request.user
        team.save()
        TeamMember.objects.create(team=team, user=request.user)
    return JsonResponse({"team": team_data(team_query().get(pk=team.pk), request.user)}, status=201)


@never_cache
@require_POST
@account_required
def join_team_view(request, team_id):
    try:
        team = Team.objects.get(pk=team_id)
    except Team.DoesNotExist:
        return JsonResponse({"error": "This team is no longer available."}, status=404)
    _, created = TeamMember.objects.get_or_create(team=team, user=request.user)
    return JsonResponse({"team": team_data(team_query().get(pk=team.pk), request.user)}, status=201 if created else 200)


class RenameTeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ("team_name",)


@never_cache
@require_POST
@account_required
def rename_team_view(request, team_id):
    try:
        team = Team.objects.get(pk=team_id)
    except Team.DoesNotExist:
        return JsonResponse({"error": "Team not found."}, status=404)
    if team.leader_user_id != request.user.pk:
        return JsonResponse({"error": "Only the team leader can rename this team."}, status=403)
    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Please provide a valid team name."}, status=400)
    form = RenameTeamForm(data, instance=team)
    if not form.is_valid():
        return JsonResponse({"error": " ".join(
            str(message) for messages in form.errors.values() for message in messages
        )}, status=400)
    team.team_name = form.cleaned_data["team_name"]
    team.save(update_fields=["team_name"])
    return JsonResponse({"team": team_data(team_query().get(pk=team.pk), request.user)})


@never_cache
@require_POST
@account_required
def delete_team_view(request, team_id):
    from django.db.models import Q
    from .models import Challenge

    with transaction.atomic():
        try:
            team = Team.objects.select_for_update().get(pk=team_id)
        except Team.DoesNotExist:
            return JsonResponse({"error": "Team not found."}, status=404)
        if team.leader_user_id != request.user.pk:
            return JsonResponse({"error": "Only the team leader can delete this team."}, status=403)
        data = read_payload(request)
        if data is None or data.get("team_name") != team.team_name:
            return JsonResponse({"error": "Enter the current team name to confirm deletion."}, status=400)
        # Challenges protect their team references; remove only this team's fixtures first.
        Challenge.objects.filter(Q(challenger_team=team) | Q(challenged_team=team)).delete()
        team.delete()
    return JsonResponse({"deleted": True})


@never_cache
@require_POST
@account_required
def update_team_location_view(request, team_id):
    try:
        team = Team.objects.get(pk=team_id)
    except Team.DoesNotExist:
        return JsonResponse({"error": "Team not found."}, status=404)
    if team.leader_user_id != request.user.pk:
        return JsonResponse({"error": "Only the team leader can update its location."}, status=403)
    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Please provide a valid team location."}, status=400)
    form = TeamLocationForm(data, instance=team)
    if not form.is_valid():
        return JsonResponse({"error": " ".join(str(message) for messages in form.errors.values() for message in messages)}, status=400)
    team = form.save(commit=False)
    team.save(update_fields=["location_name", "latitude", "longitude"])
    return JsonResponse({"team": team_data(team_query().get(pk=team.pk), request.user)})
