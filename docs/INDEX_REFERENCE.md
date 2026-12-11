# Letico index reference for the final demo

Verified against the local SQLite schema after migrations 0005 and 0006. The SQL below illustrates query patterns; Django generates and parameterizes the actual SQL. `?` means a bound value. A useful index is not guaranteed to be selected for every query or dataset.

## Eight custom indexes — show this table during the video

| Index and ordered columns | Query pattern benefiting from it | Screen / operation and code |
|---|---|---|
| `team_name_order_idx` — `(team_name, team_id)` | `SELECT ... FROM team ORDER BY team_name, team_id LIMIT 25` | Stable ordering for paginated Find teams and dashboard results; `team_views.py:39`, `:100`. Other filters can change the plan. Does not provide an efficient seek for `%substring%`. |
| `team_sport_name_idx` — `(sport_id, team_name, team_id)` | `SELECT ... FROM team WHERE sport_id=? ORDER BY team_name, team_id` | Find teams sport filter and same-sport challenge opponent selector; `team_views.py:109`, `challenge_views.py:70`. Equality on the leading column makes subsequent name ordering useful. |
| `team_latitude_idx` — `(latitude)` | `SELECT ... FROM team WHERE latitude BETWEEN ? AND ?` | Find teams distance filter, `team_views.py:116`. Narrows a latitude band before the exact great-circle distance calculation. Not a full spatial index. |
| `challenge_sent_date_idx` — `(challenger_team_id, match_date, challenge_id)` | `SELECT ... FROM challenge WHERE challenger_team_id=? AND match_date BETWEEN ? AND ?` | Sent matches in the selected calendar month, `challenge_views.py:66`. |
| `challenge_received_date_idx` — `(challenged_team_id, match_date, challenge_id)` | `SELECT ... FROM challenge WHERE challenged_team_id=? AND match_date BETWEEN ? AND ?` | Received matches in the selected calendar month, `challenge_views.py:66`. SQLite combines these two indexed branches, then sorts their results. |
| `challenge_home_overlap_idx` — `(challenger_team_id, status, starts_at)` | `SELECT 1 FROM challenge WHERE challenger_team_id IN (?,?) AND status='accepted' AND starts_at<? AND ends_at>? LIMIT 1` | Scheduling conflict validation during creation, rescheduling, and acceptance, `scheduling.py:109`. Index narrows team/status/start time; end time remains an additional condition. |
| `challenge_away_overlap_idx` — `(challenged_team_id, status, starts_at)` | Same overlap query, filtering `challenged_team_id` | The other team direction of conflict checking; prevents a conflict regardless of which team originally sent the invitation. |
| `challenge_duplicate_idx` — `(challenger_team_id, challenged_team_id, match_date, status)` | `SELECT 1 FROM challenge WHERE challenger_team_id=? AND challenged_team_id=? AND match_date=? AND status IN ('pending','accepted') LIMIT 1` | Exact duplicate-check pattern. Current `scheduling.py:117` broadens it to reverse invitations and JSON proposed dates. **The full current query was observed choosing single-column team indexes instead.** Do not claim this index covers the entire current query or indexes the JSON proposal. |

Definitions: [models.py:41](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/models.py:41) and [models.py:96](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/models.py:96). Schema changes: migrations `0005` and `0006`.

## Application primary keys

SQLite's single-column integer primary keys use rowid storage; they do not appear as separate indexes in `PRAGMA index_list`.

| Table / key | Query benefiting | Current use |
|---|---|---|
| `app_user(user_id)` | `SELECT ... FROM app_user WHERE user_id=?` | Session user restoration and team-to-leader joins. |
| `sport(sport_id)` | `SELECT ... FROM sport WHERE sport_id=?` | Team form sport validation and team-to-sport joins. |
| `team(team_id)` | `SELECT ... FROM team WHERE team_id=?` | Team page, join/rename/delete/location actions, and scheduling locks. |
| `challenge(challenge_id)` | `SELECT ... FROM challenge WHERE challenge_id=?` | `challenge_action_view`, `challenge_views.py:143` and `:161`; retrieves the match being accepted, declined, cancelled or rescheduled. |
| `team_member(team_id, user_id)` | `SELECT 1 FROM team_member WHERE team_id=? AND user_id=? LIMIT 1` | Membership authorization and idempotent joining; prevents duplicate membership. This is a separate composite index, listed below. |

## Automatic application indexes

Django creates indexes for foreign keys, and SQLite/Django create indexes for unique fields and composite primary keys.

| Actual index | Columns | Query benefiting / use |
|---|---|---|
| `sqlite_autoindex_app_user_1` | Unique `username` | `WHERE username=?`: Django authentication and username uniqueness checks. Login calls `authenticate()` in `views.py:69`. |
| `sqlite_autoindex_app_user_2` | Unique `email` | `WHERE email=?`: exact lookup and duplicate stored-value prevention. The signup `email__iexact` check in `forms.py:16` uses case-insensitive `LIKE`; the observed plan scans this index rather than seeking. Do not describe it as a case-insensitive unique constraint. |
| `sqlite_autoindex_sport_1` | Unique `sport_name` | `WHERE sport_name=?` and `ORDER BY sport_name`: Find teams sport resolution, sports selector, and sport seed migration. |
| `team_sport_id_0846fb5e` | `sport_id` | `WHERE sport_id=?`: same-sport teams. The newer composite sport/name index also supports this leading-column lookup, and is typically more useful when sorting by name. |
| `team_leader_user_id_0cfb7987` | `leader_user_id` | `WHERE leader_user_id=?`: reverse user-to-led-team lookup and related-record checks. No current user-facing report filters by leader. The join from team to leader instead benefits from the **user primary key**. |
| `sqlite_autoindex_team_member_1` | Primary key `(team_id, user_id)` | Exact membership checks and counts by `team_id`; dashboard/team cards use a correlated membership count in `team_views.py:42`. Also enforces uniqueness. |
| `team_member_team_id_26812b86` | `team_id` | `WHERE team_id=?`: memberships for a team and deletion cascades. Overlaps the leading column of the composite primary key; the optimizer can use that covering index instead for counts. |
| `team_member_user_id_9e3ae43b` | `user_id` | `SELECT team_id FROM team_member WHERE user_id=?`: dashboard's own teams and Find teams membership exclusion, `team_views.py:74`, `:105`. |
| `challenge_challenger_team_id_b0968243` | `challenger_team_id` | `WHERE challenger_team_id=?`: sent challenge retrieval, open-request/duplicate checks, and related challenge deletion. Composite indexes overlap this prefix. |
| `challenge_challenged_team_id_51414383` | `challenged_team_id` | `WHERE challenged_team_id=?`: received challenge retrieval and related challenge deletion. Composite indexes overlap this prefix. |
| `challenge_sport_id_e2e1296d` | `sport_id` | `WHERE sport_id=?`: reverse sport-to-challenge lookup and related-record checks. No current challenge report filters by sport. |
| `challenge_requested_by_c58f7753` | `requested_by` | `WHERE requested_by=?`: reverse user-to-request lookup and related-record checks. No current report filters by requesting user. |
| `challenge_proposed_by_team_id_6a9c27b4` | `proposed_by_team_id` | `WHERE proposed_by_team_id=?`: reverse proposal lookup and related-record checks. Current code reads this field from an already selected challenge; it does not search a user-facing report by this field. |

## Framework indexes — supporting inventory, not custom reports

These are installed by Django's authentication, sessions, content types, and admin components. They are not additional sports reports. Application models are not currently registered in `letico/admin.py`.

| Actual index | Columns | Query / framework purpose |
|---|---|---|
| `app_user_groups_appuser_id_group_id_3e9171d9_uniq` | Unique `(appuser_id, group_id)` | `WHERE appuser_id=? AND group_id=?`: group assignment checks; prevents duplicate assignments. |
| `app_user_groups_appuser_id_7bb08f1f` | `appuser_id` | `WHERE appuser_id=?`: groups assigned to a user. |
| `app_user_groups_group_id_e774d92c` | `group_id` | `WHERE group_id=?`: users assigned to a group. |
| `app_user_user_permissions_appuser_id_permission_id_ebb11b17_uniq` | Unique `(appuser_id, permission_id)` | Exact assignment check; prevents duplicate direct user permissions. |
| `app_user_user_permissions_appuser_id_3404e502` | `appuser_id` | `WHERE appuser_id=?`: direct permissions of a user. |
| `app_user_user_permissions_permission_id_4ef8e133` | `permission_id` | `WHERE permission_id=?`: users assigned a permission. |
| `sqlite_autoindex_auth_group_1` | Unique `name` | `WHERE name=?`: group lookup and unique group names. |
| `auth_group_permissions_group_id_permission_id_0cd325b0_uniq` | Unique `(group_id, permission_id)` | Exact group permission assignment check; prevents duplicates. |
| `auth_group_permissions_group_id_b120cbf9` | `group_id` | `WHERE group_id=?`: permissions granted to a group. |
| `auth_group_permissions_permission_id_84c5c92e` | `permission_id` | `WHERE permission_id=?`: groups holding a permission. |
| `auth_permission_content_type_id_codename_01ab375a_uniq` | Unique `(content_type_id, codename)` | `WHERE content_type_id=? AND codename=?`: permission lookup for a model. |
| `auth_permission_content_type_id_2f476e4b` | `content_type_id` | `WHERE content_type_id=?`: all permissions for a model. |
| `django_content_type_app_label_model_76bd3d3b_uniq` | Unique `(app_label, model)` | `WHERE app_label=? AND model=?`: resolve a model's content type. |
| `django_admin_log_user_id_c564eba6` | `user_id` | `WHERE user_id=?`: admin activity by user. |
| `django_admin_log_content_type_id_c4bce8eb` | `content_type_id` | `WHERE content_type_id=?`: admin activity by model type. |
| `sqlite_autoindex_django_session_1` | Primary key `session_key` | `WHERE session_key=?`: restore the logged-in browser session. |
| `django_session_expire_date_a5c62663` | `expire_date` | `WHERE expire_date<?`: expired-session cleanup; session expiration validation. |

The tables `app_user_groups`, `app_user_user_permissions`, `auth_group`, `auth_group_permissions`, `auth_permission`, `django_admin_log`, `django_content_type`, and `django_migrations` each also have an integer `id` primary key. In each table it supports `WHERE id=?` record lookup and any incoming primary-key joins. These are SQLite rowid keys rather than separate index entries. `django_migrations` has no secondary index and is used for migration bookkeeping, not an application report.

## Commands for evidence or follow-up questions

Run from the project root:

```sh
backend/venv/bin/python docs/demo_evidence.py inventory
backend/venv/bin/python docs/demo_evidence.py sport
backend/venv/bin/python docs/demo_evidence.py calendar
backend/venv/bin/python docs/demo_evidence.py overlap
backend/venv/bin/python docs/demo_evidence.py duplicate
```

The helper reports current plans, not fixed expected outputs. Query plans may change with data, statistics, SQLite versions, and query structure. `SEARCH ... USING INDEX` identifies indexed lookup; `SCAN ... USING INDEX` still visits index entries; `USE TEMP B-TREE FOR ORDER BY` means additional sorting. No elapsed-time speedup is claimed without benchmarking.
