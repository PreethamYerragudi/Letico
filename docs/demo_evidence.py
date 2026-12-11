"""Read-only evidence for the recorded demo. Run from any working directory.

backend/venv/bin/python docs/demo_evidence.py security
Sections: security, sport, calendar, overlap, duplicate, isolation, inventory.
No application records are created, changed or displayed.
"""
import argparse
import calendar
import os
from pathlib import Path
import sys
from datetime import timedelta

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / 'backend' / 'db.sqlite3').is_file():
    raise SystemExit('The local database is missing. Set up the application first.')
sys.path.insert(0, str(ROOT / 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

import django

django.setup()
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from letico.models import Challenge, Team
from letico.team_views import team_query


def plan(label, query):
    print(label)
    print(query.explain())


def run(section):
    connection.ensure_connection()
    # Connection-local safeguard: even accidental writes in this process fail.
    with connection.cursor() as cursor:
        cursor.execute('PRAGMA query_only = ON')
    if section == 'security':
        query = Team.objects.filter(team_name__icontains="' OR 1=1 --").values('team_id')
        sql, parameters = query.query.sql_with_params()
        print('SQL template:')
        print(sql)
        print('\nSeparately bound parameters:')
        print(repr(parameters))
        print('\nMatches for this literal search:', query.count())
    elif section == 'sport':
        plan('Find teams filtered by sport; membership count and stable ordering:',
             team_query().filter(sport__sport_name='Football')[:25])
    elif section == 'calendar':
        today = timezone.localdate()
        start = today.replace(day=1)
        end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
        print('Illustrative team ID: 1. EXPLAIN does not require a matching record.')
        plan('Calendar: both team directions, restricted to this month:',
             Challenge.objects.filter(
                 Q(challenger_team_id=1, match_date__range=(start, end))
                 | Q(challenged_team_id=1, match_date__range=(start, end))
             ).select_related('challenger_team', 'challenged_team').order_by('match_date', 'challenge_id'))
    elif section == 'overlap':
        start = timezone.now() + timedelta(days=7)
        end = start + timedelta(minutes=90)
        plan('Conflict check for two illustrative team IDs:', Challenge.objects.filter(
            Q(challenger_team_id__in=[1, 2], status='accepted', starts_at__lt=end, ends_at__gt=start)
            | Q(challenged_team_id__in=[1, 2], status='accepted', starts_at__lt=end, ends_at__gt=start)
        ))
    elif section == 'duplicate':
        day = (timezone.now() + timedelta(days=7)).date().isoformat()
        pair = Q(challenger_team_id=1, challenged_team_id=2) | Q(challenger_team_id=2, challenged_team_id=1)
        plan('Duplicate check, including reverse invitations and proposed dates:',
             Challenge.objects.filter(pair, status__in=['pending', 'accepted']).filter(
                 Q(match_date=day) | Q(proposed_schedule__match_date=day)))
    elif section == 'isolation':
        print('Database backend:', connection.vendor)
        print('Django autocommit outside atomic():', connection.get_autocommit())
        print('Configured transaction mode:', connection.transaction_mode or 'default BEGIN (deferred)')
        with connection.cursor() as cursor:
            for name in ['journal_mode', 'read_uncommitted', 'foreign_keys']:
                cursor.execute(f'PRAGMA {name}')  # Fixed internal allowlist, never user SQL.
                print(f'{name}:', cursor.fetchone()[0])
        print('The scheduling UPDATE acquires the writer lock before checking availability.')
    elif section == 'inventory':
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
            tables = [row[0] for row in cursor.fetchall()]
            for table in tables:
                quoted = connection.ops.quote_name(table)
                cursor.execute(f'PRAGMA table_info({quoted})')
                primary = sorted((row[5], row[1]) for row in cursor.fetchall() if row[5])
                print(f'\n{table} — primary key: {", ".join(column for _, column in primary)}')
                cursor.execute(f'PRAGMA index_list({quoted})')
                indexes = cursor.fetchall()
                for _, name, unique, origin, partial in indexes:
                    cursor.execute(f'PRAGMA index_info({connection.ops.quote_name(name)})')
                    columns = ', '.join(row[2] or '<expression>' for row in cursor.fetchall())
                    print(f'  {name}: ({columns}); unique={bool(unique)}; origin={origin}; partial={bool(partial)}')
        print('\nSQLite integer primary keys use rowid storage and may have no separate index entry.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('section', choices=['security', 'sport', 'calendar', 'overlap', 'duplicate', 'isolation', 'inventory'])
    run(parser.parse_args().section)
