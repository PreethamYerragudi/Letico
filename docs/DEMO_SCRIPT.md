# Letico final demo — target 7 minutes 40 seconds

**Recording limit:** use this 7–8 minute version. Only read the quoted narration aloud; the **Show** notes are directions. The index reference is a supporting handout, not additional narration. Rehearse once with a timer; aim for a calm 135–145 words per minute and keep code navigation short.

## Prepare before recording — not part of the video

1. Start the application from the project root in two terminals:

   ```sh
   backend/venv/bin/python backend/manage.py runserver 127.0.0.1:8000
   ```

   ```sh
   npm run dev --prefix frontend
   ```

2. Use the localhost URL printed by Vite. Prepare two demo users in separate browser sessions: a normal window and a private window, or separate browser profiles. Two normal tabs share login cookies and will not give you independent users.
3. Prepare two teams in the **same sport**: `Campus Strikers`, led by the first user, and `River Runners`, led by the second. Send a challenge before recording for a date at least a week in the future, at 18:00, for 90 minutes, with a timezone and a venue such as `Campus recreation field`. Leave it pending. Use the date's calendar month during the recording.
4. Have the second user's team page already open. Have the first user's dashboard in another window. Do not spend recording time signing up, typing passwords, or creating fixtures.
5. Open these editor files, with line numbers and a readable font:
   - `backend/letico/team_views.py`: lines 81, 100, 147.
   - `backend/letico/models.py`: lines 6, 41, 51, 96.
   - `backend/letico/challenge_views.py`: lines 66, 160.
   - `backend/letico/scheduling.py`: lines 88, 103.
   - `backend/letico/test_scheduling.py`: line 256.
6. Open `docs/INDEX_REFERENCE.md` in Markdown preview. It maps every local index to query patterns and explains which ones do not power a current report.
7. Have a third terminal ready at the project root. Paste the demo commands in advance or use command history. The `demo_evidence.py` helper uses a connection-local read-only safeguard and does not change records.
8. Rehearse the UI manually: browser automation verification was unavailable in this environment. Refresh the other team's page when switching users; the app does not push live updates between windows.
9. Record only the app, selected code, and terminal. Avoid showing passwords or the top of `settings.py`, which contains configuration unrelated to this demonstration.

## 0:00–0:30 — Introduce the project

**Show:** the homepage briefly, then the dashboard with an existing team.

**Say:**

> “My project is Letico, a sports team and match scheduling application. It uses a React frontend, a Django backend, and a SQLite relational database. Users can create and join teams, find teams using filters, and arrange matches with other teams.
>
> I’ll demonstrate the application briefly, then show three database concepts in my code: SQL injection protection, indexes, and transactions with concurrency control.”

## 0:30–1:05 — Show the working application

**Show:** open **Join a team**, choose the sport filter, then close the dialog. Switch to the prepared receiving team's page. Click **Accept proposal**, review the details, and confirm. Show the accepted status.

**Say:**

> “Team discovery filters results on the server and returns up to twenty-four teams per page. Each team page also has a match calendar.
>
> Here is a pending challenge with a date, time, timezone, duration, and venue. As the receiving team’s leader, I can accept it. It now becomes a confirmed match. Leaders can also decline, cancel, or propose a new schedule. A reschedule keeps the original confirmed booking until the other team approves the change.”

**Timing:** do not demonstrate every action. The acceptance is enough to establish that the workflow is functional.

## 1:05–2:10 — SQL injection protection

**Show:** [team_views.py:100](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/team_views.py:100). Highlight `TeamSearchForm(request.GET)`, `is_valid()`, and `team_name__icontains=filters["search"]`.

**Say:**

> “The main SQL injection defense is Django’s ORM. This search passes user input as a query value instead of concatenating it into SQL. Django separates the SQL template from the parameters, so input cannot become a SQL operator.
>
> I also validate inputs on the server. This form limits search length, allows only supported member ranges, and validates numeric coordinates and page numbers. Validation checks that inputs make sense; parameter binding is what prevents SQL injection.”

**Run:**

```sh
backend/venv/bin/python docs/demo_evidence.py security
```

**Show:** the SQL template's `%s` placeholder and the separately printed parameter containing `' OR 1=1 --`.

**Say:**

> “This helper builds the same type of ORM search using an injection-style string. Notice that the text stays in the parameter tuple, separate from the SQL template. It is searched for literally. Zero matches alone would not prove security; the separation of SQL and data is the important evidence. I use ORM parameterization rather than manually declaring prepared statements.”

**Reference:** Django documents this separation in its [SQL injection protection documentation](https://docs.djangoproject.com/en/5.2/topics/security/#sql-injection-protection).

## 2:10–4:35 — Indexes connected to actual screens and queries

**Show:** `docs/INDEX_REFERENCE.md`, first the custom-index table. Then open [models.py:41](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/models.py:41).

**Say:**

> “My report-like screens are the team dashboard, team discovery list, and match calendar. This reference maps the indexes to those screens and to the queries they support.
>
> On the team table, the name-and-ID index supports stable alphabetical ordering. The sport, name, and ID index supports filtering by sport while ordering the matching teams. The latitude index supports a bounding-band filter for nearby teams; the database then calculates the exact distance for candidates.”

**Show:** [team_views.py:105](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/team_views.py:105). Point to sport filtering and the latitude range. Then [models.py:96](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/models.py:96).

**Say:**

> “Challenges have two calendar indexes: sending team plus date, and receiving team plus date. They support the two directions of this month’s calendar query. Two more indexes begin with team, status, and start time. Those support finding accepted matches that could overlap a proposed booking.
>
> The duplicate index contains both teams, the date, and status. It supports exact duplicate lookups. The current duplicate check also includes reverse invitations and proposed dates in JSON, so the optimizer may choose another index for that broader query.”

**Show:** [challenge_views.py:66](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/challenge_views.py:66). Run:

```sh
backend/venv/bin/python docs/demo_evidence.py calendar
```

**Say:**

> “This is the execution plan for the calendar query. SQLite uses both the sent-date and received-date indexes. It still uses a temporary structure to sort the combined results. An index can improve filtering without eliminating every other operation.”

**Show:** the automatic-index section of `docs/INDEX_REFERENCE.md`, then [models.py:51](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/models.py:51).

**Say:**

> “Primary keys support record lookups and joins. Unique username, email, and sport-name indexes enforce uniqueness. Username supports login, and sport name supports the sports list. The case-insensitive email check can still scan its index.
>
> Team membership has a composite primary key on team and user. It prevents duplicate joins and supports membership checks and team counts. The separate user index finds a user’s teams for the dashboard. Foreign-key indexes support relationship lookups; the reference identifies those with no current report query.
>
> Indexes require storage and maintenance on writes. Also, a normal name index does not efficiently seek an arbitrary substring, so I do not claim every filter is indexed.”

**Timing:** do not run every query plan or read generated index suffixes aloud. All eight custom indexes are covered here; the reference records the remaining primary-key, unique, foreign-key, and framework indexes individually.

## 4:35–5:10 — Transactions and atomicity

**Show:** [team_views.py:147](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/team_views.py:147).

**Say:**

> “Creating a team performs two related writes: saving the team and adding its creator as a member. Both run inside `transaction.atomic`. If membership creation fails, the team insertion rolls back too. This avoids a partially created team.
>
> Atomicity means all of these changes succeed together or none do. It is different from isolation, which controls interference between concurrent operations.”

## 5:10–6:35 — Isolation and concurrent bookings

**Run:**

```sh
backend/venv/bin/python docs/demo_evidence.py isolation
```

**Say:**

> “I retained SQLite’s default serializable isolation behavior. The actual connection has read-uncommitted disabled and uses DELETE rollback journaling. I have not configured a separate SQL isolation-level command. Autocommit is enabled outside explicit atomic blocks.
>
> This is suitable for the local project, with the tradeoff that SQLite permits only one writer at a time. Serializable behavior does not remove the need to put a read-check-write operation inside one correctly structured transaction.”

**Show:** [scheduling.py:88](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/scheduling.py:88). Highlight `transaction.atomic()`, the sorted team IDs, and the `update()`.

**Say:**

> “Suppose two leaders try to accept overlapping matches involving the same team. Both could otherwise read the team as available before either saves.
>
> My scheduling helper acquires a write lock before checking availability. SQLite does not implement row locking through Django’s `select_for_update`, so this no-op update deliberately obtains SQLite’s writer lock. The team name stays unchanged.
>
> The application then reads the current match, checks for overlaps, and saves within that same transaction. Another writer must wait or receive a conflict response. On databases with row locks, the sorted team order also helps avoid deadlocks.”

**Show:** [scheduling.py:103](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/scheduling.py:103).

**Say:**

> “An overlap exists when an existing match starts before the proposed end and ends after the proposed start. I compare UTC timestamps for both teams. This handles overnight matches and different timezones, while allowing back-to-back matches.”

**Accuracy reference:** SQLite's [isolation documentation](https://www.sqlite.org/isolation.html) explains its default serializable behavior and single-writer model; Django's [SQLite notes](https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes) describe the `select_for_update()` limitation. The application uses ordinary deferred `BEGIN`, followed by an early write; it does **not** explicitly issue `BEGIN IMMEDIATE`.

## 6:35–7:20 — Stale pages and concurrency evidence

**Show:** [challenge_views.py:160](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/challenge_views.py:160). Point to the revision comparison at line 165.

**Say:**

> “There is a second concurrency problem: a leader might accept from an old browser page after the proposal has changed. Each match carries a revision number. I compare the submitted revision with the current one under the lock and reject stale actions, so someone cannot accidentally approve changed details.”

**Run:**

```sh
backend/venv/bin/python backend/manage.py test letico.test_scheduling.ConcurrentSchedulingTests letico.test_scheduling.SchedulingTests.test_stale_revision_cannot_accept_changed_proposal -v 2
```

**Show:** passing test names and `OK`. If time permits, briefly point to [test_scheduling.py:256](/Users/preethamyerragudi/Documents/Cricalytics/backend/letico/test_scheduling.py:256).

**Say:**

> “These tests attempt scheduling writes concurrently using separate thread connections. They verify that competing overlapping acceptances confirm only one match, and duplicate submissions create only one challenge. A separate test verifies that an outdated revision is rejected. The tests use a separate test database.”

## 7:20–7:40 — Close

**Show:** the accepted match on the team calendar.

**Say:**

> “Letico connects the database concepts to a working application: parameterized queries protect searches, indexes support the dashboard and calendar, and atomic scheduling transactions prevent inconsistent bookings. The project also validates permissions, timezones, and schedule changes. That concludes my demonstration.”

## If the rehearsal is running long

Keep all three graded concepts. Cut the introductory homepage view, keep the browser acceptance under 20 seconds, and show only the calendar execution plan. Do not add signup, team creation, or every match action to this recording. Do not read this document's preparation instructions or accuracy notes aloud.

## Quick answers if your instructor asks

- **Did you explicitly select SERIALIZABLE in settings?** No. I retained SQLite's default behavior with `read_uncommitted=0`. The helper shows the real settings; I use explicit atomic blocks for related writes.
- **Does `atomic()` alone solve double booking?** No. The availability check and save must share the transaction, and scheduling obtains its writer lock before reading availability. I also reject stale revisions.
- **Does `select_for_update()` lock SQLite rows?** No. The scheduling path uses an early no-op UPDATE. Do not use the team-deletion method's `select_for_update()` as proof of SQLite row locking.
- **Is `isolation_level=None` in Python “no isolation”?** No. It refers to driver transaction management/autocommit, not permission to read uncommitted data.
- **Does a query plan prove a speedup?** It proves the chosen access path. Timing improvements need representative data and benchmarks.
- **Does the duplicate composite index always get used?** No. The full reverse-invitation/JSON-proposal query currently may choose single-column team indexes. Run the helper's `duplicate` section to show the actual choice.
- **Are notifications, scoring, and tournament reports implemented?** No. Demonstrate only the team and scheduling features that exist.
- **Would this support a much larger multi-user deployment?** It already has multi-user scheduling rules, but SQLite's single writer limits throughput. A different database would require retesting locking, isolation, and retry behavior; it is not an implemented deployment feature.
