# Letico backend

Run from the project root:

```sh
backend/venv/bin/python -m pip install -r backend/requirements.txt
backend/venv/bin/python backend/manage.py migrate
backend/venv/bin/python backend/manage.py runserver 127.0.0.1:8000
```

In a second terminal, start the frontend:

```sh
npm run dev --prefix frontend
```

Open the URL printed by Vite. Its `/api` proxy forwards requests to Django while preserving the browser's host for CSRF verification. Both servers must be running. A production server must similarly route `/api/` to Django on the frontend's origin; the Vite development proxy is not part of the production build.

## Accounts

- `GET /api/auth/session/`: returns the current `user` (or `null`) and a CSRF token.
- `POST /api/auth/signup/`: accepts `username`, `email`, and `password`; creates an `app_user` record and signs the player in.
- `POST /api/auth/login/`: accepts `username` and `password`; verifies Django's stored password hash and starts a session.
- `POST /api/auth/logout/`: ends the session.

POST requests use JSON and require the session endpoint's token in `X-CSRFToken`, along with browser cookies. Login failures return HTTP 401 with `{"error": "Username / password is incorrect."}`. Signup validation errors return HTTP 400. Successful responses include only the user's ID, username, and email, never a password or password hash.

Signup populates `app_user`; sessions use Django's `django_session` table. Team memberships and challenges are created only when those features are used. The homepage's team cards remain illustrative.

Run the backend tests:

```sh
backend/venv/bin/python backend/manage.py test letico
```

## Player dashboard and teams

Successful signup/login redirects the browser to `/dashboard`. Refreshing that page restores the session; visitors without a session return to the homepage. The frontend host must serve the app's `index.html` for `/dashboard` (Vite does this during development).

Authenticated endpoints:

- `GET /api/dashboard/`: the current user's teams and available sports.
- `GET /api/teams/available/`: paginated teams the user has not joined yet; see search parameters below.
- `POST /api/teams/create/`: accepts `team_name` and `sport` (the sport ID as a string); creates the team and its creator's membership in one transaction. The session user is always the leader.
- `POST /api/teams/<team_id>/join/`: adds the session user as a member. Repeated requests do not create duplicate memberships.

Teams currently allow immediate public joining. There are no invitations or approval requirements. Migration `0002_seed_sports` adds the six homepage sports without replacing existing records.

## Team pages and challenge calendar

Open **View team & calendar** on a dashboard card to visit `/teams/<team_id>`. Members and the leader can view that team's page. Only the leader can send a challenge, and opponents must play the same sport.

- `GET /api/teams/<team_id>/?month=YYYY-MM`: team details, challenges sent and received in that month, and eligible opponents for the leader. Defaults to the current month. `has_undated` indicates older challenges with no date.
- `POST /api/teams/<team_id>/challenges/`: accepts `opponent` (team ID as a string), `match_date` (`YYYY-MM-DD`), `match_time` (`HH:MM`), `match_timezone` (IANA name), `duration_minutes` (15–1440), and `venue` (up to 250 characters). All request values are strings. The server derives the requesting user and sport, requires a future start, and creates a pending challenge.

Challenges appear on both teams' calendars with their venue-local date, time, timezone, duration, opponent, direction, and status. Pending proposals become confirmed only after the other team accepts. Start/end timestamps are stored in UTC for conflict checking. Older challenges without times are preserved and can be scheduled through the open requests list. The frontend host must serve the app's `index.html` for `/teams/<team_id>` routes.

## Rename and delete teams

Team leaders see **Rename team** and **Delete team** on the team page.

- `POST /api/teams/<team_id>/rename/` accepts `team_name`, trims whitespace, and validates the 150-character limit. Memberships and challenge references are preserved.
- `POST /api/teams/<team_id>/delete/` requires `team_name` to match the current name as confirmation. It deletes the team's sent/received challenges, memberships, and team record in one transaction. Player accounts, other teams, and unrelated challenges are preserved. The browser returns to the dashboard after deletion.

Both endpoints require an authenticated team leader and CSRF protection. Deletion is permanent; the confirmation dialog explains its effects and requires typing the team's name. No schema migration is needed for these operations.

## Distance and member-count filters

Find teams combines team name, sport, member-count ranges (1–5, 6–10, 11–20, 21+), and distance limits (5, 10, 25, 50, 100 miles). Filters run on the server before pagination, returning at most 24 teams per page. Distances use a great-circle estimate, not driving distance. The player's coordinates are requested only after clicking **Use my location**. Selecting a distance limit sends those coordinates as query parameters for the search; the application does not save them, though normal HTTP access logs may contain query parameters. Without a distance limit, displayed distances are calculated in the browser. Denied/unavailable location access leaves other filters usable. Geolocation requires localhost or HTTPS and browser permission.

Teams have optional `location_name`, `latitude`, and `longitude` columns, added by migration `0004`. Leaders can set their public playing venue during creation or through **Edit location** on the team page, using their current position while at the venue. Saving this form publishes the team's venue coordinates to signed-in players for discovery. Old teams retain null coordinates and remain visible unless a distance filter is active.

`POST /api/teams/<team_id>/location/` accepts string-valued `location_name`, `latitude`, and `longitude`, requires the authenticated leader and CSRF, validates paired coordinates and geographic bounds, and allows clearing both coordinates with empty strings. Creating a team supports the same optional fields.

Filter logic tests: `node --test frontend/src/teamFilters.test.js`.


## Indexed search and calendar queries

Apply migration `0005` with `backend/venv/bin/python backend/manage.py migrate`.

Team discovery accepts optional `search` (case-insensitive substring), `sport`
(sport name), `members` (`1-5`, `6-10`, `11-20`, `21+`), `radius` (0.1–100 miles),
`latitude`, `longitude`, and `page` (starting at 1). A radius requires valid
coordinates. Invalid filters return HTTP 400. Results contain `teams`, `page`,
and `has_more`; 24 rows plus one lookahead avoid a separate total-count query.
The UI debounces searches by 250 ms, cancels obsolete requests, and resets the
page when filters change. Ordering is always team name then team ID.

Member totals use an indexed correlated membership count, avoiding grouping
all team columns and preserving full counts when excluding joined teams.
Distance queries first restrict the indexed latitude to a bounding band, then
apply the great-circle distance formula in SQL, including date-line/pole cases.

New indexes and the queries they support:

- `team_name_order_idx (team_name, team_id)`: ordered team discovery.
- `team_sport_name_idx (sport_id, team_name, team_id)`: sport-filtered discovery
  and the alphabetically ordered opponent selector.
- `team_latitude_idx (latitude)`: distance-search bounding band.
- `challenge_sent_date_idx (challenger_team_id, match_date, challenge_id)` and
  `challenge_received_date_idx (challenged_team_id, match_date, challenge_id)`:
  calendar queries restricted to the selected month, and undated existence checks.
- `challenge_duplicate_idx (challenger_team_id, challenged_team_id, match_date, status)`:
  active-challenge existence checks, which now use `exists()` instead of fetching a row.

These changes reduce rows scanned/transferred for the main screens, but are not
an assertion that every query is optimal at every scale. Substring search still
cannot seek through an ordinary B-tree name index; member ranges require counts;
deep offset pages still visit earlier results; combining sent/received calendars
may still require a sort. Revisit full-text search, cursor pagination, or spatial
indexes if realistic production measurements justify them.


## Match responses, rescheduling and conflicts

Migration `0006` adds start/end timestamps, timezone, venue, proposal data,
revision numbers, an interval constraint, and indexes for overlap queries.
Existing records retain their dates and statuses, with no invented start times.
They must receive a complete schedule proposal before acceptance.

`POST /api/teams/<team_id>/challenges/<challenge_id>/actions/` accepts string
`action` and `revision` values. Use the revision returned by the latest team
response. All actions require login, CSRF, and leadership of the specified
participating team. Stale revisions and scheduling conflicts return HTTP 409;
the client reloads the match so the leader can review the updated details.

- `accept`: only the team opposite the latest proposer can accept. It checks
  availability again, applies the schedule, and marks the match accepted.
- `decline`: the opposite team rejects a pending challenge. For a reschedule
  of an accepted match, it rejects only the change and retains the booking.
- `cancel`: either leader cancels the entire pending/accepted future match,
  clears any proposal, and releases its confirmed time slot.
- `reschedule`: either leader proposes a complete schedule (same fields as
  creation, except opponent). A counterproposal changes who must respond.
  An accepted match keeps its original time/venue and reserves that time until
  the new proposal is accepted. Proposals themselves do not reserve time.
- `withdraw`: the proposing leader removes the outstanding schedule change;
  the original invitation or confirmed booking remains.

Declined, cancelled, and completed matches cannot be reopened by these actions.
Matches that have already started cannot be changed. Either leader can cancel
an older unscheduled active challenge. `open_requests` includes pending offers,
reschedule proposals, and unscheduled active matches across calendar months.

The interval is `[start, end)`: a match may start exactly when another ends.
Overlap checks consider both teams' accepted matches, including overnight
matches and matches entered in different timezones. New proposals are checked
against existing bookings and are checked again on acceptance. The existing
one-active-challenge-per-pair-per-local-date rule now includes reverse
invitations and proposed dates. Venue is an agreed text address; this does not
reserve a physical facility or detect unrelated teams using the same facility.

Scheduling writes acquire team locks in sorted ID order before reading booking
state. A no-op team UPDATE takes the SQLite writer lock (SELECT FOR UPDATE is
not effective there), and takes row locks on databases supporting them. The
checks and mutation share one atomic transaction. Concurrent SQLite lock
contention returns a retryable 409. Direct database writes bypass the service
rules; all application scheduling mutations must use this transaction path.

Timezone names are validated using Python's IANA timezone database. Skipped or
ambiguous daylight-saving local times are rejected with a request to choose
another time. The runtime needs system timezone data (or the Python `tzdata`
package). Duration is elapsed minutes, even across a DST transition.

Validation includes permission/status transitions, stale proposals, DST gaps
and folds, cross-timezone overnight overlaps, adjacent intervals, legacy data,
and simultaneous duplicate submissions/overlapping acceptances. Browser UI
verification remains unavailable because the desktop browser connector could
not attach under its current network policy.
