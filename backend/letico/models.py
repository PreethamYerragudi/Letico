from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class AppUser(AbstractUser):
    user_id = models.BigAutoField(primary_key=True)
    email = models.EmailField(unique=True)

    class Meta:
        db_table = "app_user"


class Sport(models.Model):
    sport_id = models.BigAutoField(primary_key=True)
    sport_name = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = "sport"

    def __str__(self):
        return self.sport_name


class Team(models.Model):
    team_id = models.BigAutoField(primary_key=True)
    team_name = models.CharField(max_length=150)
    location_name = models.CharField(max_length=150, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    sport = models.ForeignKey(Sport, on_delete=models.PROTECT, related_name="teams")
    leader_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="led_teams"
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="TeamMember", related_name="teams"
    )

    class Meta:
        db_table = "team"
        indexes = [
            models.Index(fields=["team_name", "team_id"], name="team_name_order_idx"),
            models.Index(fields=["sport", "team_name", "team_id"], name="team_sport_name_idx"),
            models.Index(fields=["latitude"], name="team_latitude_idx"),
        ]

    def __str__(self):
        return self.team_name


class TeamMember(models.Model):
    pk = models.CompositePrimaryKey("team_id", "user_id")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )

    class Meta:
        db_table = "team_member"


class Challenge(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    challenge_id = models.BigAutoField(primary_key=True)
    match_date = models.DateField(null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    match_timezone = models.CharField(max_length=100, default="UTC")
    venue = models.CharField(max_length=250, blank=True)
    proposed_schedule = models.JSONField(default=dict, blank=True)
    proposed_by_team = models.ForeignKey(Team, null=True, blank=True, on_delete=models.PROTECT, related_name="schedule_proposals")
    revision = models.PositiveIntegerField(default=1)
    challenger_team = models.ForeignKey(
        Team, on_delete=models.PROTECT, related_name="sent_challenges"
    )
    challenged_team = models.ForeignKey(
        Team, on_delete=models.PROTECT, related_name="received_challenges"
    )
    sport = models.ForeignKey(Sport, on_delete=models.PROTECT, related_name="challenges")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="requested_by",
        on_delete=models.PROTECT,
        related_name="requested_challenges",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)

    class Meta:
        db_table = "challenge"
        indexes = [
            models.Index(fields=["challenger_team", "status", "starts_at"], name="challenge_home_overlap_idx"),
            models.Index(fields=["challenged_team", "status", "starts_at"], name="challenge_away_overlap_idx"),
            models.Index(fields=["challenger_team", "match_date", "challenge_id"], name="challenge_sent_date_idx"),
            models.Index(fields=["challenged_team", "match_date", "challenge_id"], name="challenge_received_date_idx"),
            models.Index(fields=["challenger_team", "challenged_team", "match_date", "status"], name="challenge_duplicate_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(starts_at__isnull=True, ends_at__isnull=True)
                           | models.Q(starts_at__isnull=False, ends_at__isnull=False, ends_at__gt=models.F("starts_at"))),
                name="challenge_valid_interval",
            ),
            models.CheckConstraint(
                condition=~models.Q(challenger_team=models.F("challenged_team")),
                name="challenge_distinct_teams",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[
                    "pending", "accepted", "declined", "cancelled", "completed"
                ]),
                name="challenge_valid_status",
            ),
        ]
