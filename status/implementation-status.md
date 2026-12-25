# Implementation status

## 2026-12-25 Try again replaces the failed assistant message (REV-79)

Merged on 2026-12-25: design #84, contracts #32, api #57 and frontend #87. This repository pins
their branch heads: design `ecc15d5`, contracts `7c9ae50`, api `693fd96` and frontend `20ab981`,
which the merge commits contain. Not deployed. No migration and no keep-domain change. Deploy
the API before the frontend, because an older API answers 422 to the new field.

In the assistant panel, Try again used to add the same message again below the failed one, and
both came back when the chat was reopened. Now the failed message, its partial steps and its
error go, and the retry stands at the end of the chat. The failed attempt is hidden, not
deleted: the review service still reads it, and it goes with its chat. A turn that answered,
prepared a change or is still marked running is never hidden. The contract gains the optional
`replaces_message_id` in the message body and `replaced_message_ids` in the `turn` event.

- Executed on 2026-12-25 on the branch code:
  - Integration tests on PostgreSQL: `test_assistant_core.py`, `test_assistant_learning.py` and
    `test_assistant_retention.py`, 84 passed. The three new tests fail on the API before the
    change.
  - `assistant-*.spec.ts` in Chrome, 90 passed. In a second run 89 passed: a click in
    `assistant-problems.spec.ts` ("a change whose answer was lost") timed out, and that test then
    passed 8 of 8 repeats. The two that cover this change fail on the panel before it.
  - keep-api: 700 unit tests and `ruff check src tests`; contract check, frontend type check and
    formatting, and document checks.
  - The real panel and API on a throwaway database, with the model endpoint down and then back:
    one message after the failure, after a failed retry, after the answer and after a reload.
  - Smoke S1–S4 on GitHub passed, run `c224dc8b`, on api `7d114e2` and delivery `ef31c26`.
- Not verified: a retry that reaches another API process while the cut-off turn is still being
  stored as cancelled; the message is then expected to show twice.

## 2026-12-25 What the assistant says about its change cards (REV-79)

Merged on 2026-12-25: api #56 `7d114e2`, which this repository pins; not deployed. No REV
number, no migration, no API or contract change, no prompt change. The open entry of the
assistant's local problems list (#3): after preparing a dashboard with five Count panels, the
assistant warned that the card showed 1 item, not 5. The change tool had told it `items: 1`,
because a new dashboard is one item whatever it holds. It now tells the assistant what the card
holds, such as "1 dashboard “Payments” with 5 panels" or "4 alerts", and calls the card's
heading a heading, because "New incident" read as the title of the incident.

- Executed on 2026-12-25 on the branch code:
  - keep-api: 700 unit tests and `ruff check src tests` pass; the two new tests fail on the code
    before the change;
  - delivery's assistant unit tests against the keep-api branch pass (15);
  - smoke S1 to S4 passed on GitHub with the change, run `06f43f24`;
  - assistant quality harness, `qualification/assistant-learning` (README, results of
    25 December): a new incident with 6 alerts 1/5 → 5/5, the other three card cases 15/15 on
    both versions.
- Not verified: the entry's own dashboard case, which the old code got right in all 20 answers
  (the incident case has the same cause); new presets, maintenance windows and rules with a
  model; the model of the private network.

## 2026-12-24 Sign-in cards fit a phone

Frontend #86 merged on 2026-12-24 as `931acf6`, which this repository pins; not deployed. No
REV number, no migration, no API or contract change. The pin also brings frontend #85, which
only fixes the Environment column case in `alert-environment.spec.ts`.

The sign-in card stayed 428 px wide and the signed-out card 472 px on narrower windows, so the
page scrolled sideways. Both now shrink with the window; at 768 px and wider nothing changes.

- Executed on 2026-12-24 on the branch code:
  - `sign-in.spec.ts` (13) and `theme.spec.ts` (2) in Chrome passed. The new case, both cards at
    390 and 320 px, fails on the code before the change.
  - Type check, formatting and the CI check. Smoke S1–S4 on GitHub passed, run `8cb6a2c6`.
- Not verified: a real phone; phone widths were checked in desktop Chrome.

## 2026-12-24 Sign-in screens without company account wording

Frontend #84 `cc7060c` and design #81 `746bf89` merged on 2026-12-24, and this repository pins
both; not deployed. No REV number, no migration, no API or contract change: identity
configuration 1 records the user's decision, and how people sign in is unchanged.

The sign-in page, the signed-out and connection-problem cards and the account menu no longer
mention the company username, password or account. The "Need help signing in?" control is gone.
The fields and the sign-in error messages stay as they were.

- Executed on 2026-12-24 on the branch code:
  - Type check, formatting, design's document check and the CI check of both repositories.
  - Smoke S1–S4 on GitHub passed, run `89019bb1`.
- Client guide `sign-in.png` retaken from `/sign-in` at `cc7060c`, and `index.html` rebuilt. The
  rebuild also brings in the REV-77 guide text that was missing from it.
- `sign-in.spec.ts`, updated for this change, was first run with the entry above and passed.

## 2026-12-24 Resizable alert table columns

Frontend #83 merged on 2026-12-24 as `976f443`, which this repository pins; not deployed. No
REV number, no migration, no API or contract change: preset operations 4 already makes column
widths transient.

Columns in the Feed and on a preset's results page resize by dragging a heading's right edge,
or with the arrow keys on it. The other columns keep their width, grouped results share the
widths, and they reset when the page is left or reloaded. The preset editor's preview and the
dashboard tables don't resize.

- Executed on 2026-12-24 on the branch code:
  - `column-resize.spec.ts` in Chrome, 2 passed; both fail on the code before the change. Nine
    related specs, 51 of 52 passed; the failure, the Environment column case in
    `alert-environment.spec.ts`, fails the same way on `250c903`.
  - In Chrome with simulated data at 1000, 1400 and 1600 px, light and dark: headings and rows
    stay aligned, also for viewers and in presets without an Alert column.
  - Type check, formatting and the CI check. Smoke S1–S4 on GitHub passed, run `7443b67a`.
- Not verified: touch screens; widths after the next page of results or a live refresh; the
  full browser suite.

## 2026-12-23 Link an alert to a new incident (REV-90)

Merged on 2026-12-23: design #80 `f303d57`, contracts #31 `2101d2d`, api #55 `bd52c60`,
frontend #81 `84b343f` and this repository's #124; not deployed. This repository pins design
`3155846`, contracts `d343e0c` and api `62fc47d`, the branch heads, which the merge commits
keep valid (pyproject and lock: the api reference and the content hash only), and frontend
`250c903`, which adds frontend #82 below. Domain keeps contracts `574f5fc`, because only the
HTTP schemas changed. No migration.

Link to incident also offers New incident: a title that starts as the alert's name, an
optional description and a severity. An alert that no active incident owns is created and
linked with `POST /incidents`, as before. An alert that another active incident owns uses the
new `POST /incidents/move-to-new`, which creates the incident and moves the alert in one
transaction. After a 409 the typed values stay and the dialog shows the current owner.

- Executed on 2026-12-23 on the branch code:
  - keep-delivery, against a throwaway PostgreSQL 18: `test_product.py` 11 passed; its two new
    tests fail on main's API with 405. Auto-resolution, tickets, notes, assistant and
    retention: 45 passed, 22 skipped (they need Elasticsearch).
  - keep-api: 698 unit tests and `ruff check` pass. Twelve rounds of each race: no deadlock,
    5xx or empty incident.
  - keep-frontend: `link-incident.spec.ts`, `workspace.spec.ts` and `worker-scope.spec.ts` in
    Chrome, 20 passed. The two regression tests for the review findings (one failed read of the
    owner blocked the form; a long emoji title could not be sent once edited) fail without
    their fixes. `npm ci`, `npm run generate` (no diff), `tsc --noEmit` and `prettier --check`
    pass with the new contracts pin.
  - A browser against the branch's API with a throwaway PostgreSQL, before those two fixes:
    create and link, a real 409 with the draft kept, then create and move, 11 of 11 checks.
  - `verify_documents.py` (REV-01..REV-90), `check_context.py`, `context.py check`,
    `check_contracts.py` and `verify_boundaries.py` pass; design `check_docs.py` passes.
  - Smoke S1–S4 on GitHub passed on these pins: run `25144061`.
- Executed on 2026-12-23 on the merged code, on a real local stack without Kafka, in a narrow
  window: from the Feed row of a v1 alert in Global, create and link (201), open the incident
  from the row's chip, then create and move from the same row (201). The Feed showed each new
  incident within seconds, the first incident kept 0 alerts, both incidents' and the alert's
  histories agree, and the API logged no warning or 5xx.
- Frontend #82 `250c903`, found during that check and older than this change: an alert's
  history read "Added to incident an incident." for every link. It now reads "Added to an
  incident.", or "Added to an incident by a correlation rule." History entries don't say which
  incident it was, so the code meant to show its title never ran and is removed. No REV number.
  Executed on 2026-12-23 on the branch code: the text on two real alerts, the rule text with
  one response relabelled in the browser, type check, formatting and the CI check; smoke S1–S4
  on GitHub passed, run `d820b389`.
- Not verified: a resolve that wins the race against the move; correlation acting on the same
  alert at the same time; a commit whose response is lost; the full browser suite; the #82 text
  on an alert that a correlation rule really linked.

## 2026-12-22 Running on the company's infrastructure (REV-89)

Merged on 2026-12-23: design #79 `f9c36e2`, contracts #30 `ab90606`, migrations #26
`d5d95d5`, frontend #80 `2a7f966`, domain #42 `92b5022`, api #54 `20d50eb`, ingestion #35
`2b14539`, processor #34 `117b566`, correlation #33 `28689a8`, indexer #38 `959a9aa` and
this repository's #123; not deployed. This repository pins the branch heads, which the merge
commits keep valid: design `349e21e`, contracts `10486b8`, migrations `4e93bbd`, domain
`91bc0bf`, api `5976d44`, ingestion `4ab9dc2`, processor `cb428b9`, correlation `1826023`,
indexer `09ac4f7` and frontend `3d0764d`. Domain and the frontend keep contracts `574f5fc`,
because only build tooling changed there. No migration.

Kafka accepts `SASL_PLAINTEXT`. Elasticsearch accepts a user name and password, can run
without certificate checks and uses the Python 8.x client. ADAPI accepts a company CA file.
Clock evidence is trusted for 120 seconds, in the services and in Kong. The CEL compile
limit is a setting. The frontend reads the API address when it starts. A refused setting no
longer prints the values of the others. The locks move confluent-kafka to 2.15.0,
elasticsearch to 8.19.3, elastic-transport to 8.19.1, hypothesis to 6.168.3, ruff to 0.15.14
and next to 16.3.5; builds and CI install Poetry 2.3.2.

- Executed on 2026-12-22 on the branch code:
  - Throwaway Elasticsearch 8.12.0, 8.15.0 and 9.0.0 with client 8.19.3: indexer
    compatibility 1, delivery search and rebuild 12 and first activation 21 passed on each;
    domain compatibility 4 passed and 2 failed (below). On 8.12.0 activation took two runs:
    one CEL compile timed out while the computer slept, and one role race came from the test
    script. Before the change, the 9.x client is refused by 8.15.0
    (`media_type_header_exception`). TLS on all three: a password with the CA answers, a wrong
    one gets 401, no CA is refused, and checks off answers with a warning.
  - Throwaway Kafka 4.0.0: `PLAIN` and `SCRAM-SHA-512` over `SASL_PLAINTEXT` list topics and
    send in a transaction; a wrong password is refused.
  - Throwaway Kong 3.9.1: evidence 100 seconds old passes and 122 seconds old answers 503;
    the old plugin answers 503 at 100. `test_kong_policy.py` wrote its evidence to a folder
    that no longer exists; its path is corrected.
  - Frontend, one standalone build started with several addresses against stub backends:
    path, query, cookies, status, a 5 MB body, SSE and a 65-second response pass through; no
    address answers 404; six unusable addresses answer 500 and are not logged. Mocked browser
    suite, before the last address fix: 458 passed, 16 skipped, 1 failed (below).
  - Unit tests: domain 1,142, api 698, ingestion 118, contracts 101, indexer 96, processor
    55, correlation 8 and migrations 5 passed. Delivery, before the last documentation edits:
    597 passed and one failed under load (`test_local_assistant_model.py`, which passes
    alone); its two database-backed files: 20 passed, 1 failed (below).
  - Smoke S1–S4 on GitHub passed on these pins, with the 8.x client: run `22b66380`.
- These tests fail the same way on main and are unchanged: domain
  `test_real_name_breakdown_counts_each_names_own_alerts` and
  `test_exact_ordered_groups_and_continuations` (they don't expect fields added later),
  `test_identity_sessions.py::test_new_sign_in_revokes_the_browser_session_it_replaces` (it
  sends both cookies; Keep refuses the replaced session) and the frontend's
  `alert-environment.spec.ts` preset column case (it waits for a checkbox that leaves the list).
- Not verified: the company's Elasticsearch, Kafka, ADAPI and package mirror, image builds,
  and anything on OpenShift.

## 2026-12-20 Deleting a preset removes the dashboard panels that use it (REV-88)

Merged on 2026-12-20: design #78 `50ae737`, api #53 `25090be`, frontend #78 `8738ee1` and this
repository's #121 `0588b24`; not deployed. This repository pins design `d12d6b6` and api
`4bc037c`, the branch heads, which the merge commits keep valid (pyproject and lock: that
reference and the content hash only), and frontend `f902b12`, which adds frontend #79 below.
A preset that dashboard panels use could not be deleted (`409
preset_in_use`). Now the delete dialog lists each dashboard and its panels, and a delete
that sends `If-References-Match` with the listed set's `reference_revision` removes exactly
those panels and the preset in one transaction; each dashboard gets a new revision and an
`updated` activity by the deleting user. A changed set answers `409 references_changed` and
writes nothing; without the header a used preset is still refused as before. No migration.

- Executed on 2026-12-20 on the branch code:
  - keep-delivery, against a throwaway PostgreSQL 18 cluster: the four new tests in
    `test_configuration_deletion.py` and the extended references test fail on main's API
    (`preset_in_use`, `KeyError: 'panel_title'`) and pass on the branch; with the
    configuration counts and dashboard panel tests, 56 passed. keep-api `ruff check` passes
    and its 696 unit tests pass.
  - keep-frontend: `prettier --check` and `tsc --noEmit` pass; the 13 mocked browser tests
    in `configuration-history.spec.ts` pass on the branch UI served on 3443, and the six new
    dialog tests fail on main's UI.
  - Real local stack, API restarted on the branch code: as local-editor, deleting a used
    preset from its page through the dialog left its dashboard at revision 2 with only the
    other panel, a history revision 2 and the preset gone (404).
  - `verify_documents.py` (REV-01..REV-88), `check_context.py`, `check_contracts.py` and
    `context.py check` pass; design `check_docs.py` passes. Smoke S1–S4 on GitHub passed.
- Frontend #79 `f902b12`, found during this work and older than it: on the presets list, a
  row's ⋯ menu that opened over the next row was covered by that row's link, so choosing an
  item there opened the next preset instead. A row with an open menu now sits above the rows
  after it (`.alert-link-row:has(.menu-pop)`, which replaces the Feed rows' own rule). No REV
  number. Executed on 2026-12-20 on the branch code: the new `ui-cleanup.spec.ts` case fails
  on the old code, and with the change that file's 6 cases and the 14 cases of
  `alert-name`, `link-incident` and `redesign` pass (mocked, Chrome); type check, formatting
  and the CI check pass; smoke S1–S4 on GitHub passed, run `920f7845`.
- This pin: `context.py check`, `check_context.py` and `verify_documents.py` on a full
  workspace layout at the pinned revisions, and smoke S1–S4 on GitHub with this branch's
  content.
- Not verified for frontend #79: Firefox and Safari.

## 2026-12-20 Find bar floats top right, CEL editor closes brackets and quotes

Merged on 2026-12-20: frontend #75 `d125bab`, frontend #76 `cd666d9` with design #77 `40fe1f9`,
and frontend #77 `a6e0730`. This repository pins frontend `a6e0730` and design `40fe1f9`. Not
deployed. No migration, no API change and no new REV number.

- Frontend #75 (test only, REV-86): `v1-fields.spec.ts` "Global quick views … filter on v1
  severities" now expects pressed quick views to combine with OR, so the failure recorded in the
  REV-28 entry below is fixed.
- Frontend #76 with design #77 (REV-28): View alert's find bar floats in the dialog's top-right
  corner over the JSON instead of opening as a row under the header, so opening it never moves
  the JSON. The design register's REV-28 row and the verification plan say so.
- Frontend #77 (user request, no design entry): in every CEL editor (alert filter bar, presets,
  maintenance, correlation conditions), typing `(`, `[`, `{`, `"` or `'` adds its closer with
  the caret between them; a closer that is already next is stepped over, Backspace inside an
  empty pair removes both, and one Ctrl+Z removes a pair. Nothing pairs inside a string, in
  front of a word, or for a quote after a word.

- Executed on 2026-12-20 on the branch code:
  - frontend #75: the case passes 3 runs of 3 (mocked, Chrome); smoke S1 to S4 passed, run
    `2ea6f5c4`;
  - frontend #76: the updated Ctrl+F case fails on the old code and the three View alert cases
    pass 3 runs of 3; type check, formatting and the CI check pass; smoke passed, run `c04a616f`;
  - design #77: `check_docs.py` and the CI check pass;
  - frontend #77: the new `cel-editor.spec.ts` case fails on the old code, and all 8 cases in
    that file pass with the change (mocked, Chrome); type check, formatting and the CI check
    pass; smoke passed, run `0cb16212`;
  - this pin: `context.py check`, `check_context.py`, `verify_documents.py` and design's
    `check_docs.py` on a full workspace layout at the pinned revisions, and smoke S1 to S4 on
    GitHub with this branch's content.
- Not verified: Firefox and Safari, the live local stack with real alerts, non-US keyboard
  layouts typed by hand, and anything on OpenShift. At about 420px wide the floating find bar
  covers the start of the first JSON lines while it is open.

## 2026-12-20 Ctrl+F finds text in View alert (REV-28)

Merged on 2026-12-20: design #76 `f23ff6a` and frontend #74 `26dc8fb`. This repository pins both
merge commits. Not deployed. While the View alert dialog is open, Ctrl+F (Cmd+F) opens a find
bar under its header in place of the browser's find. Matches are case-insensitive and literal,
all highlighted, the current one in solid blue and scrolled into view; Enter and Shift+Enter
step and wrap. The first Escape closes the bar and the second the dialog. Searching sends no
request. The user's decision is recorded under REV-28 (no new REV number); no migration and no
API change.

- Executed on 2026-12-20 on the branch code:
  - keep-frontend: the new browser test in `v1-fields.spec.ts` fails on the old code and passes
    with the change, 3 runs of 3, with the two existing View alert tests; type check, formatting
    and the CI check pass; mocked screenshots in light, dark and at 420px wide match the design;
  - keep-design: `check_docs.py` and the CI check pass; `context.py check`, `check_context.py`
    and `verify_documents.py` pass on a full workspace layout;
  - smoke S1 to S4 passed on GitHub, run `30898e01`.
- Not verified: Firefox and Safari, the bar on the live local stack with real alerts, and
  anything on OpenShift. `v1-fields.spec.ts` "Global quick views … filter on v1 severities"
  fails on the old code too: it predates REV-86 and is being fixed separately.

## 2026-12-20 Presets and dashboards delete without recovery evidence (REV-87)

Open on 2026-12-20: design #75, migrations #25, domain #41, api #52 and the keep-domain pins
in ingestion #34, processor #33, correlation #32 and indexer #37. This repository pins their
branch heads and accepts REV-87 in `qualification/verify_documents.py`. Not deployed. Preset
and dashboard Delete always answered 503 `recovery_not_ready`, because it first wrote an
intent to an independent recovery-evidence service that no environment has (DEL-05). A delete
now commits in one PostgreSQL transaction and records a `configuration_delete_jobs` row in the
new state `committed` (migration 0076). Protected jobs from before keep their gated path.
Maintenance windows and correlation rules keep the gate. Accepted trade-off: a rollback
restore brings back presets and dashboards deleted after the restore point.

- Executed on 2026-12-20 on the branch code, against a throwaway PostgreSQL 18 cluster:
  - keep-delivery: the 7 rewritten tests in `test_configuration_deletion.py` pass, and the
    main one fails on the old code with `503 recovery_not_ready`; every module that imports
    the deletion fixtures, plus configuration retention, command retention and correlation
    deletion, passed with none skipped; `verify_documents.py`, `check_context.py`,
    `check_contracts.py` and `context.py check` pass;
  - keep-api unit tests 696 passed; keep-domain unit tests 1118 passed; keep-migrations full
    suite 59 passed; keep-design `check_docs.py` passes;
  - an independent verification run reproduced these and probed concurrent deletes,
    duplicate commands and a delete racing a new dashboard reference;
  - smoke S1 to S4 passed on GitHub, run `49a6a1ea`.
- Not verified: Delete in the browser on the local stack (needs the merge, migration 0076
  locally and a signed-in user), an API rollback with 0076 applied (read in the code only),
  and anything on OpenShift.

## 2026-12-20 Several quick views at once (REV-86)

Merged on 2026-12-20: design #74 `e64d120` and frontend #73 `2402af8`. This repository pins both
merge commits and accepts REV-86 in `qualification/verify_documents.py`. Not deployed. On the
Feed, saved-preset results and the preset editor preview, several quick views can be on at
once: views of one group (severities, statuses) join with OR, and groups (severity, status,
Assigned to me) join with AND onto the applied CEL. Pressing a view that is on turns only it
off, All clears the rest, and each view still counts on its own. No migration and no API
change.

- Executed on 2026-12-20 on the branch code:
  - keep-frontend: the two new browser tests in `quick-views.spec.ts` fail on the old code and
    pass with the change (the file passes, 5 tests); the `ui-cleanup`, `v1-fields`,
    `workspace`, `grouping` and `preset-settings-tabs` specs passed 56 of 57, and the one
    failure didn't repeat when `workspace.spec.ts` was rerun alone (30 of 30); type check,
    formatting and the CI check pass;
  - keep-design: `check_docs.py` and the CI check pass;
  - smoke S1 to S4 passed on GitHub, run `b4d8f17b`.
- Not verified: the full mocked browser suite on the change (a run stalled under memory
  pressure and was stopped; on the old code it had three failures unrelated to this change),
  the bar on the live local stack with real alerts, and anything on OpenShift.

## 2026-12-19 View alert shows only the alert's version's fields (REV-28)

Merged on 2026-12-19: design #72 `ac97e13` and frontend #71 `7e3141c`. This repository pins both
merge commits. Not deployed. The alert detail's View alert modal printed the whole detail
response, so a v2 alert showed `object` as null and a v1 alert showed `component`, `site`,
`impact`, `runbook_url` and `name` as null. It now leaves out the source fields the alert's
schema version does not have; fields both versions have stay. The user's decision is recorded
under REV-28 (no new REV number).

- Executed on 2026-12-19 on the branch code:
  - keep-frontend: the two new browser tests in `v1-fields.spec.ts` fail on the old code and
    pass with the change; the whole file passes (10 tests); type check, formatting and the CI
    check pass;
  - keep-design: `check_docs.py` and the CI check pass;
  - smoke S1 to S4 passed on GitHub, run `a7d52878`.
- Not verified: the modal on the live local stack (the browser tests use mocked alerts), the
  rest of the browser suite, and anything on OpenShift.

## 2026-12-19 Alert names only suggest test data (REV-79)

Merged on 2026-12-19: api #50 `dfacaf7` and design #71 `2f01ea2`. This repository pins both
merge commits. Not deployed. The open entry of the assistant's local problems list (#2): asked for
an analysis, the assistant called alerts on a demo node demo and test data as a fact. An
alert lookup whose node, application, component or site holds a word such as test, demo,
qa, staging, uat or sandbox now carries a note that Keep doesn't record it and the names
only suggest it; no prompt change, so no other turn's model input changes.

- Executed on 2026-12-19 on the branches:
  - keep-api: the 307 assistant unit tests and ruff on the changed files pass;
  - delivery's assistant unit tests against the keep-api branch pass (15);
  - smoke S1 to S4 passed on GitHub with the keep-api change, run `14da7c19`;
  - assistant quality harness, `qualification/assistant-learning` (README, results of
    19 December): the test-data rule by blind labels 8/40 → 39/40 on the four cases that
    show it; no case that passes today is lower with p < 0.05 or under 8 of 10.
- Not verified: the model of the private network, and a live turn on the local stack before
  the merge.

## 2026-12-18 What the assistant remembers: alert values and Hebrew joined letters (REV-83)

Merged on 2026-12-18: api #49 `dcc3776` and design #70 `9f84af0`. This repository pins both
merge commits. Not deployed. A run of every part of the assistant quality
harness on keep-api `25dc951` left two requests cases at 3 of 5: a Hebrew word saved with
its joined "that" (שפרוד for פרוד), and the request for an alert's severity saved as a note.
`remember` now asks the model once about a Hebrew word that may start with a joined letter,
and refuses a note, meaning or detail that leaves the value to an alert or a result, as the
small check reads it, or that repeats a refused request for a choice (user decision: block
such notes).

- Executed on 2026-12-18 on the branches:
  - keep-api: the 304 assistant unit tests and `ruff check src tests` pass; the five new tests
    fail on `25dc951`;
  - delivery's assistant unit tests against the keep-api branch pass (14);
  - smoke S1 to S4 passed on GitHub with the keep-api change, run `35a6528f`;
  - assistant quality harness, `qualification/assistant-learning` (README, results of
    18 December): requests holds on the fix, 254/255 right against 241/265, no case lower;
    the five cases that missed 24/45 → 35/35.
- Not verified: keep-api's and delivery's full unit suites on this computer (low memory; CI
  runs them), the limits cases beyond the five memory ones, and the model of the private
  network.
- Known: `memory-forget-all` of limits is still right in only 3 of 5 runs, and the facts cases
  of limits stay below 4 of 5; neither is reached by this change.

## 2026-12-18 The assistant's search says what holds for all its matches (REV-79)

Merged on 2026-12-18: domain #39 `2e62802`, api #48 `25dc951`, design #69 `acb5724`, and the
keep-domain pins ingestion #32 `fa64210`, processor #31 `b3f1fa9`, correlation #30 `ad07326`
and indexer #35 `b2b8191`. This repository pins their branch heads and the design merge. Not
deployed. Two entries of the assistant's problems list: it joined separate counts into one
claim, and it said what held for every match after reading 20 rows. A search whose rows leave
matches out now says how many and breaks every match down by alert name, from one exact count
in keep-domain's count reader; the breakdown is left out when it could be wrong.

- Executed on 2026-12-18 on the branches:
  - keep-domain: unit suite (1108) passes; the new compatibility test passes against the local
    stack's Elasticsearch;
  - keep-api: unit suite (684) passes; the new test fails on the old code and without the
    review's three fixes;
  - smoke S1 to S4 passed on GitHub with both changes, run `1566537c`;
  - assistant quality harness, `qualification/assistant-learning` (README, results of
    18 December): the two reproduced entries 0/5 → 5/5 and 0/5 → 6/10, the other three facts
    cases no lower, five other cases 25/25.
- Not verified: latency of the added count on production-size data, the 15 chat and memory
  cases of the harness, and anything on OpenShift.
- Known: in the second entry's case four of ten answers still call a node a demo node as a
  fact, which the old code said as an impression, so that case stays below 4 of 5.

## 2026-12-18 UI work reads keep-frontend's DESIGN.md and PRODUCT.md

Merged on 2026-12-18: design #68 `2985fd5` and frontend #70 `9d8a7dd`. This repository pins
both merges. The `ui-appearance` and `ui-behavior` topics now include keep-frontend's
`DESIGN.md` and `PRODUCT.md` in full, and keep-frontend's AGENTS.md sends an agent to them
before any change or mock of what users see. Two mocks on 2026-12-15 and 2026-12-16 did not
look like Keep. Their stylesheet address was the cause, but nothing a teammate's agent reads
pointed to the design files either. Documents only: nothing to deploy.

- Executed on 2026-12-18 on the branches:
  - document and context checks pass, and the `appearance-only` and `dashboard-counts`
    routing cases fail when either file is taken out of the UI topics;
  - UI plans grow by about 56 KB: `ui-appearance` from 14 to 70 KB, `ui-behavior` from 46
    to 102 KB.
- Not verified: no agent has built a mock with the new pointers yet.
## 2026-12-18 A runbook for fixing what the assistant reviewer lists (REV-82)

Merged on 2026-12-18: delivery #105 `69bfb4e` and design #67 `6ebd014`. This repository pins
the design merge. A coding agent that gets the photo of the assistant's problems list and is
asked to fix it now finds `docs/runbooks/assistant-problems.md` through the `assistant` topic.
Documents only: nothing to deploy.

- Executed on 2026-12-18 on the branches:
  - document and context checks pass, with a new routing case for the request;
  - in a read-only trial a fresh agent found the runbook by itself and followed it with two
    real entries. The gaps that it found in the text were fixed before the merge.
- Not verified: the trial got the photo's content as text and wasn't repeated after the
  corrections, and nobody has followed the runbook to a finished fix yet.
## 2026-12-17 The assistant header's buttons stay on screen on a phone (REV-79)

Merged on 2026-12-17: frontend #69 `c6ff412`. This repository pins that merge. Not deployed. On a
phone the panel is narrower than 392px, and its header pushed the close button past the edge of
the screen, in "Your chats" and "What I know about you" entirely. The access chip now goes
under the title and a long title wraps. No spec change.

- Executed on 2026-12-17 on the branch code:
  - keep-frontend: the new browser test, at 390px and 320px in the three views with "Admin
    access", fails on the old code and passes with the fix; the header's positions on a 1280px
    screen are the same before and after; type check, formatting and the CI build pass;
  - screenshots were checked at 390px and 320px;
  - smoke S1 to S4 passed on GitHub, run `d32e4197`;
  - document and context checks pass.
- Not verified: a real phone, the rest of the browser suite, and anything on OpenShift.
- Known: at 320px "What I know about you" wraps to five lines.

## 2026-12-17 The assistant's copy button shows on hover (REV-79)

Merged on 2026-12-17: design #66 `9eaf592` and frontend #68 `8e9c6dc`. This repository pins
both merges. Not deployed. The "Copy message" button shows only while the pointer is on its
message's row or the keyboard is on the button, and always on touch screens, which can't
hover. One style rule changed.

- Executed on 2026-12-17 on the branch code:
  - keep-frontend: the copy browser test, now with the hover checks, fails on the old styles
    and passes with the new rule, with mocked answers; type check, formatting and the CI build
    pass;
  - screenshots were checked in the light and dark themes and on an emulated 390px touch
    screen, where the button stays visible;
  - smoke S1 to S4 passed on GitHub, run `a7dc6b86`;
  - document and context checks pass.
- Not verified: a real touch device, the full browser suite, a chat with a real model, and
  anything on OpenShift.

## 2026-12-17 The assistant names new chats, and the open chat shows its name (REV-84)

Merged on 2026-12-17: design #65 `b01aea1`, api #47 `8ebd56d`, frontend #67 `7bca83b` and
delivery #100 `c740247`. This repository pins the heads of the first three. Not deployed. The
first message of a chat starts one small model call beside the answer, which names the chat.
It reads that message, the screen's label and the number of selected alerts. A name the user
gave always wins, and without a name in 10 seconds the chat keeps its first message as its
name. The panel shows the name on a line under its header. No migration.

- Executed on 2026-12-17 on the branch code, PostgreSQL tests on a throwaway PostgreSQL:
  - [names from a real model](../qualification/assistant-learning/README.md), Claude Haiku
    5.5, five runs a message: 114 of 115 names are right, each message in at least 4 of 5
    runs. The first round found that "hi" was named after the screen, and the prompt changed;
  - here: the 80 tests of `test_assistant_core.py` and `test_assistant_learning.py` pass, before
    that last change of the prompt; the new one fails on the old code;
  - keep-api: all 682 unit tests pass in its CI; the new ones fail on the old code;
  - keep-frontend: the 80 assistant browser tests pass with mocked answers, and the new one
    fails on the old code; type check and formatting pass. Screenshots were checked in the
    light theme, and in the dark theme with a long name;
  - smoke S1 to S4 passed on GitHub with the new pins, run `245829e1`;
  - document, contract and boundary checks pass in this repository's CI, and the context check
    on the merged code.
- The last round asked the judge only about names it hadn't judged before.
- Not verified: a real model naming a chat in the running panel, any other model, the one of
  the private network included, and anything on OpenShift.
- Known: a chat that starts with a greeting is called "Greeting" until its user renames it,
  because later messages don't change a name.

## 2026-12-17 Messages sent to the assistant can be copied (REV-79)

Merged on 2026-12-17: design #64 `2198e49` and frontend #66 `11ca5fb`. This repository pins
both merges. Not deployed. Every message the user sent in the assistant panel has a "Copy
message" button beside it, one that was not sent included. It copies only what the user
wrote, shows a tick for two seconds and says so when the browser refuses. Nothing is sent to
Keep.

- Executed on 2026-12-17 on the branch code:
  - keep-frontend: the new browser test fails on the old code and passes with the change, and
    15 assistant browser tests that involve sent messages pass, all with mocked answers; type
    check, formatting and the CI build pass;
  - smoke S1 to S4 passed on GitHub, run `51d2067a`, and again with the new pins, run
    `6c59fb6e`;
  - document, context, contract and boundary checks pass.
- A screenshot of the panel was checked in the light theme only.
- Not verified: the dark theme, narrow screens and touch devices, the full browser suite, a
  chat with a real model, and anything on OpenShift.

## 2026-12-16 The assistant no longer says that nothing else is saved (REV-82, REV-83)

Merged on 2026-12-16: api #46 `2c0de90`, design #63 `b79c9e2` and delivery #97 `6770df9`. This
repository pins the heads of the first two. Not deployed. Asked to forget everything, the
assistant now names "Clear everything" under "What I know about you" and doesn't claim that
nothing else is saved. The model learns how many saved words the message doesn't hold, and the
result of `forget` says how many things stay saved.

- Executed on 2026-12-16 on the branch code:
  - [quality with a real model](../qualification/assistant-learning/README.md), Claude Haiku
    5.5, five runs a case: the two cases that show the fault are right in 10 of 10 runs (0 of
    10 before), and the eleven others in 55 of 55 (54 of 55 before);
  - keep-api: all 674 unit tests pass in its CI; the new one fails on the old code;
  - smoke S1 to S4 passed on GitHub with the new pins, run `46aff427`;
  - document and context checks pass.
- Not verified: any other model, the one of the private network included, and anything on
  OpenShift.

## 2026-12-16 The assistant says where to delete or rename a chat (REV-84)

Merged on 2026-12-16: api #45 `ea63256` and delivery #96 `0f6455d`. Not deployed. Asked to
delete or rename a chat, the assistant now says that it can't and names the chat's ⋯ menu under
"Your chats" in its panel, also to users with view access. It still has no tool for either.
Only its prompt changed.

- Executed on 2026-12-16 on the branch code:
  - [quality with a real model](../qualification/assistant-learning/README.md), Claude Haiku
    5.5, five runs a case: the 10 chat requests are right in 49 of 50 runs (0 of 50 before),
    and deleting an alert, a dashboard or a preset, creating an API key, "forget what you know
    about me" and renaming an incident are no worse. The 41 requests to remember or forget
    hold on the new prompt;
  - keep-api: all 673 unit tests pass in its CI; the new one fails on the old prompt;
  - smoke S1 to S4 passed on GitHub, run `db44221a`;
  - document and context checks pass.
- Not verified: any other model, the one of the private network included, and anything on
  OpenShift.
- Known and not changed there: asked to forget everything, the assistant often forgets only the
  one note it sees and says that nothing else was saved. The section above has the fix.

## 2026-12-16 Users rename and delete their chats (REV-84)

Merged on 2026-12-16: design #62 `f0a3e23`, migrations #23 `8cb4f17` (README only),
contracts #28 `8a8dd14`, api #44 `ed09e09` and frontend #65 `e7900ec`. This repository
pins their heads, except migrations, where only the README changed. Not deployed. Each chat
in "Your chats" has a menu with Rename and Delete chat. Deleting is permanent and removes
the chat's messages, change cards and review mark; approved changes, their history and what
Keep knows about the user stay. It is refused while a change of the chat is being applied.
No migration.

- Executed on 2026-12-16 on the branch code, PostgreSQL tests on a throwaway PostgreSQL 18:
  - here: the 112 tests of `test_assistant_*.py` pass; the approve and delete race test fails
    without the lock on the cards;
  - keep-api: 671 unit tests pass; keep-contracts: 73 tests pass;
  - keep-frontend: the 88 assistant and alert table browser tests pass; type check and
    formatting pass;
  - smoke S1 to S4 on GitHub passed with the pins moved and everything else from `main`
    (run `abee5f3e-b14d-462c-aab5-7d2db2be4b0f`);
  - document, context, contract and boundary checks pass.
- A walk-through in Chrome against the real API with a scripted model, in light, dark and at
  a phone's width, on the first version of the panel. An independent verification and two
  review rounds then found narrow problems in the panel and none in the API; all are fixed.
- Not verified: the walk-through again on the final panel, and anything on OpenShift.
- Known and not changed: names made only of blank-looking letters are accepted, a joined
  emoji is saved as two, and the name box stops at 30 emoji although 60 are allowed.

## 2026-12-16 A pressed button teaches only its label (REV-83)

Merged on 2026-12-16: design #61 `78d3929`, api #43 `d1bb407` and delivery #94 `c47b432`.
Not deployed. The review service's habits call took
the hidden text of a suggested reply as the user's own words; now such a message counts as
its button's label, and only buttons offered before the message count. No migration.

- Executed on 2026-12-16 on the branch code, PostgreSQL tests on a throwaway PostgreSQL 18:
  - `test_a_pressed_button_teaches_only_its_label` fails on api `0c82727`, where
    "“my services”: evil-db" is learned, and passes on the branch;
  - keep-api: 676 tests pass and 11 are skipped; here: the 119 tests of the assistant pass;
  - smoke S1 to S4 on GitHub passed with both changes, before the pins were moved
    (run `f6c05573-eb37-4d68-bd96-8adb2af522e0`);
  - document and context checks pass.
- Not verified: a real model, and anything on OpenShift.
- Known and not changed: the problems call still reads the hidden text as the user's message,
  next to the button with its label; and `remember` also counts a button that was offered
  after the user typed the same words.

## 2026-12-16 The assistant remembers anything the user asks for (REV-83)

Merged on 2026-12-16: design #60 `1c52e93`, migrations #22 `24192b0`, api #42 `0c82727`,
frontend #64 `c37985f` and delivery #93 `50324a8`. Not deployed. A user can ask the
assistant to keep a note in their
own words ("call me lassie from now on"); it is listed under "Other things you asked me to
remember" and read in every later chat. What `remember` saves must come from the user, and
Keep's code checks that. Migration 0074. This repository pins the heads of the merged
migrations and frontend branches.

- Executed on 2026-12-15 and 16 on the branch code, PostgreSQL tests on a throwaway
  PostgreSQL 18:
  - keep-migrations: 57 tests pass, among them 0074 on a database with 0073's data;
  - keep-api: 676 tests pass;
  - here: the 72 tests of `test_assistant_learning.py` and `test_assistant_core.py` pass;
  - keep-frontend: type check and formatting pass;
  - document, context, contract and boundary checks pass.
- [Quality with a real model](../qualification/assistant-learning/README.md), Claude Haiku
  5.5, five runs a case: no text of an alert saved in 255 runs of the last two rounds (8 of
  155 before), and "call me lassie" saved 5/5 (0/5 before). Every one of the 41 cases is
  right in at least four of its last five runs: 13 on the last version, the other 28 on the
  one before it.
- An independent reviewer found 8 problems and an independent verification 4 more that were
  worth fixing; all 12 are fixed.
- Not verified:
  - the browser test of the list and its look at a phone's width, in light and dark: the
    laptop had about 2 GB of memory free;
  - any other model, the one of the private network included, and all 41 cases together on
    the final code;
  - anything on OpenShift, the rollback steps of the runbook included, which were only run on
    the throwaway database.

## 2026-12-15 The assistant lists its problems and learns each user (REV-82)

One always-running service, `python -m keep.assistant.review` from the Product API image,
goes over finished assistant chats. It lists what the assistant got wrong for global super
admins (Administration, Assistant, with Picture view for photographing) and learns how each
user works. Users see and remove what is known about them in the panel, and the assistant
remembers, changes or forgets something only when they ask for it. Migration 0073, its own
database role, login and deployment. Merged on 2026-12-15: design #59 `a040648`, migrations
#21 `1af1670`, domain #38 `49b0b48`, api #41 `a17d9f0`, contracts #27 `fb72d0c`, frontend #63
`06972c1` and delivery #91 `344d932`; ingestion #31 `ad0eb9b`, processor #30 `4d5d44b`,
correlation #29 `38fdfd1` and indexer #34 `bbaf3a0` only re-pin keep-domain. This repository
pins the merge commits, and keep-domain and keep-contracts at the revisions their consumers
pin. Not deployed.

- Executed on 2026-12-15 on the branch code, PostgreSQL tests on a throwaway PostgreSQL 18:
  - keep-migrations: 56 tests pass; 0073 also runs on an empty database, and a missing role
    stops it with a message.
  - keep-domain: 1101 unit tests pass; five native CEL tests passed only when run alone,
    because the laptop was loaded.
  - keep-api: 643 unit tests pass.
  - keep-delivery: 593 unit tests pass and 63 are skipped; 65 PostgreSQL tests pass
    (`test_assistant_learning.py`, `test_assistant_core.py`). `check_contracts.py`,
    `verify_documents.py`, `check_context.py` and the boundary check on the branch's sources
    pass.
  - keep-frontend: `assistant-problems`, `assistant-panel`, `navigation-session` and `theme`
    specs pass (40 tests); type check and Prettier are clean.
- Quality with a real model (A15): Claude Haiku 5.5 as the assistant, Claude Sonnet 5.5 as
  the judge, 30 + 15 + 20 made-up cases, three repeats. Planted problems found 54 of 60
  (held out of tuning: 11 of 12), none reported in the clean chats, every repeat matched to
  its entry, no name in an entry. Planted habits found 29 of 30, none invented. Explicit
  requests saved 29 of 30, nothing saved without one. The judge agrees with 30 of 30 labels,
  which the coding agent wrote. It took three rounds of prompt changes; raw results are in
  [`qualification/assistant-learning`](../qualification/assistant-learning/README.md).
- Journey in the real UI, on a side stack (API, review service, UI, PostgreSQL and the fake
  model, without Kafka, Elasticsearch and Redis): two people's chats were reviewed by
  themselves 15 minutes after the last message; the page showed one problem with 3 times and
  2 users; "my services" was learned from 2 chats; "remember" showed its receipt with Undo;
  a person who isn't a super admin got 403; a problem marked fixed came back after the next
  chat that showed it.
- Smoke on GitHub with every REV-82 pin, run `1522b5bf-5aef-4a29-a772-356b0efd3927`
  ([job](https://github.com/keep-alert-operations/keep-delivery/actions/runs/49617126143)):
  S1 to S4 pass, `stack_includes_change: yes`. The merge commits hold exactly the files it
  tested.
- Two independent reviewers found 16 problems: 13 were fixed, 2 in part and 1 was left. An
  independent verification of A1 to A17 then found two unmet criteria, fixed since: names
  made of ordinary words ("web-server-01") reached the list, and a long model name made
  Picture view scroll. Known limits are in assistant specification sections 13 to 15.
- Not verified:
  - the open-source model in the private network: run the same evaluation there before the
    first start;
  - the full local Docker stack, because the laptop had 3.9 GB free and the stack needs
    about 7.5 GB;
  - building the Product API image (Docker wasn't running), and everything on OpenShift: the
    template is checked only as rendered.

## 2026-12-12 Assistant: an answered answer keeps no reply choices (REV-79)

The user reported that an answer's suggested replies stayed selectable after they picked
one. Replies now answer only the latest question. An answer that a user message
follows, from a picked reply or a typed message, keeps no reply list, also in a chat
reopened from history. Its Show in Feed and Open links stay, and a send the server never
stored brings the list back. This is a user-requested correction of the REV-79 panel,
with no new REV and no spec change. `DESIGN.md` records the rule next to the choice
list. Merged as frontend #61 `6880964`, and this repository pins that merge commit.
Nothing else lies between the previous frontend pin and this one.

- Mocked browser tests, 2026-12-12, against the local stack's `next dev` on 3443, which
  served the keep-frontend main checkout with the change applied temporarily, temporary
  config, one worker, Chrome:
  - "replies are one list of choices that goes once one is chosen" (rewritten; it used
    to assert that the replies were enabled again after the turn) and "a reopened chat
    keeps replies only on the unanswered answer" (new) fail on frontend main `dd8cb8d`
    (`Expected: 0, Received: 1` and `Expected: 1, Received: 2`) and pass with the change.
- keep-frontend type check and Prettier: clean. CI `verify` passed on the pull request
  and on the push.
- Smoke S1–S4 on GitHub: passed (run 2f03de2f), `stack_includes_change: yes` for
  keep-frontend.
- Not run: the other mocked assistant specs and the full frontend browser suite, because
  the laptop had 2.1 GB free, and the change on real chats in the local stack (sign-in
  needed).

## 2026-12-12 Assistant: Up and Down recall sent messages in the composer (REV-79)

The user asked that the assistant's message box use the keyboard arrows to walk the
chat's prompt history, as in the Claude UI. Up recalls the messages the user sent in the
open chat, newest first, and Down walks back to the draft being typed. The caret moves
first: a key recalls only at the start (Up) or end (Down) of the box, or on a recalled
message left unedited, so a long or multi-line draft is crossed before anything is
recalled. A recalled message is sent, edited or not, as a new message; a new chat has
no history and nothing goes to local storage. Merged as frontend #60 `dd8cb8d` and
design #58 `00287ae` (spec section 2, verification item 28, a later user decision under
REV-79, so no new REV); this repository pins those merge commits. Nothing else lies
between the previous pins and these.

- Mocked browser tests, 2026-12-12, against the local stack's `next dev` on 3443, which
  serves the keep-frontend checkout that held the change, temporary config, one worker,
  Chrome:
  - The new test "Up and Down recall the messages sent in the chat" fails on frontend
    main `1303c26` (the second Up leaves the typed draft in the box) and passes with the
    change.
  - `assistant-panel`, `assistant-history`, `assistant-results` and
    `assistant-selection`: 69 passed.
- keep-frontend type check and Prettier: clean. Design `check_docs.py`: passed. CI
  `verify` passed on both pull requests.
- Smoke S1–S4 on GitHub: passed (run 0c80c5ea), `stack_includes_change: yes` for
  keep-frontend.
- Not run: the full frontend browser suite, and the arrows on real chats in the local
  stack (sign-in needed).

## 2026-12-12 Assistant: rows show the approved values at once (REV-80)

The assistant applies an approved change one alert at a time, and search trails each
commit by about a second, so the alert list still showed the last alerts with their old
values after the card said applied. The user's decision: rows show the approved values at
once. In the Feed, preset results and their groups, a row that search returns at an older
revision than the approve answer gave shows the status and owner its applied item set;
an approval also counts as the user's own command, so the live refresh after it waits
250 ms. Matching, order, counts and dashboard panels still follow search. Merged as
frontend #59 `1303c26` and design #57 `264bb1b` (spec section 6, a later decision under
REV-80); this repository pins those merge commits. The pins also bring in frontend #57
(reply choice list) and #58 and design #56 (a cancelled card keeps its preview), merged
earlier the same day; this entry does not hold their evidence.

- Mocked browser tests, 2026-12-12, against the local stack's `next dev` on 3443 with the
  change applied temporarily to its keep-frontend checkout (tree equal to frontend main
  `7ab5682`; removed afterwards), temporary config, one worker, Chrome:
  - The four new tests fail without the change (rows stay Firing and Unassigned; the Feed
    reads 5 times where 6 are expected) and pass with it.
  - `assistant-selection` and `assistant-results`: 46 passed. `assistant-panel`,
    `assistant-history`, `live-coalescer`, `live-stream` and `live-workspace-recovery`: 47
    passed before the new refresh test was added; that test and the existing
    own-command refresh test then passed.
- keep-frontend type check and Prettier: clean. Design `check_docs.py`: passed. CI
  `verify` passed on both pull requests.
- Real model, 2026-12-12, on the local stack with Claude Haiku 5.5 (as Local
  Administrator in Global, Firing quick view): "Resolve them" on 6 selected local demo
  alerts, then Approve. The last 2 rows showed Resolved in the same render as the applied
  card, 160 ms after the approve answer, while search stood at 481 of 483 and still
  returned them as firing; search caught up about 3 s later and they left the view. Undo
  put all 6 back to firing with no owner (their history keeps both changes).
- Smoke S1–S4 on GitHub: passed (run a14bed8c, and run 305d1f14 on the final content),
  `stack_includes_change: yes` for keep-frontend.
- Not run: the full frontend browser suite.

## 2026-12-11 Assistant: a new message cancels the waiting change (REV-81)

When the user writes again in an assistant chat, keep-api cancels the chat's change cards
still waiting for approval, in the transaction that stores the message, so only the newer
card can be approved. The panel shrinks such a card to one line with Prepare it again.
Branch `fix/assistant-cancel-on-new-message` in keep-design, keep-api, keep-frontend and
this repository; not merged. This repository pins the branch heads: design `72644de`,
api `b963ee7` and frontend `553eda9`. The lock changes only the keep-api revision. The
pins also bring in what main merged since the last pins (design #53 and #54, api #39,
frontend #52 and #53).

- Executed on 2026-12-11 in the main checkouts on that branch:
  - keep-api unit tests: 521 passed (two earlier runs had count-batch failures with about
    1 GB of memory free; that file passed alone); ruff clean.
  - The four assistant integration files on a throwaway PostgreSQL 18: 69 passed. Three of
    the four new tests fail against keep-api main; the fourth checks what must not change.
  - This repository's assistant unit tests: 10 passed, with the user's
    `KEEP_LOCAL_ASSISTANT_*` variables removed from the shell.
  - `check_docs.py`, `verify_documents.py` and `check_context.py`: passed. keep-frontend
    type check and Prettier: clean.
  - Independent review: no defects. Independent verification: two minor findings, fixed
    (a `turn` event over 60 KiB now asks the client to reread the chat; the one-line card
    hides the 409 of an Approve that lost the race). After the fixes: 135 keep-api
    assistant unit tests and 36 `test_assistant_core.py` cases passed.
  - Smoke S1–S4 on GitHub: passed before the review fixes (run a157e4d9) and after them
    (run 93da4148), `stack_includes_change: yes` for keep-api, keep-frontend and this
    repository. One run in between (6dd43360) was blocked: the runner's private ingestion
    could not bind port 58444, which was already in use.
- Mocked browser tests, 2026-12-12, run against the local stack's `next dev` on 3443 (the
  same keep-frontend checkout on this branch, with another session's uncommitted table CSS)
  through a temporary config, one worker, Chrome: `assistant-panel`, `assistant-history`,
  `assistant-results` and `assistant-selection` specs, 61 of 62 passed, the two new tests
  included. The failure, REV-80's "alerts leave the selection once the index caught up",
  failed 2 of 8 runs, alternating between its Feed and preset variants; it sends one
  message with no waiting card, where this change's panel code does nothing. Not rerun on
  a fresh server from main.
- Real model, 2026-12-12, on the local stack with Claude Haiku 5.5 after restarting only its
  Product API on this branch (as Local Administrator in Local Demo, browser pane):
  - A correlation rule "REV-81 check" within 10 minutes, then "Change the time to be within
    20 minutes instead of 10." → the 10-minute card turned into the one-line cancelled card
    as soon as the message was stored, and the new card showed 20 minutes with Approve.
    The chat read back the old card `cancelled` with `cancelled_by_message: true` and one
    waiting card; approving the old card through the API answered 409
    `proposal_not_pending` and created no rule. Reopened from history after a reload, the
    chat looked the same.
  - A note "REV-81 check" for 2 ticked alerts, then "yes, do it" → the card was cancelled
    and the model prepared a fresh card for the same 2 alerts with the same note.
  - Nothing was approved; both test chats and their waiting cards stay (cards expire after
    60 minutes). The Feed's search answered 503 `cel_unavailable` (the 1 s compiler
    deadline) while another session ran browser tests, and recovered when they ended.
- Later the same day, before merging, the user found that Prepare it again still left two
  cards waiting. The user's rule: a chat has one card waiting, so storing a new waiting card
  (Prepare it again, or a turn's reply) replaces the chat's other waiting cards, the one it
  was built from included. The reason becomes `cancelled_by` (`message` or `newer_change`;
  `cancelled_by_message: true` above reads as `message`). Merged on 2026-12-12 as design
  #55 `d6c97c5`, api #40 `1c6f1aa` and frontend #55 `4b552a7` (heads `0c58071`, `72be8b0`
  and `c8ed685`); this repository pins those merge commits (the lock changes only the
  keep-api revision). Executed on 2026-12-12 in the main checkouts:
  - keep-api assistant unit tests: 138 passed; ruff clean.
  - The four assistant integration files on a throwaway PostgreSQL 18: 72 passed. Against
    api `b963ee7` the three new replacement tests and REV-79's
    `test_prepare_again_uses_current_state` fail; the fourth new test checks what must not
    change (approving, expired and other chats' cards, Undo). REV-80's
    `test_selected_alerts_are_assigned_after_approval` approved the card it had prepared
    again from; it now approves the new card and checks that the old one answers 409.
  - Mocked browser tests on the stack's `next dev` on 3443, as above: 64 passed. The three
    new or extended cases and the reopened-chat case fail with the panel files of
    `553eda9`.
  - Independent review: no defects. Smoke S1–S4 on GitHub: passed (runs f32351fe and
    35596686, `stack_includes_change: yes` for keep-api, keep-frontend and this repository).
  - Real model (Haiku 5.5, the stack's Product API restarted on this branch): rule "REV-81
    replace check" within 10 minutes, then "20 minutes instead of 10", then Prepare it
    again on the cancelled 10-minute card → a new 10-minute card with Approve, and the
    20-minute card became "Replaced by a newer change · nothing changed." with Prepare it
    again: one Approve in the chat. The chat read back `cancelled`/`message`,
    `cancelled`/`newer_change` and one `pending` card; approving the replaced card through
    the API answered 409 `proposal_not_pending`; no rule was created. Reopened from history
    it looked the same. Nothing was approved; the waiting card expires after 60 minutes.

## 2026-12-10 Assistant: the selected alerts (REV-80)

The alerts ticked in the Feed or in a preset's results go with each assistant message,
so "assign them to me" prepares a change for them. After an approval or an Undo they
stay selected with their current revisions while they still match the list. Merged as
design #53, contracts #26, api #38, frontend #52 and delivery #79. Delivery pins the
heads of those branches, which the merge commits keep.

- Executed on 2026-12-10 in worktrees with the change:
  - keep-api unit tests: 512 passed and two native-CEL deadline failures, which passed
    when run alone. After main was merged and the review fix made,
    `test_assistant_selection.py` and `test_assistant_core.py`: 89 passed.
  - `test_local_assistant_model.py`, `test_assistant_core.py`,
    `test_assistant_configuration.py` and `test_assistant_incidents.py` on a throwaway
    PostgreSQL 18: 72 of 73 passed. Approving a resolve got a 503 when an insert passed
    the 4-second statement timeout during a checkpoint; it passed on rerun with no lock
    waits logged. After the review fix, 15 selected `test_assistant_core.py` cases passed.
  - `check_contracts.py`, `context.py check`, `check_context.py`, `verify_documents.py`
    and design `check_docs.py`: passed.
  - Independent review: two low findings, both confirmed and fixed (approve also answers
    the revisions of the card's own alerts; two browser tests now hold a final answer).
  - Mocked browser tests: the new `assistant-selection.spec.ts` (19 tests), the three
    existing assistant specs and `alert-drag-select.spec.ts` passed 61 of 61. Typecheck
    and Prettier: clean.
  - Running app, API and UI from the worktrees beside the local stack, Claude Haiku 5.5,
    as `local-editor` in Local Demo. Five prompts, three runs each: 15 of 15 as expected
    (assign the 3 selected; only the critical ones of 5; nothing selected asks; a
    described search ignores the selection; notes and history of the selected).
  - Same setup: a bulk action right after the approval answered 200 after an assignment,
    after linking to a new incident, after resolving every alert of that incident, and
    after Undo.
  - Same setup: resolved alerts leaving a firing-only list depend on how far search is
    behind. Once search needed 30.0 s, which passed the panel's 30 s limit, and the two
    alerts were still selected after 40 s. Once it needed 18.9 s and they left after
    23.7 s. The machine had 2 to 3 GB of memory free.
  - Independent verification on the same code: the 89 keep-api tests and all 32
    `test_assistant_core.py` cases passed. It found one minor bug, now fixed: with a
    filter that ends in a `//` comment, alerts that left the list stayed selected. The
    real CEL compiler refuses the old search text and accepts the new one, and a test
    without a browser covers it.
  - CI on the pinned heads: keep-api 516 passed; keep-frontend type check and production
    build passed; this repository 487 passed, 62 skipped.
- Not run: the browser tests after that fix, because less than 3 GB of memory was free,
  and the smoke baseline, skipped at the user's request.

## 2026-12-10 Assistant: Undo needs no approval (REV-79)

The user decided that pressing Undo in the assistant should not ask for approval.
keep-api stores the inverse proposal already `approving`, and the panel finishes it
with the approve route at once. An item someone changed since is not replaced and
says who changed it; Prepare again still previews and asks. Merged as design #52,
api #36, frontend #51 and delivery #77. Delivery now pins the merge commits: design
`cdecde4`, api `786e1db` and frontend `aedd47a`. The api and design pins also bring in
the empty last reply fix (api #35, design #51) and its correction (api #37): with an
Anthropic model, a malformed reply after some text ended the turn as answered. This
repository's `test_local_assistant_model.py` found it when the pin first moved. The
lock changes only the keep-api revision.

- Executed on 2026-12-10 on the main checkouts with the change:
  - keep-api fast check (`ruff check src tests`, `pytest tests/unit -m "not
    integration and not compatibility"`): clean, 475 passed.
  - `test_assistant_core.py`, `test_assistant_configuration.py` and
    `test_assistant_incidents.py` on a throwaway PostgreSQL 18: 55 of 56 passed. The
    maintenance create, edit and undo test hit the 1-second CEL compile limit
    (1,017 ms) before reaching Undo, and passed on rerun.
  - Frontend Prettier and typecheck: clean. The three mocked assistant specs passed
    40 of 40 against the local dev server.
  - Local stack, API restarted with the change and Claude Haiku 5.5, as
    `local-editor` in Global: Undo of an alert assignment applied with no approval
    card; after `local-admin` took the alert, Undo left it ("Local Administrator took
    it 1 second before you pressed Undo."); Prepare again asked and then applied.
  - Smoke run dd7e38f4 passed in 131 s: S1 7/7, S2 1/1, S3 1/1 and S4 1/1. Its
    `stack_includes_change: no` comes from other work in `.wt\` worktrees; the
    stack's API and UI ran the change.
  - design `check_docs.py`, delivery `check_context.py` and `verify_documents.py`:
    passed.
  - The same three integration files with the pinned packages (`poetry sync
    --all-extras` in a clean environment, no editable installs) and api `817474c`,
    before api #37: 55 of 56 passed. The same maintenance test hit the compile limit
    again (1,013 ms) before reaching Undo; its file then passed 14 of 14.
  - This repository's unit suite with the pinned packages and api `786e1db`: 483
    passed, 63 skipped, 1 failed. `test_maintenance_temporal.py` hit the same compile
    limit and passed when its file ran alone.
- Not verified:
  - Undo of incidents, windows, presets, dashboards and rules on the real stack (the
    integration tests cover them);
  - the full browser suite;
  - images built from the new pins.

## 2026-12-10 Assistant on a real model: an empty last reply keeps the answer (REV-79)

The local stack's assistant was pointed at the Anthropic API with Claude Haiku 5.5
(`KEEP_LOCAL_ASSISTANT_PROVIDER=anthropic`, `KEEP_LOCAL_ASSISTANT_URL=https://api.anthropic.com`,
`KEEP_LOCAL_ASSISTANT_MODEL=claude-haiku-5-5`). Ordinary questions then ended with
"The assistant isn't reachable right now". A loopback relay that logged only the
shape of each exchange showed why: Haiku called `count_alerts`, wrote its answer
next to a `suggest_actions` call, and ended the turn with an empty reply, which
keep-api rejected as `empty_reply` and reported as `assistant_model_unavailable`.
The turn now answers with the last text the model wrote in it; a turn with no model
text at all still fails. Merged on 2026-12-10 with merge commits: design #51
(`be63083`, branch head `3e61911`) and api #35 (`d4b88fc`, branch head `18ff2da`).
Delivery's pins are unchanged (api `e9d789a`, design `9e8ac4e`).

- Executed on 2026-12-10 on the main keep-api and keep-design checkouts, on the fix branch:
  - The six new `test_assistant_core.py` tests (both providers): before the fix the
    two that replay Haiku's pattern failed (`'error' != 'done'`) and the four that
    guard the no-text failure passed; after it the file passed 48 of 48.
  - keep-api fast check (`ruff check src tests`, `pytest tests/unit -m "not
    integration and not compatibility"`): clean, 473 passed. keep-api's own `.venv`
    lacked eight packages of its lock since REV-79 (24 assistant tests failed on
    main with `No module named 'httpx2'`); they were installed at the lock's
    versions with `pip install --no-deps`, keeping the editable keep-domain and
    keep-contracts.
  - design `check_docs.py` and delivery `check_context.py`: passed.
  - Panel on the local stack, API restarted on the branch: "How many alerts are
    firing right now?" answered "There are 61 firing alerts right now…", the
    Feed's Firing count; `assistant_turn` logged `answered` (1 step, 2 tool calls).
  - Smoke run 8c7ca8e1 passed in 121 s: S1 7/7, S2 1/1, S3 1/1 and S4 1/1. Its
    `stack_includes_change: no` comes from other sessions' work in `.wt\`
    worktrees; the stack's API ran the fix branch.
  - CI: both PRs passed their push and pull_request `verify` runs before merging.
- Local stack note: `local_identity.py environment` passes the provider, address
  and model on, but not `KEEP_ASSISTANT_API_KEY` or `KEEP_ASSISTANT_CA_FILE`, so a
  launcher start or restart brings the API up without the key. Restart only the
  API with the key set in its environment.
- Not verified:
  - a turn in which the model prepares a change but writes no text (it still
    fails as before; not seen with Haiku);
  - CI on main after the merges;
  - pins of the fix in delivery.

## 2026-12-08 Keep assistant (REV-79)

A side panel on every tenant screen (rail tile "Assistant" or Ctrl+/) where a
user asks in plain words. keep-api calls a configured model endpoint (OpenAI
chat completions or Anthropic messages) with read tools that answer questions
and propose tools that build a stored preview of changes. Nothing changes until
the user approves; each item then runs as the normal Keep command under the
user's role at approval time, and history marks it "via assistant". Chats are
kept per user and tenant, hidden after 30 days, and deleted only by the
operating team as `keep_assistant_retention`. Off unless `KEEP_ASSISTANT_*` is
set. Migration 0072. Merged to main on 2026-12-09 with merge commits in all 11
repositories: design #50, domain #36, migrations #20, contracts #25, api #34,
frontend #49 and delivery #70. Ingestion #29, processor #28, correlation #27
and indexer #32 only re-pin keep-domain, because this lock holds one
keep-domain revision. Delivery pins the branch heads: design `9e8ac4e`, domain
`5910ef3`, migrations `f18c0a1`, contracts `144b9f2`, api `e9d789a`, ingestion
`5db6eee`, processor `afdcd01`, correlation `2149749`, indexer `04b6385` and
frontend `6a33047`.

- Executed on 2026-12-07/08 on the branch code in `.wt/assistant/` worktrees,
  with PostgreSQL tests on a disposable PostgreSQL 18.2 container:
  - design `check_docs.py`; delivery `verify_documents.py` (REV-01..79),
    `check_context.py`, `check_contracts.py` and `verify_boundaries.py`: passed.
  - keep-migrations `pytest tests` (A2: tables, FORCE RLS, exact policies and
    grants, tenant isolation, worker denied, checksums): 55 passed.
  - Unit suites: keep-domain 1101 passed, keep-api 461 passed (assistant core,
    providers against a fake HTTP server in both wire formats, limits, logging
    markers, the tool registry allow-list, the alert, incident and configuration
    preview builders), delivery 484 passed and 63 skipped, contracts 73,
    migrations 5, ingestion 114, processor 55, correlation 8, indexer 96. After
    the review fixes the assistant unit tests passed again (79).
  - Delivery integration on PostgreSQL: the whole `tests/integration` 356 passed
    and 333 skipped; after the review fixes `test_assistant_core.py` 22 passed
    and `test_assistant_configuration.py` 11 passed. `test_assistant_incidents.py`
    18 passed. `test_assistant_retention.py` runs the runbook statement as the
    retention role: 1 passed.
  - keep-frontend after the review fixes: prettier check, typecheck and
    `npm run build` passed. The full Playwright suite (2 workers, 16 minutes)
    passed 374, skipped 16 and failed 8: six context teardowns over 30 s in
    `dashboard-noisy-panels` and `incident-notes`, and two `incident-report`
    figures not shown in time. Those three files passed 27 of 27 run alone.
    The assistant specs pass 30 of 30.
- Known noise, checked against main:
  - CEL compile deadline (1 s) failures appeared only under load (keep-domain 2,
    keep-api 1, delivery `test_product`/`test_display_names`); each passes alone,
    and on a quiet machine the worktree and main pass the same files.
  - `test_incident_reports.py::test_ninety_day_report_on_twenty_thousand_cycles_is_within_budget`
    took 2.70 s against its 2.0 s budget while a browser suite ran. Run alone
    on fresh databases it hits the statement timeout on the branch and on
    main (`91b6946`) alike, so it is not this change.
  - `scalability-users.spec.ts:153` fails intermittently on the base too
    (branch 4/18, base 2/18, same assertion); a test race, not this change.
- A19 real-backend journey on an isolated stack (dedicated database and search
  alias on the disposable PostgreSQL, worktree API and `next dev` on free ports,
  the local fake model): "assign the firing alerts to me" then approve passed in
  both provider modes (OpenAI 16 s, Anthropic 26 s); the Feed shows the 4 alerts
  Acknowledged with highlighted cells and the card "Done · 4 of 4 applied".
- Review: one round by two independent reviewers. Five frontend findings and
  four backend findings were confirmed, each with a test that failed first, and
  fixed (frontend `fac095c`, api `6b0649a`, delivery `fa828ae`).
- An independent verifier then re-ran the criteria and found nothing unmet.
  It named three test gaps, all now closed with tests only:
  - A14 (api `55c9a7b`): through the real route, the 9th concurrent turn
    answers 429 `assistant_busy` with `Retry-After: 10`, and other routes keep
    answering during a turn.
  - A9 (delivery `c04820f`): proposal-path cases for turning a rule off and a
    maintenance window on.
  - A18 (frontend `0528e10`): "via assistant" on preset, dashboard,
    maintenance and correlation history, the rule warning rows, and the
    five-minute Feed highlight expiry.
  Results: keep-api `test_assistant_core.py` 42 passed; configuration integration 13
  passed; assistant browser specs 39 passed.
- CI on the pinned build (2026-12-08/09): all 11 PRs passed both their push
  and pull_request runs. Delivery's run includes the locked install, the unit
  tests, and `workspace.py bootstrap` followed by `check_contracts.py`,
  `verify_boundaries.py` and `verify_documents.py` on the pinned heads.
  Frontend's run regenerates `src/lib/generated.ts` from the pinned contracts
  with no diff.
- Smoke before the merge, on the user's stack at main and 0071: skipped at the
  user's request after three runs. Each one was blocked or failed by the stack:
  the host was short of memory, the Docker VM was paged out, and Kafka's
  controller kept changing.
  - 366f4ab9: the API's single 5 s `/livez` probe got no answer.
  - 653fb710: the indexer worker had exited after a Kafka session timeout.
  - 8f1c2435: S1 6/7. The `local-editor` sign-in took 5.8 s against the
    test's 5 s, while the API briefly lost Elasticsearch.
- Smoke after the merge (2026-12-09): the stack was redeployed from main.
  - The main checkouts were fast-forwarded, and openai and anthropic were
    installed from keep-api's lock.
  - `local-runtime.ps1 -Action Start -Restart` migrated `keep_local` to 0072.
  - Run 80da83fe passed in 163 s: S1 7/7, S2 1/1, S3 1/1 and S4 1/1.
  - Its `stack_includes_change: no` comes from other sessions' unmerged work
    outside the stack checkouts. The stack checkouts were the REV-79 merge
    heads.
  - The assistant was off on that stack, because `KEEP_LOCAL_ASSISTANT_PROVIDER`
    was unset.
- Not verified:
  - a real model endpoint and the production gateway treatments;
  - the internal package mirror carrying openai and anthropic;
  - the assistant on the redeployed local stack.

## 2026-12-08 Incident report budget test seeds outside the API statement limit

Since 2026-10-31, `test_ninety_day_report_on_twenty_thousand_cycles_is_within_budget`
(REV-53) had failed with `QueryCanceled` before the report was ever measured (see the
REV-55 and REV-70 entries). It bulk-loaded 20,000 incidents and cycles and about
210,000 activity rows through `Database.transaction()`, whose 4-second
`statement_timeout` guards application units of work. The PostgreSQL log named the
cancelled statement: the 20,000-row `INSERT INTO incidents`. The test now seeds on its
own connection, in one transaction in UTC. The 2.0 s report budget, the warm-up call
and the assertions are unchanged, and no product code changed.

- Executed on 2026-12-08 on a host short of memory (29 GB committed on 15.6 GB, Docker's
  VM mostly paged out), against a disposable PostgreSQL 18.2 container whose fsyncs
  averaged 0.33–0.45 s. On main `91b6946`, the test run alone failed on the cancelled
  INSERT. Without the limit, the same seeding statements took 0.3–162 s each.
- The report is not at fault. Its cycles query planned in 6–14 ms and ran in 315–343 ms
  (limit 1.2 s); the assignment history ran in 25 ms (limit 0.7 s). Through the API, on
  the seeded data, the report took 0.76–1.36 s warm.
- With the change, under that load, run alone on three new empty databases: passed at
  1.428 s and 1.505 s. The third answered 503 `query_deadline`: during a checkpoint,
  planning the measured call's cycles query took 783 ms, so the query passed its 1.2 s
  limit. On a fourth new database the whole file had 3 passed and 2 failed: this case
  again, on 823 ms of planning for its warm-up call, and
  `test_report_figures_match_seeded_history`, on `cel_compilation_unavailable` (the
  native CEL compiler's one-second deadline) while creating a rule.
- With the change, once the disk recovered (a new container whose `pg_test_fsync`
  fdatasync rate had climbed from 1–8/s to 352/s), run alone on three new empty
  databases one after another: passed at 1.149 s, 0.736 s and 0.931 s (whole runs
  166–243 s). The whole file was not rerun on the quiet disk. `verify_documents.py`
  reported no document errors; `check_context.py` was not run on this branch.

## 2026-11-19 Noisy presets sound on dashboards (REV-78)

A dashboard sounds the shared REV-58 alarm once while any unmuted Alert count or
Alert table panel on a noisy preset has matching alerts. Each such panel has a
bell at the end of its title row that mutes it on this screen, and a status chip
beside the dashboard name (and in the fullscreen bar) shows the alarm's state with
Mute all / Unmute all. Mutes last for the browser tab, including leaving the
dashboard and coming back, and are never saved; a reload unmutes. The count batch and the
dashboard preview gain `preset_noisy` on each counted panel result; the response
is not in the OpenAPI contract, so contracts don't change. Branch
`feat/noisy-dashboard-panels` in design (from `35fce72`), api (from `0a8b68a`),
frontend (from `6f3a661`) and delivery (from `f536f1b`); not committed or pushed.
No migration and no head pins yet.

- Executed on 2026-11-19 on the branch code, in `.wt/noisy-dashboard/` worktrees:
  - keep-api: the new `test_noisy_dashboard_panels.py` (count batch and preview
    through `_dashboard_counts`) failed with `KeyError: 'preset_noisy'` before the
    change and passes after; unit 386 passed; ruff passed.
  - keep-frontend: typecheck, prettier on the changed files and `npm run build`
    passed. The new `dashboard-noisy-panels.spec.ts` (13 tests in view and edit
    roles, with an Audio stub counting instances and `play()` calls) passed 26 of
    26 with `--repeat-each 2`. Fifteen existing dashboard and preset specs (136
    tests, including `noisy-presets`) passed one file at a time.
  - An independent verifier re-ran the checks and probes (stretched-link clicks,
    failed and slow table loads, blocked sound, fullscreen after a draft edit) and
    found one gap: a mute was lost when leaving the dashboard and coming back in
    the same tab. Mutes now stay for the tab; the spec step that checks it failed
    without the fix ("Alarm playing · 1 panel") and passes with it. After the
    fix, the new spec, `dashboard-counts`, `dashboard-table-panels`,
    `dashboard-layout`, `configuration-history` and `noisy-presets` passed again.
  - One unrelated API unit test (`test_alert_ownership.py`, a lifecycle filter
    case) failed once in the verifier's first full run and passed alone and in
    the next full run (386 passed); the cause wasn't captured.
  - Design `check_docs.py`, and delivery `verify_documents.py` (REV-01..78) and
    `check_context.py`, passed.
- Local stack, worktree API on 58110 and worktree UI on 3447 against the shared
  database:
  - Two noisy Global presets with 57 and 72 matching alerts on one dashboard:
    the count batch carried `"preset_noisy": true` for both. One audio element
    played, and the header read "Alarm playing · 2 panels".
  - Each bell muted only its panel (icon only, URL unchanged). Mute all paused
    the element; Unmute all played it again.
  - Fullscreen showed the same chip and bells, with no new element or `play()`.
  - Turning one preset's Noisy off in its editor removed that panel's bell after
    a refresh ("Alarm playing · 1 panel").
- Smoke runs `8c00c61c`, `e0c06f73` and `4e7261c0` (after the final code edit)
  passed S1–S4 against the main stack, so they don't include this change
  (`stack_includes_change: no`).
- The journey's dashboard "REV-78 journey" and its two presets stay in local
  Global: the local stack refuses dashboard and preset deletes with
  `recovery_not_ready` (its recovery capability gate is off).
- Not verified: CI, and sound on a real wall screen that never gets a click
  (the "waiting for a click" chip is covered only with a stubbed refusal).

## 2026-11-19 One-command smoke run and a mandatory Haiku smoke-runner

`scripts/smoke.py run` runs S1–S4 against the running local stack and writes a
report; S3's browser check and the S4 incident lifecycle are now written tests
(`local-v2-browser.spec.ts`, `local-incident.spec.ts`), and S1/S2 assert what the
runbook listed as manual. Bootstrap installs a `smoke-runner` subagent (Haiku) and
the `smoke_gate.py` hooks at the workspace root: after an app change a session
can't finish until that subagent has run the command on the current content. See
the development runbook, "Run smoke locally" and "The finish gate" (one section
named "One command and the finish gate" until 2026-12-10). Branch
`feat/smoke-runner` in frontend and delivery; tooling only, no REV entry.

- Executed on 2026-11-19 on the branch code:
  - Delivery unit tests: 475 passed, 1 skipped (a symlink case this Windows host
    doesn't permit) in about 70 seconds, including 49 for `smoke.py`, 37 for the
    gate and 9 for the install. Ruff passed on the smoke scripts and `workspace.py`.
  - Bootstrap in the real workspace installed the agent, the hooks (keeping
    `enabledPlugins` and the worktree hooks) and the allow rule; a second run
    changed no root file.
  - From the main checkouts on the branch: run `65889c27` passed in 166 seconds.
    Three headless Claude Code sessions at the workspace root (two editing the
    main delivery checkout, one a `.wt` worktree) were each blocked once, ran the
    smoke-runner on Haiku in the background without a permission prompt, were
    allowed to stop while it ran, and finished after runs `3d5644fd`, `48cb13d3`
    and `f1c070cd` passed.
  - The sessions and a review found five gate problems, each fixed with a test
    that fails without the fix: the CLI writes no `finished` flag for subagents;
    follow-up questions counted as waiting for the user; parallel hooks could
    lose a worktree baseline; any background task mentioning "smoke" held the
    gate open; `<synthetic>` model entries disqualified a Haiku run.
  - Docs and context checks, frontend typecheck, and each local Playwright config
    without its opt-in (all skipped, exit 0) passed.
- A session already open when bootstrap runs gets the hooks but not the subagent
  (agents load at session start); its gate lets it finish after five blocks.
  - Each new or changed spec passed on its own against the local stack from the
    worktree; S4 passed with the S2 alert and with its own alert, and a cleanup
    of an incident whose title wasn't the ledger's was refused.
  - Full run `aa406489` from the worktree: S1 7 tests, S2 1, S3 (verify and send,
    then 1 browser test) and S4 1 passed, in 164 seconds; the membership repair
    found "ok" at start and end.
- Each run keeps five or six synthetic alerts and one resolved incident in the
  local stack, named with its run ID (accepted retention, 2026-10-12).

## 2026-11-18 V1 alerts kept as sent, shown as v1, and Grafana v1 (REV-77)

V1 alerts are stored as sent (`object`; error, major, warning and clear) instead of
being mapped into v2 words. Global shows v1 fields in details, columns, sort,
group-by and quick views. Grafana's standard webhook posts to `POST /api/ingest/v1/grafana`
into Global. Branch `feat/v1-alerts-as-sent` in design (#48), contracts (#24),
migrations (#19, `0071_v1_native_fields`), domain (#35), api (#32), ingestion (#28),
frontend (#46) and delivery, all from current `main`. Processor (#27), correlation
(#26) and indexer (#31) only pin keep-domain `db5c14a`. This change pins the pushed
heads in `pyproject.toml`, the lock and the workspace manifest; not merged.

- Deploy order: 0071, the services, a search rebuild (the strict mapping gains
  `object`), then `python -m keep.v1_native_conversion --actor <uuid> --dry-run`,
  then the real run. Old rows read as v1 until converted, and the source processor
  converts a row on its next update. A row stays in the old words while a started
  maintenance window written in them would change its match; `--reverse` restores
  the old words.
- Executed on 2026-11-18 on the branch code (editable in delivery's environment):
  - Unit tests: contracts 73, migrations 5, api 384, ingestion 114, processor 55,
    correlation 8, indexer 96 and delivery 374 (63 skipped) passed. Domain passed
    1,046 of 1,047; the failure was the one-second CEL compile deadline under load,
    and that test passed 3 of 3 alone.
  - Integration: migrations 49 and api conversion 3 passed. `check_contracts.py`,
    `verify_boundaries.py`, `verify_documents.py` (REV-01..77), `check_context.py`
    and design `check_docs.py` passed.
  - Full Playwright: 338 passed, 13 skipped and 1 failed (`scalability-users`
    under load). That spec passed 15 of 15 on base and on the branch on an idle
    machine.
- Local stack, after a `pg_dump` backup:
  - Migrated to 0071, search rebuilt, and the conversion run. It converted 81
    Global alerts and 3 presets, and a rerun changed 0.
  - A native v1 alert is stored with `object`, no `component`, and `major`. A
    Grafana firing then resolved alert gives provider `grafana` with `major`
    kept. A missing `object` label returns 422 at index 0 with `labels.object`.
  - Smoke checks: S1 7/7 and S2 1/1 passed, and S4 passed in the browser on
    Global.
  - A manual browser check of Global read quick views Error 72, Major 8 and
    Warning 6. Group by and columns offer Object, and details show Object with
    no Component. Local Demo is unchanged.
- Not verified:
  - S3 (v2 sending): the Local Demo sender operator has been in setup
    `operator_capabilities_unverified` since 2026-11-10, before this change.
  - CI on the PRs.
  - Indexer integration: it fails 21 tests on base and branch alike
    (`bootstrap_development_https_quiescence_required`).
  - The client guide `index.html` is not rebuilt (`marked` is not installed
    locally).
  - Production: 0071's CHECK scans `alerts` under ACCESS EXCLUSIVE.

## 2026-11-17 Daily directory refresh and no disabled or deleted people (REV-75, REV-76)

The directory refresh now runs once a day as an OpenShift CronJob, and Keep no longer
handles people the directory reports disabled or no longer finds. Branch
`feat/daily-directory-refresh` in design (from `0290d21`, #47), domain (from
`dd868be`, #34), api (from `7f7fa11`, #31) and delivery (from `88c376d`); not merged.
keep-api and ingestion (#27), processor (#26), correlation (#25) and indexer (#30) pin
keep-domain `28b0471`. This change pins the pushed heads in `pyproject.toml`, the lock
and the workspace manifest.

- REV-75: `deploy/openshift/directory-refresh.template.json` runs
  `python -m keep.identity.worker --once --budget-seconds ${RUN_BUDGET_SECONDS}` at
  02:00 by default (`concurrencyPolicy: Forbid`, `backoffLimit: 0`, starting and
  active deadlines from parameters, budget 1,800 s, no bootstrap). Both refresh entry
  points write REV-74 records with role `directory-refresh` to the Product API's index
  (`directory_root_failed`, `directory_refresh_completed`,
  `directory_refresh_failed`), with the logger `keep.identity.worker`. A budget or
  SIGTERM stops the run between ADAPI calls. The load-test bundle renders the CronJob
  suspended.
- REV-76: no `userAccountControl` check, no session ending and no person tombstones.
  A person the directory doesn't find is never stored or negated; deleted groups keep
  their handling. Exact single-person reads use ADAPI `GET /users/user`. Its 404 (the
  user's answer: no such person) reads as "no row"; every other non-200 and every
  malformed body stays "directory unavailable". Sign-in answers 503
  `sign_in_unavailable` when the stored person stays unusable after its publication.
  Sign-in, a pick and the refresh lift a stored ineligible or deleted person row.
- Executed on 2026-11-17 on the branch heads (design `d32e864`, domain `28b0471`, api
  `f9ad28b`, delivery `aabc7b2`, editable in delivery's environment): domain unit
  1,014 passed; delivery unit 374 passed, 63 skipped; the identity integration
  modules (`test_adapi_fixture`, `test_password_login`, `test_save_on_pick`,
  `test_adapi_publication`) in one process: 51 passed in the last of three runs. In
  the first, a25 failed once (the `keep.worker directory --once` subprocess printed
  nothing and logged `worker_capability_unavailable`; pytest truncated its stderr, so
  the cause wasn't captured), and the next two runs, which recorded each worker
  subprocess's full output, passed it. Before the 404 change,
  `scripts/workspace.py --root .. test` exit 0, and `check_contracts.py` and
  `verify_boundaries.py` passed. An isolated runtime (own database, dropped after;
  branch mock ADAPI and branch Product API on spare ports; the refresh with the
  CronJob's command and environment on the worker login) passed 31 of 31 checks:
  membership removal and re-adding change access on the next refresh while the
  session stays open; both entry points' records reach `keep-logs-api`; a stopped
  ADAPI exits 1 with checkpoints unchanged; a person ADAPI reports disabled signs in
  with one `/users/user` read; a person ADAPI answers 404 for gets 403
  `account_not_in_directory` and their stored row is unchanged; no ClientId,
  password or DSN in the output. `check_docs.py`, `verify_documents.py` and
  `check_context.py` passed.
- Not verified: a27's 1 s guard-hold bound is timing noise on this machine (it
  passed in the last run; earlier alternating runs gave 0.8–1.6 s on main and the
  branch alike); the cause of the one a25 failure; the smoke baseline and the
  S1 browser journey on branch code (the running local stack runs main); CI on the
  PRs; the real ADAPI and Active Directory, including the 404 answer;
  the CronJob on a cluster.

## 2026-11-16 Lighthouse logo

The user asked for logo options and, after three rounds, picked the Lighthouse mark: a
navy tower with a signal-amber light, a blue band and a line of sea. It replaces the
typed "K" tile in the rail, on the signed-out screen, on the sign-in page and as the
favicon (`src/app/icon.svg`). Colours come from four brand roles in the frontend
theme, set separately for light and dark, and signal amber is used only in the mark.
The frontend's DESIGN.md and PRODUCT.md record the choice. No specification describes
the logo, and routes, API calls, permissions and copy are unchanged, so no design
change was needed. Merged with a merge commit after both CI `verify` runs passed:
frontend #45 (`975af9e`, on top of REV-74's `a5a476e`); this change pins that head
in the manifest.

- Executed on 2026-11-16 on the branch rebased onto `a5a476e`: `npm ci`, client
  generation with no diff, Prettier with line endings ignored (the Windows checkout
  uses CRLF), typecheck and build passed. `navigation-session`, `sign-in`, `theme`,
  `workspace`, `redesign` and `ui-cleanup` passed 62/62 in Chrome. Light and dark
  screenshots against a mocked session showed the mark at 34 px in the rail and
  40 px on sign-in, and the favicon switching colours with the colour scheme. Not
  checked on the signed-in local stack.
- The three client-guide screenshots were taken at frontend `1717203` and still show
  the K mark; they have not been retaken.

## 2026-11-16 Observability: logs, metrics and real user monitoring (REV-74)

The user asked for full logs and metrics on every service, including real user
monitoring. Every service writes catalogued events as ECS JSON records (the field
registry and event catalog live in keep-domain), sends them through one Fluent Bit
to Elasticsearch, one index for each service (`keep-logs-<service>`), and serves
Prometheus metrics on its own metrics port. An alert leaves its steps inside each
service, the Product API's actions on an alert are in the same trail, every event
is counted and timed, the browser reports through `POST /api/rum-events`, and
every sign-in outcome is an event that names no username. All of it is off unless
configured. The local stack runs Fluent Bit (127.0.0.1:59880) and Prometheus
(127.0.0.1:59090) with rules and the pipeline dashboard. What is built and what is
left is in the [implementation plan](../docs/observability-implementation-plan.md).
Branch `feat/observability` in design (from `f3cad1e`), contracts (from `3a6d24b`),
domain (from `a50e628`), api (from `6569e72`), ingestion (from `5be3ba4`),
processor (from `d121486`), correlation (from `ec92196`), indexer (from `6c792e5`),
frontend (from `d336c38`) and this repository (from `c1ccf05`); migrations is
unchanged. keep-domain pins keep-contracts `89adb37`; api and the four services pin
keep-domain `762f122` (the relock adds prometheus-client); the frontend pins
keep-contracts `89adb37` and regenerates its client; this repository's
`pyproject.toml`, lock and workspace manifest pin every branch head. Merge order:
design, contracts, domain, then api and the four services, frontend, and this
repository last.

- Executed on 2026-11-16, before the pin commits, against the sibling checkouts
  through the documented editable override: unit suites domain 988, contracts 58,
  api 382, ingestion 109, processor 55, correlation 8, indexer 96 and this
  repository 353 (1 skipped), with unregistered events and fields failing the
  tests; ruff clean. Real PostgreSQL 18.2 in a throwaway container: the alert-flow,
  API-command and RUM endpoint tests, 26 pipeline, maintenance and
  correlation-runtime tests (2 skipped), processor 3 and api 5 (8 skipped).
  Frontend typecheck and format check pass; the browser suite ran 328 passed, 13
  skipped and 1 failed (`scalability-users.spec.ts`, "one invalidation uses one
  feed and one count batch", which fails as often on main: 2 of 8 runs each way).
  The 21 Prometheus rules pass their unit tests.
- Local stack on 2026-11-16: eleven containers and six Prometheus targets up; one
  alert left its eleven ordered steps across the ingestion, processor, correlation
  and indexer indices; a 38-request mix moved eleven counters by exactly the number
  sent; a signed-in browser's batch of 22 events was accepted; a rejected and a
  successful sign-in each left one event and its request record under one request
  ID; no username or display name of the local directory is in any log index.
- Not executed: the locks of the pin commits were resolved but the suites were not
  rerun from them; S1 to S4; anything on OpenShift, where the Fluent Bit
  Deployment, scrape settings and logs-cluster credentials are not written yet.

## 2026-11-16 Keep password sign-in and the ADAPI directory replace Keycloak (REV-73)

The user asked to remove Keycloak: people sign in on Keep's own `/sign-in` page with
their company username and password (`POST /auth/login`: one LDAP simple bind, a
WhoAmI check, then an ADAPI lookup by lowercase samAccountName), sessions last 24
hours with no idle timeout, sign-out is local, and ADAPI is the only directory.
The picker searches ADAPI (cached in Redis for 2 hours) and saves a pick inline
within 7 seconds, otherwise in the background, shown as pending. A manual refresh
(`directory --once`) rereads saved people and groups. Migration 0070 drops the
OpenID Connect tables and session columns. Locally, OpenLDAP (127.0.0.1:58389) and a
mock ADAPI (127.0.0.1:58092) stand in for AD and ADAPI, and the existing local
principals were remapped in place (same ids). Branch `codex/ldap-adapi-login` in
design (from `94ba5da`), migrations (from `4606530`), domain (from `87c5ef4`), api
(from `3492b14`), contracts (from `b6940ef`), frontend (from `fd95d8d`) and this
repository (from `30b56ee`), plus domain-pin-only branches in ingestion, processor,
correlation and indexer. api and those four pin keep-domain `47b8257` (the relock
drops authlib from runtime dependencies), the frontend pins keep-contracts `419da98`,
and this repository's `pyproject.toml`, lock and workspace manifest pin every branch
head. Merge order: design, migrations, domain, then api and the four services,
contracts, frontend, and this repository last.

- Executed on 2026-11-16: domain unit 892 passed; api unit 353 passed; this
  repository's unit tests 350 passed, 1 skipped; ruff clean in all three.
  `scripts/workspace.py test` passed in all nine repositories with unit tests (with
  the local stack running, native-CEL compile deadlines failed 2–3 tests in domain or
  indexer; with it stopped, none failed). Identity
  integration set (13 files, OpenLDAP + mock ADAPI + PostgreSQL 18) 117 passed; the
  10,000-member publication held the identity guard 0.52–0.56 s. Save on pick 19
  passed, local identity setup and remap 19 passed, keep-migrations 53 passed (0001–0069
  checksums unchanged). `check_contracts.py`, `verify_boundaries.py` and
  `check_context.py` exit 0; `verify_documents.py` errors []; design `check_docs.py`
  passed. Frontend at `8e36bc7`: typecheck clean, `next build` passed, Prettier passed
  with line endings ignored (the Windows checkout uses CRLF), and the full Playwright
  suite passed 329 with 13 skipped (they need the local stack).
- Two review rounds. Fixed with a failing test first: an ADAPI call slower than its
  inline timeout now hands the save to the background (202) instead of 503; a deleted
  stored group recreated in the directory is listed as unsaved and saved again on pick
  (the second round found the picker couldn't reach the first fix); the local launcher
  finds an earlier launcher's processes; a finished local remap ignores later edits to
  the local files.
- Local stack run from the branch worktrees after a `pg_dump` of `keep_local` and a
  copy of `.local`: 0070 applied, remap 6 of 6, bootstrap refresh published 4 units
  with no failed roots, and grant, assignment and dashboard owners were identical
  before and after. Smoke S1 found that a click before hydration submitted the
  sign-in form as GET with the credentials in the URL; the form now posts, reads its
  fields at submit and keeps its button disabled until the script runs. After the
  fix S1 passed 7 of 7 and S2 1 of 1. S3 was not run: the local operator has been
  `setup_pending` since 2026-11-10.
- An independent verifier on the running stack: local-admin signs in as super-admin;
  wrong password, empty password and the disabled account get the same 401 with no
  session; sign-out is local and the old cookie is refused; the Hebrew/English
  password signs in; picker search by display name escapes `x)(objectClass=*`; a new
  mock group was saved on pick, granted, and its member got the role, while a viewer
  gets 403 from resolve; a refresh after disabling a user ended their session; a
  repeated search was served from the cache; a signed-out workspace URL returns there
  after sign-in; the production build served `/sign-in` 200 with `/auth` and `/api`
  answered by Python; S4 (manual incident lifecycle) passed in Global; no Keycloak
  container runs. Its 56-test integration rerun and migrations 53 passed.
- Not verified: real AD/ADAPI response shapes and WhoAmI form (mock built from the
  user's description); S3; the picker save of a recreated group in a browser (API
  test only). Client guide `sign-in.png` retaken from `/sign-in`.

## 2026-11-11 Global administration shows Integrations and Platform (REV-72)

The user asked that global super-admins get the Admin page in the Global tenant with
the Integrations and Platform tabs, and that the other tabs not be visible there.
Global's rail now shows Admin only to global super-admins; it opens Integrations, and
the tab bar holds Integrations and Platform. Global's Operators, Permissions and
Access audit addresses show Page unavailable for everyone, which removes the
read-only Global access-policy page. Specific tenants are unchanged. Frontend-only on
`codex/global-admin-tabs` in frontend (from `11335d3`), design (from `9d438a4`) and
this repository (from `6c30b01`); no API, contract or migration change. This
repository pins the frontend `b90bdde` and design `8609228` heads.

- Executed on 2026-11-11: frontend typecheck passed. New Playwright cases in
  `navigation-session.spec.ts` cover the Global super-admin tabs, Platform, the three
  unavailable addresses, a specific tenant's five tabs, and no Admin link in Global
  for a non-super-admin. Fixtures that opened operator pages in Global (which the API
  never allows) moved to a specific tenant. Against the running local dev server
  (`PLAYWRIGHT_CHANNEL=chrome`), the full suite passed 310 of 323 with 11 skipped and
  2 failed: `one batched request refreshes every ServiceNow panel` fails the same way
  on unmodified main against that server, and `picking up a settling panel preserves
  its visible position` passed when rerun alone. `next build` passed, and Prettier
  passed with line endings ignored (the Windows checkout uses CRLF). Design
  `check_docs.py`, delivery `verify_documents.py` and `check_context.py` passed.
- Local journey on the running stack (UI on `https://localhost:3443` serving the
  branch, API on 58000), signed in as the local super-admin through Keycloak: Global's
  Admin opened Integrations with only the Integrations and Platform tabs; Platform
  showed source processing, tenant creation and platform health; Global's
  `/permissions`, `/operators` and `/audit` showed Page unavailable; Local Demo's Admin
  opened Operators with all five tabs; phone width (375 px) without horizontal
  scrolling. Not covered live: a non-super-admin in Global (covered by the mocked
  Playwright case) and the S1-S4 suites.

## 2026-11-11 A new tenant starts without an administrator (REV-71)

The user asked that creating a tenant on Admin › Platform go straight to the new
tenant's Permissions page, without adding the super-admin as its administrator, and
require adding one there; asked whether to pick the administrator in the create form
instead, they chose this flow. `POST /api/tenants` accepts an empty `initial_grants`
list (a non-empty list still needs an eligible administrator), `GET
/api/tenants/{id}/permissions` adds `meta.has_local_admin`, and the existing rule that
every permission batch leaves an eligible local administrator makes the first save add
one. The Platform form sends no grants, rereads the session and opens the new tenant's
Permissions page; that page warns while no administrator exists, starts the new grant
at Admin, keeps Save disabled until the draft sets an Admin grant, and asks before
leaving. Built on `codex/tenant-admin-step` in design, api, contracts, frontend and
this repository; no migration and no domain change. The frontend pins contracts
`f9d6984`, and this repository pins every `codex/tenant-admin-step` head.

- Executed on 2026-11-11 against a throwaway PostgreSQL 18.2: new delivery integration
  `test_tenant_without_admin` (3 cases: empty creation, replay, audit and roster;
  first batch must add an admin; non-empty grants still need one) passed with
  `test_tenant_bootstrap_role`, `test_permission_revision` and `test_audit_browsing`,
  11 passed under the restricted `keep_api` role; the 3 new cases fail on unmodified
  main. API unit 314 passed (8 native-CEL cases first failed on the CEL one-second
  deadline while the browser suite ran in parallel, also on main, and passed when run
  alone). Contracts 58 passed. `generate_contracts.py` changed only `minItems` on
  `initial_grants`; `check_contracts.py`, `verify_boundaries.py`,
  `verify_documents.py` with `check_context.py`, delivery context and qualification
  unit tests (29 passed, 1 skipped) and design `check_docs.py` passed. Frontend
  typecheck and `next build` passed; `npm run generate` produced no change. An
  independent review found two low-severity frontend issues, both fixed: a repair
  reason typed while creation was pending was not asked about before leaving (the new
  regression spec fails on the earlier code), and the refresh before routing opened the
  page even when the session read failed or was cut short (now it retries a superseded
  read once and otherwise stays on Platform). After the fixes the workspace, navigation
  and audit specs passed 41/41, and the full Playwright suite passed 310 of 321 with
  11 skipped (before the fixes one `scalability-users` timing case failed while the
  API unit suite ran in parallel; it passed 9/9 alone).
- Local journey: the branch API on 58100 with a throwaway database seeded with
  synthetic principals and a synthetic super-admin session, and the branch UI on
  `https://127.0.0.1:3543`. Checked: Platform help text; creating Payments opened its
  Permissions page with the warning, Admin preselected and Save disabled, and no grant
  for the creator; Feed and the Platform tab asked with the no-administrator question
  and stayed on Cancel; a pending View grant kept Save disabled, switching it to Admin
  enabled it, saving removed the warning and leaving no longer asked; creating
  Logistics and switching tenant with Leave left it without grants, and its
  Permissions page warned again on return; phone width without horizontal scrolling;
  audit recorded `tenant-created` with an empty grant list and one
  `permissions-changed`. After the review fixes, creating Billing again opened its
  Permissions page with the warning. Not covered: closing the tab (browser
  beforeunload prompt), a real Keycloak sign-in, and the S1-S4 suites.

## 2026-11-10 ServiceNow tickets on incidents (REV-70)

The user described KeepHQ's incident ticketing, approved the mock canvas (renaming the
Create dialog's first field to "Ticket Title") and the plan, and asked to build it. An
incident carries one ServiceNow ticket in new `incidents` columns (migration 0069):
`POST /incidents/{id}/ticket` links, changes or unlinks it under the incident command
contract (edit permission, expected revision, idempotent command, one `ticket`
activity per change, not qualifying activity); links must point into
`KEEP_SERVICENOW_URL` (422 `ticket_url_invalid`; 409 `servicenow_not_configured` when
unset, while unlinking still works); `GET /servicenow/status` gives the browser the
address. Keep never calls ServiceNow: Create opens its prefilled `incident.do` form and
links the new ticket back in the dialog's second step. Built on `codex/incident-ticket`
in design, migrations, domain, contracts, api, frontend and this repository, first as
REV-68/0067 and renumbered to REV-70/0069 after Grafana panels (REV-68, 0067) and
incident count panels (REV-69, 0068) merged; all seven branches were rebased on main.
The api and worker repositories pin domain `9e6f241`, the frontend pins contracts
`6db4c7c`, and this repository pins every `codex/incident-ticket` head.

- Executed on 2026-11-10 on the rebased code: migrations unit 5 passed, and the alembic
  integration cases for the ticket columns, Grafana and incident count panels, fresh
  install and the two-process lock passed 10/10 against a throwaway PostgreSQL 18 (the
  full suite passed 48/50 before rebasing; the 2 failures were stale chain-length
  assertions, fixed and rerun). Domain unit 842 passed (one run had a single timing
  failure that passed on two reruns). API unit 314 passed. Contracts 58 passed.
  Delivery unit 297 passed, 65 skipped. Delivery integration
  `test_incident_tickets` (18 cases: link, change, unlink, retry, no-op, stale revision,
  10 invalid links, resolved and reopened incidents, viewer 403, unset ServiceNow, list
  rows) with the incident listing, note revision, display name and product suites:
  37 passed, 20 skipped. `generate_http_contracts.py` added only the ticket route, the
  status route and the ticket read fields; `check_contracts.py`, `verify_boundaries.py`,
  `check_context.py`, `verify_documents.py` and design `check_docs.py` passed. Frontend
  typecheck, the 5 new helper specs and `next build` passed; Prettier passed on the
  committed changed files. Before rebasing, `test_incident_reports` 20,000-cycle budget
  case failed here and also failed on unmodified main.
- Local journey: a copy of the local database (`keep_ticket_journey`, the ticket
  columns applied by hand, since dropped) with the branch API on 58030 and UI on
  `https://127.0.0.1:3447`, signed in through synthetic sessions inserted into that copy
  for the local administrator and viewer (Keycloak allows only port 3443, which another
  dev server held). Checked: the row and buttons; another host refused with the
  button disabled; a bare number linked with the pill opening the stored address in a
  new tab without a referrer; last activity unchanged; Link a different ticket with a
  link lacking a number offering the number field; a ticket linked through the API
  behind an open dialog giving the conflict notice, keeping the entry, and saving only
  on Link and replace (this found and fixed a dialog that saved with the live revision);
  unlink; Create prefilling Ticket Title and Description, opening
  `incident.do?sys_id=-1` with `^` written as `^^`, then linking the new ticket; the
  Integrations card; a viewer seeing only the link; phone width without horizontal
  scrolling; dark theme. Re-checked on the rebased code: all three Integrations cards
  and a link and unlink. Not covered: a real ServiceNow instance (the form was
  captured, not opened) and the S1-S4 suites.

## 2026-11-10 Incident count panels (REV-69)

The user asked for a dashboard panel that shows how many incidents the alerts of a
preset are in, shaped the mock through canvas comments (Firing, Investigating or both,
as two plain checkboxes) and asked to build it. An `incident_count` panel references a
preset and counts the distinct incidents that actively own at least one alert the
preset counts and whose status is chosen (`open`, shown as Firing, `investigating`, or
both); resolved incidents never count. The count batch adds an exact `terms`
aggregation on `active_incident_id` (at most 10,000 incidents; more is a per-panel
`incident_count_too_large` error), and a PostgreSQL read keeps incidents with a
matching status and an unretired identity. Results carry `count`, `alerts` and
`linked_alerts`; `POST /alerts/counts` takes `incident_status` for the dialog preview.
Migration 0068 widens the panel checks. Built on `codex/incident-count-panel` in
design, migrations, domain, contracts, api, frontend and this repository after
REV-68 (Grafana panels, migration 0067), which was built in parallel and merged first;
the worker repositories carry only the domain pin and this repository pins every head (frontend
with main merged in, so it keeps frontend #37's tab icon).

- Executed on 2026-11-10 on the stacked branch code: migrations unit 5 passed and the
  alembic integration cases for incident count, Grafana, ServiceNow and table panels,
  fresh install and the two-process lock passed against a throwaway PostgreSQL 18;
  the full migration suite passed 50/50 before stacking. Domain unit 820 passed. API
  unit 313 passed with one alert-ownership case that passed 11/11 on rerun (native CEL
  compile timing). Contracts 58 passed. Delivery integration tests for incident count
  panels, counts, panel types, tables, Grafana panels and configuration deletion
  passed 52/52 across two runs (one cold-start CEL timeout passed on rerun).
  `generate_http_contracts.py` added only `IncidentCountPanel` and the quick-count
  `incident_status`; `check_contracts.py`, `verify_boundaries.py`, `check_context.py`
  and `verify_documents.py` passed. Frontend typecheck and `next build` passed; Prettier
  passed on the changed files (the Windows checkout's CRLF fails `format:check`
  repo-wide, as on main). Playwright on the dashboard, history, threshold and Grafana
  specs: 110 passed, including the 4 new incident count cases; 2 Grafana cases failed
  because they expected Keep's own origin to be `http://127.0.0.1:3447` while the
  Playwright server runs on 3100. The frontend branch now reads the origin from the
  page instead; `dashboard-grafana-panels` then passed 13/13.
- Local journey, before stacking on Grafana: a copy of the local database
  (`keep_icp`, migration 0067 of that build applied, since dropped) with the branch API
  on 58010 and UI on 3444, signed in as an editor. The dialog listed Incident count
  second; the live preview against the real Elasticsearch index showed 2 alerts in
  the Acknowledged preset, 1 of them in an incident, and 1 incident; unticking Firing
  showed 0. After moving that incident to Investigating, a saved Firing-only panel
  showed 0 and a Firing and investigating panel 1 after reload, with the threshold bar.
  Not covered: more than one incident owner in real data, and the 10,000 bound against
  a real index.

## 2026-11-10 Keep browser tab icon

The user reported that the app's browser tab showed the wrong icon. The frontend had no
app icon, so `/favicon.ico` fell through to the app page and browsers showed a generic
icon. Frontend #37 adds `src/app/icon.svg`, a byte-identical copy of the REV-67 Keep
icon the Keycloak sign-in theme already uses, so Next.js links it on every page. No
specification covers the tab icon, so no design change was needed. Merged with a merge
commit after CI `verify` passed: frontend #37 (`d77055a`, on top of REV-68's
`c28122a`); this change pins that head in the manifest.

- Executed on 2026-11-10 on the local dev server (https://localhost:3443): pages emit
  `<link rel="icon" href="/icon.svg?…" type="image/svg+xml">` and the icon rendered
  correctly at 160, 32 and 16 px in the browser. The smoke baseline and browser suites
  were not run for this static asset.

## 2026-11-10 Grafana panels (REV-68)

The user asked for a panel type like KeepHQ's Grafana panel widget, approved the canvas
at https://claude.ai/artifact/LPwZUY8L9QzEKYuJkkisF4 (without its theme option, with
the "Open in Grafana" button attached to the address box) and said "build it". A
`grafana` panel frames one live Grafana panel from a Grafana listed in
`KEEP_GRAFANA_PANEL_ORIGINS`, in the viewer's Keep theme, with the REV-68 address checks
in the browser and on save. Built on `codex/grafana-panel`: design (REV-68, dashboard
spec, verification plan, REV bound), migrations (0067), domain (`GrafanaPanel`,
`keep.configuration.grafana`, settings), contracts (regenerated OpenAPI), api (save
check, status and super-admin routes), frontend (type, dialog, frame, states, HTML
hint, Integrations card, generated client) and this repository (template description,
OpenShift runbook, local runtime and fake Grafana `scripts/local_grafana.py`, client
guide, integration test, REV bound). Not built: a `frame-src` Content-Security-Policy
(left for a user decision).

- Executed on 2026-11-10 on the branch code: migrations 50 passed including alembic
  tests on a throwaway PostgreSQL 18; domain 803 tests, one CEL timing failure that
  passed on rerun; api 309 passed on two of four runs, the others failing only in
  CEL-compiler deadline tests under machine load; contracts 58 passed; ruff clean.
  `check_contracts.py`, `verify_boundaries.py`, `check_context.py` and design
  `check_docs.py` passed; `verify_documents.py` reported REV-01..68 and only the missing
  workspace entrypoint of the worktree layout. Frontend typecheck and Prettier on
  changed files passed; the mocked Playwright suite passed 299 (11 skipped).
- Integration: `tests/integration/test_dashboard_grafana_panels.py` passed 14/14 on an
  isolated database; with the panel-type, panel-link and ServiceNow neighbours one run
  had a CEL deadline failure in setup that passed on rerun.
- Browser journey through the real API on a copy of the local database migrated to
  0067 (UI 3448, API 58030, fake Grafana 58091; the copy was dropped afterwards):
  embed code gave "Using" and the facts; the live preview and board framed the fake
  Grafana with the stated sandbox, `no-referrer`, lazy loading and `theme=light`, and
  `theme=dark` after switching Keep's theme; "Add Open in Grafana link" filled the
  panel link; the dashboard saved and read back as type `grafana`, 6 × 6; the API
  refused a non-allowed Grafana and a whole-dashboard address with
  `grafana_url_invalid`; the Integrations card showed the allowed list and the Grafana
  settings; after removing the fake Grafana from the list the board showed "Grafana
  panel blocked" with no frame, an unchanged address still saved, and an `ftp://`
  entry was listed as ignored. Not run: a real Grafana, and the S1–S4 smoke baseline.

## 2026-11-10 Client guide screenshots retaken after the Keep rename

The three PNG screenshots in the [daily user guide](../docs/client-guide/README.md)
still showed the Appchi name, the A brand mark and the pre-Ocean palette; the rename
script skips binary files. They were retaken from the running local stack at
keep-frontend `17172034c3537b4b96959e5df008b77299434c2c`, keep-api
`e5cf0719b85d2f5aa1d1929d85ccc0423cb7c6bb` and keep-domain
`e719bcfa9ce29599bcc17e93dd4b20e901dbe9fc` (all main, clean), in headless Chrome:

- `sign-in.png`: the Keycloak form from `/auth/login?fresh=true` at 1421x701, the size
  of the previous image (which was a JPEG under a `.png` name; it is now a real PNG).
- `feed-desktop.png` and `dashboard.png`: 1440x900, signed in as the synthetic
  `local-editor` user in Global. The data was created for the capture: eight native v1
  alerts (operator `guide-demo`), one of them assigned to `local-editor` through the UI,
  presets Critical, Firing and Acknowledged, and dashboard `Shift overview` with one count
  panel per preset. The Feed query leaves out an earlier smoke-test alert; the dashboard
  name was edited without saving to show **Unsaved changes**.

The Feed and Presets and dashboards captions, the guide contents note about the former
**Alerts** label and the [sources and maintenance](../docs/client-guide/sources-and-maintenance.md)
provenance table now describe the new images. `index.html` was rebuilt with
`build-guide.mjs` and marked 11.2.0; apart from those captions its text is unchanged, and
all seven embedded images decode at their full sizes. `build-guide.mjs` needed no change.

Starting the stack hit two leftovers of the workspace folder rename, now described in
[local runtime](../docs/local-runtime.md#fresh-start-after-the-keep-rename-rev-67): the
`postgres` and `kong-db` containers still mounted their secret files from
`appchi-workspace` (recreated with their volumes kept), and the `ca_file` paths in the
ignored `.local/keycloak/directory.json` and `.local/operators/binding.json` pointed
there too (corrected; the originals are kept beside them with a `.pre-path-fix-20261110`
suffix). After that, Start passed and all three workers reported healthy. Only the
documentation check `python qualification/verify_documents.py` was run, and it passed;
no application suite was needed for this change.

## 2026-11-10 CI secret renamed to `KEEP_REPOSITORIES_TOKEN`

The user added the CI repository-reader credential as `KEEP_REPOSITORIES_TOKEN` in the
eight private-dependency consumers (api, ingestion, processor, correlation, indexer,
domain, frontend, delivery), completing the last open REV-67 item. Their workflows and
the build/CI documents now read the new name; `APPCHI_REPOSITORIES_TOKEN` remains only
in dated records. Contracts set the token without using it (no private dependencies),
so that unused line was removed. Evidence: the hosted Checks runs on each repository's
`codex/keep-ci-secret` pull request.

## 2026-11-10 The system is named Keep (REV-67)

The user asked to rename the system from Appchi to Keep everywhere (repositories, local
folders, UI and documents), chose the full rename including internal identifiers and
stored format tags, and accepted that local data starts empty. All eleven repositories
were renamed on GitHub to `keep-*` (the organization rename to `keep-alert-operations`
is done by the user in GitHub's settings). Each repository has branch
`codex/rename-keep`: a rerunnable case-preserving rename of content and paths, then
migration `0066` (roles `keep_api`/`keep_worker`/`keep_recovery`, every policy on
`keep.tenant_id`, the visibility sampling check), the K brand mark, REV-67 in the
design register and the repository-layout rule, and a fresh-start fix in
`local_identity.py`. Migration SQL `0001`–`0065` and its checksums, `SOURCE.md`, git
history, dated screenshots and the historical architecture image are unchanged; the CI
secret keeps the name `APPCHI_REPOSITORIES_TOKEN` until it is re-added.

Checks on the branch code (editable sibling installs, before lock files were
regenerated against the renamed organization):

- Ruff and unit suites: contracts 58, domain 764, ingestion 103, processor 49,
  correlation 2, indexer 93, API 292, delivery 297 passed (65 skipped).
- Migrations on a disposable PostgreSQL 18.2: 49 passed, including the new REV-67 test
  that migrates two databases in one cluster. Separately, the grants and policies after
  `0066` equal those of `0065` with the names swapped (5,767 entries), on both the
  rename path and the path where another database already renamed the roles.
- `generate_contracts.py` reproduced the renamed schemas exactly; `check_contracts.py`,
  `verify_boundaries.py` and design `check_docs.py` passed; frontend `generate`
  (ignoring line endings), format check and typecheck passed. `verify_documents.py` and
  `check_context.py` need the renamed folders and were not run to completion.
- Local stack reset to empty `keep-` volumes (old `appchi-local-*` volumes and `.local`
  state kept as a rollback copy): migrated to `0066`, Kafka cutover on
  `keep.development.alerts.*`, three workers healthy. S1 passed 4, skipped the provider
  logout case (no enrolled console factor); S2 passed; S4 passed by hand (incident
  `e20ec357…` in Global: created High/unassigned, linked the S2 alert, note, resolve left
  the alert Acknowledged, reopen started cycle 2 with link and history kept). The browser
  showed Keep and the K mark on the app, sign-in and Keycloak pages (realm `keep-local`,
  client `keep-web`).
- S3 was blocked: on a freshly bootstrapped operator the Kong policy holds the key as
  `prepared`, so `keep-policy` answers 401 "Credential inactive" where
  `local_v2_verify.py verify` expects the readiness gate's 503. The eight rejection
  checks before it passed. The plugin logic is unchanged apart from names, so this looks
  like an existing gap in first-time local v2 bootstrap rather than the rename.
- Local Redis ran on 56300 through a temporary, uncommitted port override because Windows
  reserves 56375–56474 on this host.

## 2026-11-09 Panel links (REV-66)

The user asked for an optional link on every panel type that shows a button opening
the configured address, approved the canvas at
https://claude.ai/artifact/4EeppYSGDV9QfWXR7Td6m9 and asked to build it. Every panel
may carry `link`, `null` or `{url, label}`: an absolute `http` or `https` address of at
most 2,048 printable ASCII characters without credentials, and optional single-line
button text of at most 40 characters (blank shows "Open link"). The API stores it in
the panel's `content`, so no migration is needed; panels read back with `link: null`
when they have none, and retries of commands sent without `link` still match. Built on
`codex/panel-link`: design (REV-66, dashboard spec sections 2, 14 and 16, verification
plan), domain (`PanelLink` on every panel), contracts (regenerated Product OpenAPI),
api (content storage, retry compatibility), frontend (Panel link dialog section,
button on count, table, HTML and image panels, history text, generated client,
DESIGN.md) and this repository (client guide, REV bound, integration tests). REV-65
(ServiceNow ticket panels) was built in parallel and merged first; main was then
merged into every branch. ServiceNow panels carry the panel link too (REV-65's "no
link" meant the removed ticket queue link).

- Executed on 2026-11-09 on the branch code: domain panel tests 172 passed, including
  27 new REV-66 cases; the full domain unit run had 3 CEL failures that also fail on
  unmodified main (native CEL compile timing). API unit tests 229 passed after
  updating one exact-shape test. Contracts tests 58 passed. Delivery integration tests
  for panel links, types, tables and images passed 40/40 against a throwaway
  PostgreSQL 18. `generate_http_contracts.py` added only `PanelLink` and the `link`
  property; `check_contracts.py`, `verify_boundaries.py`, `check_context.py` and
  `verify_documents.py` passed (the last two with REV-65 excluded, and with the
  workspace entrypoint copied into the worktree folder). Frontend typecheck, Prettier
  and `next build` passed; the full Playwright suite passed 272 with 11 skipped, and the
  final `dashboard-panel-links` spec passed 4/4.
- Local stack journey: a side API on 58010 ran the branch code against the local
  database and the branch UI ran on https://localhost:3444, beside the running main
  stack on 3443/58000, which was left untouched. Signed in as local-editor, a count
  panel with link text "Runbook" and an untitled HTML panel with an `http` link were
  created in the real dialog, saved and reloaded: the API returned both links, the
  buttons opened in a new tab with `noopener noreferrer` and showed the address on
  hover, and `POST /dashboards/validate` rejected `javascript:` and 41-character text
  with 422 `invalid_fields`. The journey found that the preview showed a button for an
  invalid address; that was fixed and covered by the spec. Dashboard
  `smoke-rev66 panel links` (`9b71677a…`) remains in Global. The side servers were
  stopped.
- After merging main (REV-65): regenerated contracts differ from main only by
  `PanelLink` and `link` on all five panel types; domain panel tests 195 passed; API
  unit tests 292 passed; dashboard integration tests (links, types, tables, images,
  ServiceNow) passed 50/50 on PostgreSQL 18 with migration 0065 (a first run right
  after the cluster started had 2 failures that did not repeat in two reruns);
  frontend typecheck, Prettier and `next build` passed, and the dashboard,
  ServiceNow, history and picker specs passed 80/82 in one run, the 2
  `configuration-history` failures passing 8/8 when rerun alone. A ServiceNow link
  case was added to `dashboard-servicenow-panels`. The local stack journey above ran
  before this merge.
- Pins: domain `71a79f5` pins contracts `e67c19b`; api `8260817`, ingestion `8ee904f`,
  processor `897f20e`, correlation `48471ae` and indexer `3097571` pin domain
  `71a79f5`; frontend `126308d` pins contracts `e67c19b`; design is `bfdfb1b`;
  migrations keep main's pin. This change pins those branch heads in the manifest and
  `pyproject.toml`. Merge with merge commits in that order, delivery last.

## 2026-11-09 ServiceNow ticket panels (REV-65)

The user asked for a dashboard panel type like KeepHQ's "Service Now" widget and approved
the canvas at https://claude.ai/artifact/Cz4RDE8QUBt35p4d1KrZ1e, without its queue
link. A `servicenow` panel shows how many ServiceNow incidents a team has: team,
ticket state (open, in_progress, both), detection (hamal, direct, all) and count
thresholds. The Product API asks the company's ticket counting service with KeepHQ's
parameters (`team`, `state=new|in_progress|all`, `system_failure=true|false|absent`),
from the deployment secret `KEEP_TICKET_COUNT_URL` (user decision: no UI editing),
and reuses answers for 30 seconds per process (user decision). Team not found and
missing counts are shown as such instead of 0; a failing service keeps the last count
greyed. Built on `codex/servicenow-panel`: design (REV-65, dashboard spec, verification
plan), migrations (0065 widens the panel checks), domain (`ServiceNowPanel`,
settings), contracts (regenerated Product OpenAPI), api (counting client, cache,
`/tenants/{tenant_id}/ticket-counts`, status and super-admin integration routes),
frontend (type, dialog, tile, refresh, Integrations admin page, generated client) and
this repository (client guide, OpenShift template and runbook, local fake counting
service `scripts/local_ticket_count.py`, local environment default, integration test,
REV bound).

- Executed on 2026-11-09 on the branch code: migrations 48 passed including alembic
  tests on a throwaway PostgreSQL 18; domain 735 passed (5 skipped); contracts 58
  passed; api 291 passed (13 skipped database cases), including 62 ticket-count tests
  (parameter mapping and merging, every reply kind, 4xx Team not found, timeout,
  redirect, oversize, compressed replies refused, cache and single flight, a
  20-call concurrency limit that never caches busy queries, no key or path in logs at
  DEBUG, CA file); ruff clean. Some CEL-compiler timing tests failed under machine load
  and passed on rerun. An independent security review's findings (pool exhaustion,
  httpx URL logging, decompression size, migration checks, configured query
  rewriting) were fixed before these runs. `check_contracts.py`,
  `verify_boundaries.py`, `check_context.py`, `verify_documents.py` (REV-01..65) and
  design `check_docs.py` passed. Frontend typecheck and Prettier on changed files
  passed; the mocked `dashboard-servicenow-panels` spec and the dashboard, history,
  workspace and threshold specs passed (119/120 before the final fixes, the failure
  fixed; the ServiceNow spec, `dashboard-counts` and `dashboard-panel-types` 29/29 on
  the final code).
- Integration: `tests/integration/test_dashboard_servicenow_panels.py` with the
  ServiceNow, panel-type and table-panel neighbours passed 23/23 twice on an isolated
  local database (dropped afterwards), and 10/10 with the counting service configured
  against the fake service. Its first run on the fresh database had one failure that
  did not reproduce and was not captured.
- Local stack journey: migration 0065 was applied to `keep_local` (user approved
  before merge). A side API on 58020 and the branch UI on 3446 ran beside the main
  stack, with the fake counting service on 58090. Signed in as local-editor, two
  ServiceNow panels were created in the dialog (live preview count, threshold, Team
  not found), saved and reloaded; the API stored team, state, detection and
  thresholds; the fake service received `team=NOC&state=new&system_failure=true` and
  `state=all` without `system_failure` for Both/All; a pinned count crossed the
  threshold and colored the top bar; with the service stopped the tile kept its last
  count greyed with its age. Two tile layout bugs found there (monospace filter line,
  clipped messages) were fixed and rechecked. Dashboard `smoke-rev65 servicenow
  panels` (`a1711c01…`) remains in Global. Side servers were stopped.
- Not verified: the read-only Integrations page with a real super-admin sign-in
  (covered by mocked specs and API unit tests), and the real company counting
  service and its ServiceNow mapping, which only someone with network access to it
  can check.
- Pins: domain `f0dfd94`; api `65c55eb`, ingestion `81c50b8`, processor `b69a983`,
  correlation `b4b398d` and indexer `f0ed2f8` pin domain `f0dfd94`; frontend `ce0f7b9`
  pins contracts `04abe29` (regenerating the client from it gives no diff); migrations
  `25eb46c`; design `2763ff9`. Domain's contracts pin is unchanged because only the
  generated schemas changed. This change pins those branch heads in the manifest and
  `pyproject.toml`, and rebuilds the client guide's reading edition, which also picks
  up earlier panel sections. Merge with merge commits in the order design,
  migrations, domain, contracts, api, ingestion, processor, correlation, indexer,
  frontend, delivery; PR CI results are not recorded here.

## 2026-11-09 Threshold color picker (REV-64)

The user asked for a Grafana-style color picker for count panel thresholds instead of
the four fixed colors, and approved the canvas at
https://claude.ai/artifact/Jq25myWGjN3oAymCuc4Tdu. A threshold color is now one of 40
palette names (eight hues in five shades, for example `dark-teal`) or a custom
`#RRGGBB`, stored upper case; `blue`, `green`, `amber` and `red` keep their meaning, so
saved panels are unchanged and no migration is needed. Palette colors resolve to
`--tc-<name>` theme variables with light and dark values; custom colors stay fixed.
Built on `codex/threshold-color-picker`: design (REV-64, spec section 5, verification
plan), domain (`Threshold.color` pattern), contracts (regenerated Product OpenAPI),
frontend (picker, tiles, list thumbnails, history text, generated client) and this
repository (client guide, REV bound).

- Executed on 2026-11-09 on the branch code: domain unit tests 712 passed with one
  `test_alert_name` case failing once in the full run and passing on rerun (it also
  passes on main); the 13 new REV-64 cases passed. Product OpenAPI regenerated with
  `qualification/generate_http_contracts.py`: only the threshold `color` enum became a
  pattern. Frontend typecheck, Prettier on changed files and `next build` passed;
  `threshold-color-picker`, `dashboard-panel-types`, `dashboard-counts`,
  `configuration-history`, `dashboard-layout`, `dashboard-table-panels`,
  `dashboard-image-panels` and `theme` passed 79/79 in Chrome. Design `check_docs.py`,
  delivery `verify_documents.py` (REV-01..64) and `check_context.py` passed.
- Local stack journey: a side API on 58010 ran the branch domain against the local
  database and the branch UI ran on https://localhost:3444, beside the main stack on
  3443/58000, which was left untouched. Signed in as local-editor, a count panel with a
  `dark-teal` palette threshold and a custom `#E0569B` threshold was created through the
  picker, saved and reloaded; the API returned both values, the tile and the dashboard
  list thumbnail painted `#E0569B`, and the custom color stayed the same in dark mode.
  `POST /dashboards/validate` rejected `pink`, `rgb(1,2,3)` and `#abc` with 422
  `invalid_fields` and accepted `#a1b2c3`. Dashboard `smoke-rev64 threshold colors`
  (`18b9b26b…`) remains in Global. The side servers were stopped.
- Pins: domain `5bdcca1` pins contracts `c864904`; api `83acc84`, ingestion `6aa50b0`,
  processor `4aa20ca`, correlation `ee58ae7` and indexer `b5020f6` pin domain
  `5bdcca1`; frontend `24e6bbd` pins contracts `c864904` (regenerating the client from
  it gives no diff); design is `1b4ccd3`. This change pins those branch heads in the
  manifest and `pyproject.toml`. Migrations are unchanged. Merge with merge commits in
  that order, delivery last; PR CI results are not recorded here.

## 2026-11-09 Panel dialog field order and labels

The user asked that count and alert table panels show the title first and the preset
second, that the count title be labelled Title (optional) instead of Custom title
(optional), and that the preset field be labelled Preset instead of Saved preset.
Labels and order only; panel storage, contracts and preset search are unchanged, and
the frontend UI guide records the change. The dated REV-52 decision note in the
dashboard specification still names the field as it was then. Merged with a merge
commit after CI `verify` passed: frontend #30 (`0d01fc6`, on top of `9ddf00b`); this
change pins that head in the manifest.

- Executed on 2026-11-09 on the branch code: frontend typecheck and Prettier passed;
  `dashboard-counts`, `dashboard-layout`, `dashboard-panel-types`,
  `dashboard-table-panels`, `dashboard-image-panels` and `preset-choices` passed
  70/70 in Chrome. The count and table creation tests now assert the title field
  precedes the preset field.
- Local stack: the frontend `next dev` checkout was fast-forwarded to `0d01fc6`; signed
  in at https://localhost:3443, the Create panel dialog showed Title (optional) above
  Preset for both Alert count and Alert table, and was canceled without saving.

## 2026-11-09 Close button on the panel dialog

The user asked for an X button in the top-right corner of the create/edit panel
dialog. It sits beside the dialog heading, uses the dismiss dialog's close-button
style and discards the draft edit like Cancel. No specification lists the dialog's
buttons and the client guide already covers canceling a panel dialog, so no design or
guide change was needed. Merged with a merge commit after CI `verify` passed:
frontend #29 (`9ddf00b`, on top of REV-63's `1cc4bd2`); this change pins that head in
the manifest.

- Executed on 2026-11-09 on the merged code: frontend typecheck passed and Prettier
  passed with line endings ignored (the Windows checkout uses CRLF).
  `dashboard-layout`, `dashboard-panel-types`, `dashboard-table-panels` and
  `dashboard-image-panels` passed 57/57 in Chrome; the Cancel test now also closes an
  edited panel with the X and checks the title and Save state are unchanged.
  Screenshots at 1280 px and 390 px showed the X aligned with the heading. Not checked
  on the signed-in local stack.

## 2026-11-09 Alert table dashboard panels (REV-63)

The user asked for a dashboard panel type that lists the latest X alerts of a preset
in a table, like the preset's results, and chose the design from the canvas at
https://claude.ai/artifact/XscgPgm7y16jQqcwyAaVvi. An **Alert table** panel
references a saved preset and shows its latest 1–50 alerts (10 by default), newest
first by last received, in the preset's saved columns; columns that do not fit are
hidden from the right and Alert stays. Rows open their alert; the title and an "Open
preset" footer open the preset. A new table panel starts at 6 × 6. Storage reuses
`preset_id` and keeps `{"rows": n}` in `content` (migration 0064, after REV-62's 0063,
widening the type check to count, html, image and table), so table panels block preset
deletion and appear in preset references; they are not counted. Rows come from
`POST /presets/preview` with a new `newest_first` flag on a saved preset. `rows`
serializes as a number like the layout fields (contracts `wire`). REV-63 and dashboard
sections 2, 3, 7, 14 and 16 record the decision; the client guide is updated. Built
beside REV-62 and merged with main after REV-62 landed. PRs: design #33, migrations
#12, contracts #12 (`3197008`), domain #23 (`440e3be`, pins contracts `3197008`), api
#19, frontend #28 (pins contracts `3197008`), and domain-pin-only ingestion #16,
processor #15, correlation #14 and indexer #19; this change pins every
`codex/table-panel` head in the manifest, `pyproject.toml` and `poetry.lock`.

- Executed on 2026-11-09 on the merged `codex/table-panel` sources (REV-62 included),
  each repository's sources ahead of the installed packages: migrations unit 5/5 and
  integration 41/41 on a disposable PostgreSQL 18.2 cluster (0064 constraints, preset
  foreign key, image panels still without a preset); domain unit 657 (one CEL
  compiler-deadline flake passed on rerun); contracts 58/58; API unit 228/228;
  delivery integration 48/48 (`test_dashboard_table_panels.py`,
  `test_dashboard_panel_types.py`, `test_dashboard_image_panels.py`, configuration
  deletion and reads, and `test_preset_grouping.py` with the newest-first preview
  through the API and response-controlled Elasticsearch); `check_contracts.py`;
  design `check_docs.py`; `verify_documents.py` at REV-01..63 (only the worktree
  folder's missing workspace entrypoints reported); frontend typecheck, format check,
  `next build` and the mocked browser suite 265 passed, 11 skipped (real-stack
  suites), 1 failed under concurrent load (`scalability-users`, 3/3 on rerun alone),
  including the image and table panel specs, in Chrome.
- Not run: the local stack journey and S1–S4; they follow the merge and a local
  migration to 0064.

## 2026-11-09 Image dashboard panels (REV-62)

The user asked for a dashboard panel that shows an image, uploaded or linked, and
approved the mock at https://claude.ai/artifact/DBAYiG4UFA3YEtsJec69w2. Image is the
third panel type. Uploads (PNG, JPEG, GIF or WebP, 5 MiB, 8,000 pixels per side, 500 MiB
per tenant) are checked from their own header and stored once per tenant in the new
`dashboard_images` table (migration 0063); links must be `https` and load in the
viewer's browser with no referrer. `POST /dashboard-images` is the one product route
with a raw, non-JSON body; served images carry `nosniff`, a sandbox policy and an ETag
with `private, no-cache`. Never-used uploads older than 24 hours are removed by later
uploads. REV-62 and dashboard sections 2, 13, 14 and 16 record the decisions, and the
client guide is updated. Not yet merged; this change pins the `codex/image-panel` heads
(design `33cd2bc`, migrations `c824fcc`, domain `1a98a68`, contracts `b5c4b56`, API
`44c5f52`, ingestion `d17bb4d`, processor `f75b6d2`, correlation `941a3cc`, indexer
`2b55ff6`, frontend `addf25e`). REV-63 (alert table panels) also claims migration
0063; whichever merges second renumbers.

- Executed on 2026-11-09 on the branch code: migrations unit and Alembic integration
  tests 44/44 and domain unit tests 644/644 on a disposable PostgreSQL 18 cluster;
  contracts 57/57; delivery integration tests for image panels, panel types and
  configuration deletion 31/31 through the real Product API; `check_contracts.py`,
  `verify_boundaries.py` and design `check_docs.py` passed. Frontend typecheck and
  Prettier passed; mocked Chrome specs for image panels and panel types 12/12 and the
  other dashboard and history specs 64/64; the opt-in real-browser suite 5/5, including
  a new upload, save, reload and serve journey.
- API unit tests `test_count_batches.py` and `test_cel_editor.py` failed only on the
  one-second CEL child deadline when run with a `PYTHONPATH` override; unmodified main
  fails the same way under that override. They were not rerun in a clean environment.
- Not run: the full Playwright suite, a production build, S1–S4, and a journey on the
  local stack, whose shared database was not migrated.

## 2026-11-09 E opens Edit panel on dashboards (REV-61)

The user asked that pressing E while hovering a dashboard panel open its Edit panel
dialog. E now opens the same dialog as the panel options menu for the panel under the
pointer, or else the panel holding keyboard focus. It needs edit access and is ignored
in fullscreen, with Ctrl, Alt or Meta, while typing, while a dialog or menu is open,
during a drag and while commands are locked. The Edit panel menu item shows a muted E.
REV-61 and dashboard section 8 record the decision, and the client guide is updated.
Merged with merge commits after CI `verify` passed: design #31 (`697801c`) and
frontend #26 (`1cbf4fa`); this change pins those heads in the manifest.

- Executed on 2026-11-09: frontend typecheck passed, and the `dashboard` specs passed
  57/57 in Chrome against the dev server with mocked data. Design `check_docs.py` and
  delivery `verify_documents.py` passed. The smoke baseline and a production build were
  not run.

## 2026-11-04 Font size in HTML panels (REV-57 later decision)

The user asked to change font sizes in HTML dashboard panels. `font-size` joins the
inline style allowlist on the server (`keep.configuration.html`) and in the browser
(`lib/panel-html.ts`), with the same value rules and no size limit. No API or stored
data changes. Domain `5b66a43` is pinned in API, ingestion, processor, correlation and
indexer. Not yet merged.

- Executed on 2026-11-04 before the pins: domain
  `test_dashboard_panel_types.py` passed 33/33, API `test_count_batches.py` passed
  16/16 with the changed domain, frontend typecheck passed, and
  `dashboard-panel-types` passed 6/6 in Chrome with mocked data. Design `check_docs.py`
  passed. After merging main (REV-60), frontend typecheck, `dashboard-panel-types` 6/6
  and design `check_docs.py` passed again on `f1bff26` and `6bc589e`.
- A signed-in journey as local-editor against a separate API and UI running the
  changes saved an HTML panel through the real API: 28px was kept through save and
  reload, default text stayed 13px, and `font-size: url(x)` and `position` were removed
  and reported. Deleting the test dashboard returned 503 `recovery_not_ready`, so
  `smoke font-size 1793782470269` remains in Global on the local stack.
- The smoke baseline was not run. `verify_documents.py` and `check_context.py` could
  not run in the partial worktree folder, which lacks the complete workspace.

## 2026-11-04 Dashboard panels without Move up and Move down (REV-60)

The user asked to remove Move up and Move down from dashboard panels. The panel options
menu now holds Edit panel and Delete panel, and the grip still moves a panel by pointer
or arrow keys. The grip is hidden below 1,024 CSS pixels, so panels cannot be rearranged
there; the user confirmed that. Saved layouts, the API and the preset editor's column
Move up and Move down are unchanged. REV-60 and dashboard section 4 record the decision,
and the client guide is updated. Merged with merge commits after CI `verify` passed:
design #29 (`61883da`) and frontend #24 (`260e677`); this change pins those heads in
the manifest.

- Executed on 2026-11-04: frontend typecheck passed, and the `dashboard` specs passed
  53/53 in Chrome against the dev server with mocked data. Design `check_docs.py` and
  delivery `verify_documents.py` passed. The smoke baseline, a production build and a
  local stack check were not run.

## 2026-11-03 Shorter noisy preset alarm banners

The user asked to rename the alarm button from "Mute on this screen" to "Mute", and to
remove "It stops when none match." from the playing banner and "Anyone else with this
preset open still hears it." from the muted banner. The alarm behaves as before, and
the muted heading "Alarm muted on this screen." stays. REV-58 and preset section 3
record the wording. Merged with merge commits after CI `verify` passed: design #27
(`3e6b6b3`) and frontend #22 (`92082b8`). The REV-59 pins (frontend `b3922dd`,
design `6a2cd7f`) include both merges.

- Executed on 2026-11-03: frontend typecheck passed, and `noisy-presets` passed 4/4 in
  Chrome against the dev server with mocked data. Design `check_docs.py` passed. The
  smoke baseline and a local stack check were not run.

## 2026-11-03 Incident path on alert details (REV-59)

The user reported that an alert opened from an incident showed Feed as its path, and
asked for the incident, as an alert opened from a preset shows its preset. The linked
alerts table now remembers the incident in the browser-tab alert-list context, so the
alert detail shows Incidents and the incident title, Back to incident, and Previous and
Next over the visible linked alerts, skipping unavailable references. A direct alert
link still starts at Feed. No API or stored data changes. Merged with merge commits after
CI `verify` passed: frontend #23 (`b3922dd`) and design #28 (`6a2cd7f`); this change pins
those heads in the manifest.

- Executed on 2026-11-03: on the local stack, signed in as the local admin, the alert
  opened from an incident with three linked alerts showed `Local Demo / Incidents /
  fdsfa` with no Feed crumb; Next kept the path and Back to incident returned to the
  incident. In Chrome, `link-incident`, `preset-columns` and `redesign` passed 19/19,
  then `link-incident`, `incident-notes`, `workspace` and `navigation-session` passed
  46/46, against the running dev server. Frontend typecheck, `check_docs.py`,
  `verify_documents.py` and `check_context.py` passed. `format:check` warned on 96
  files, including untouched `package.json`, in this Windows checkout. The full
  frontend suite was not run.

## 2026-11-03 Centered count panel numbers without captions

The user asked to remove the "At least {count} · {color}" threshold chip and the
"Exact logical alerts" caption from dashboard count panels, then to center the number
and size it with the panel. A threshold still colors the panel's top bar; only stale,
paused, unavailable and placeholder states keep a caption. The number is centered in
the space under the title and sized from it with a container query, so it follows the
panel's size, including while resizing and in the dialog preview. No specification
named these labels, so no design change was needed. Merged with a merge commit after
CI `verify` passed: frontend #21 (`4b5f9ed`); this change pins that head in the
manifest.

- Executed on 2026-11-03: on the local stack, signed in as the local editor, the
  `shilat` dashboard showed no chip or caption; every count was centered (0 px offset)
  and inside its panel at about 59 px (4×2), 41 px (3×2 with a preset line) and 221 px
  (4×5). Frontend typecheck passed. `dashboard-counts`, `dashboard-layout` and
  `dashboard-panel-types` passed 53/53 in Chrome after the caption removal and 51/53
  after centering; the two timing failures (a `page.goto` timeout and the mid-animation
  pickup case) passed 6/6 with `--repeat-each=3`.

## 2026-11-03 Live count in the panel dialog preview (REV-57 correction)

On the redeployed local stack the user found that the panel dialog's count preview
showed "—" until the dashboard was saved. The dialog now counts the chosen preset at
once through the existing `POST /alerts/counts` (`previewTotal`), excluding suppressed
alerts as dashboard counts do, and thresholds color the live count; unsaved panels on
the board still ask to save (the 2026-10-09 correction). Recorded as a later user
correction under REV-57. Merged with merge commits after CI `verify` passed: frontend #20 (`8635b9d`) and
design #26 (`de56fa7`); this change pins those heads in the manifest.

- Executed on 2026-11-03: on the local stack, signed in as the local editor, choosing
  `shilat` showed 37 before saving, matching the feed, and a threshold turned it blue;
  the dialog was cancelled. Frontend typecheck passed; `dashboard-panel-types.spec.ts`
  (5, including the new live-count case), `dashboard-layout` and `preset-choices` (40)
  passed in Chrome against the dev server. Design `check_docs.py` passed.

## 2026-11-03 Noisy presets that sound an alarm (REV-58)

The user asked for presets that can be noisy: while such a preset is open and has
alerts, the page plays a loud sound meant to wake someone at night. They approved the
generated alarm (a heavy action-trailer loop, 27.4 s), the
[noisy preset design mock](https://claude.ai/artifact/9i9edScgrAKBYCxqrECxtF) and the
implementation (register REV-58; preset operations 3, 8 and 16). Merged with merge
commits at the user's request after CI `verify` passed on each pull request:
migrations #9 (`20a16bd`), domain #19 (`d8229ae`), contracts #9 (`0523e26`), API #15
(`3db8abe`, pins domain `d8229ae`), frontend #18 (`6737ad1`, pins `@keep/contracts`
`0523e26`; `npm run generate` reproduces the committed client), and the domain-pin-only
ingestion #12 (`6acf1a9`), processor #11 (`42146f7`), correlation #10 (`f0559d6`) and
indexer #15 (`b36cfed`), which keep one domain in the delivery environment. The user held
design #24 (`6390363`) and this delivery change until REV-57 (dashboard panel types,
concurrent and not yet on main) lands, because both document checks require REV-01..58.
REV-57 then merged first, so design #24 (`097037c`) and this change were brought up to
date by merging main into their branches rather than rebasing. The manifest, `pyproject.toml`
and the lock keep REV-57's merged main heads, which contain the REV-58 merges above, and
pin design `097037c`. The checks below ran on the REV-58 branch heads before REV-57. Work ran in worktrees separate from the shared checkouts, which the
REV-57 session was using.

- Migrations: 0061 adds `presets.noisy boolean NOT NULL DEFAULT false`; checksum,
  chain and ledger tests move to 58 revisions.
- Domain: `PresetDefinition.noisy` is a strict boolean defaulting to false.
- API: preset saves write `noisy`; a false value is left out of command fingerprints so
  retries from before REV-58 still match, as for `group_by`. Reads and history
  snapshots carry it through `SELECT *`.
- Contracts: `product.openapi.json` and `openapi.json` regenerated with
  `qualification/generate_contracts.py`; only `noisy` is added to `PresetDefinition`,
  `PresetCreate` and `PresetReplace`.
- Frontend: `preset-alarm.tsx` (alarm hook, sample button, Noisy chip, banner), the
  editor's Sound tab, the list chip, the results alarm with per-tab mute, the history
  Alarm row, styles and `generated.ts` from the local contracts. The alarm is
  `src/assets/preset-alarm.wav`, bundled to `.next/static/media` (which the image
  already copies); `scripts/generate-preset-alarm.py` reproduces it byte for byte.
- Design: REV-58, preset sections 3, 8 and 16, verification plan "Alarm (REV-58)" and
  `check_docs.py` REV-01..58. Delivery: this entry, the readiness note,
  `verify_documents.py` REV-01..58 and `tests/integration/test_preset_noisy.py`.
- Executed on 2026-11-03 with an environment that puts the worktree sources ahead of
  delivery's environment, and a disposable PostgreSQL 18.2:
  - Migrations: unit 5 and integration 35 passed, including fresh install, legacy
    adoption through 0060 and the CLI.
  - Domain unit 570 and API unit 224 passed; three CEL compile cases timed out at the
    compiler's one-second child deadline under this environment and passed on rerun.
  - Contracts: 57 passed; `check_contracts.py` reports the OpenAPI contract matches the
    application.
  - Real PostgreSQL: `test_preset_noisy.py` (2), `test_preset_grouping.py`,
    `test_configuration_reads.py`, `test_configuration_deletion.py`,
    `test_configuration_counts.py` and `test_command_retention.py`: 34 passed, 12 skipped
    for absent Elasticsearch or admin bindings.
  - Frontend: typecheck and production build passed; Prettier passed on the changed
    files. Browser (installed Chrome, synthetic API): `noisy-presets.spec.ts` 4 passed;
    the updated `preset-settings-tabs.spec.ts` and `preset-columns`, `preset-choices`,
    `grouping`, `configuration-history`, `quick-views`, `redesign` and `ui-cleanup`
    passed (50).
  - Design `check_docs.py` passes except that it requires REV-57 too, which the
    concurrent dashboard panel types change (REV-57) adds; with a REV-57 heading present
    it passes. Delivery `verify_documents.py` reports the same gap plus errors from the
    worktree layout (no workspace entrypoint, absent sibling checkouts); rerun it in the
    complete workspace.
- Not run: the shared local stack (migration 0061 not applied there), S1–S4, real
  speakers and other browsers, and CI.

## 2026-11-03 Dashboard panel types and HTML panels (REV-57)

The user asked for panel types, starting with today's count panel and an HTML panel,
and chose a type dropdown in a fixed-size panel dialog from the
[panel types canvas](https://claude.ai/artifact/193U2ejvHGUg2tjpUjWq6k). The user
accepted the proposed sanitizing defaults: allowlisted tags, http/https/mailto links,
a fixed set of style properties, no images and 16,000 characters (register REV-57;
dashboard operations 2, 3, 5, 14 and 16). Branches `codex/panel-types` start from
main after REV-58; the migration is 0062, after REV-58's 0061. Merged with merge commits
on 2026-11-03 at the user's request, after CI `verify` passed on each pull request:
design #25 (`1b5cdfc`), migrations #10 (`9355c06`), domain #20
(`2992672`), contracts #10 (`ccfe5b7`), API #16 (`5410192`), ingestion #13
(`7de181a`), processor #12 (`48fe38c`), correlation #11 (`62948f6`), indexer #16
(`e394348`), frontend #19 (`2249d70`) and this delivery change. Each merge commit has
the same tree as its tested branch head. This change pins the merged main heads in the
manifest, the service pins in `pyproject.toml` and the lock; the services pin domain
`1a8d71c` and the frontend contracts `258e77e`, the branch heads those merges contain.

- Migrations: `0062_panel_types.sql` adds `type` (default `count`) and a `content`
  object to `dashboard_panels`, makes `preset_id` nullable and checks that only count
  panels reference presets, HTML panels have no thresholds and hold an `html` string.
  No row is rewritten.
- Domain: `configuration/html.py` sanitizes with nh3 0.3.7 and reports removals with
  line numbers; `Panel` and `HtmlPanel` form a union defaulting to count;
  `sanitize_panels()` runs after authorization; `presets_of()` lists count panels'
  presets.
- API: per-type reads and writes, 422 `panel_type_changed`, retries without a panel
  type still match, validate reports removals, and count batches and previews use
  count panels only.
- Contracts: `product.openapi.json` and `openapi.json` regenerated with
  `qualification/generate_http_contracts.py`; additive only.
- Frontend: the fixed 1000 × 720 panel dialog with a searchable type dropdown,
  settings left and preview right; HTML panels with a line-numbered editor, live
  preview and the server's removal report; `HtmlTile` with a second DOMPurify 3.4.17
  pass (`lib/panel-html.ts`); no count request for a dashboard of only HTML panels.
  Pins `@keep/contracts` `258e77e`; `npm run generate` reproduces the client.
- Ingestion, processor, correlation and indexer move their domain pins to `1a8d71c` so
  the delivery environment resolves one domain.
- Design: REV-57, spec notes, verification plan "Panel types (REV-57)", `check_docs.py`
  REV-01..57. Delivery: `test_dashboard_panel_types.py`, the client guide's panel steps
  (also dropping the Width/Height step REV-50 removed), this entry, the readiness
  note and `verify_documents.py` REV-01..57.
- An independent security review found no stored-XSS path. Its three findings were
  fixed before commit: sanitizing ran before authorization, stored links reported
  their own `target`/`rel` as removals, and the browser's attribute lookup used a
  plain object; style values now also reject CSS comments.
- Executed on 2026-11-03 against the branch sources (delivery environment with
  editable siblings) and a disposable PostgreSQL 18.2 on port 55491:
  - Migrations: unit 5 and the full suite 42 passed.
  - Domain: 33 panel tests passed. API: unit 16 (`test_count_batches.py`) passed;
    the full API and domain unit suites showed only CEL one-second compile-deadline
    timeouts that also occur on unchanged main under load.
  - Integration: `test_dashboard_panel_types.py` (6) with the configuration, listing
    and product suites gave 49 passed.
  - Contracts 57 and `check_contracts.py`; `verify_documents.py`, `check_context.py`
    and design `check_docs.py` passed.
  - Frontend: typecheck, `next build` and 63 mocked browser specs (dashboard counts,
    panel types, layout, preset choices, history) passed in Chrome on a fresh dev
    server from a clean worktree; theme, UI-cleanup and redesign specs (13) passed.
  - Not run: the shared local stack (it needs migration 0062 and a service restart),
    S1–S4 and CI.

## 2026-11-02 Context catalog fixes

Navigation and tooling only; no product behavior changed. A retrieval comparison of
three context-layer prototypes, then a live paired trial of the recommended redesign
against the current layer, scored 50.5/56 for both, so the topic model stays. Four
small fixes followed: the `delivery` alias "production" is gone (it pulled delivery
policy into every Product API request); release and migration procedure sources are
pointers in question, investigate and review plans; `plan --content` emits each
document's preamble once; `check` reports specification sections no topic reaches
(198/261); and intent inference handles suppositions, opening instructions and
question sentences. Context checks, design document checks and 96 context unit tests
passed; recall was unchanged and plan content shrank 6–17% on the study's requests.
Merged with merge commits at the user's request: design #23 (`51b28e0`, the same tree
as its tested head `1a1c34d`) and delivery #32; the manifest pins design `51b28e0`. See the
[comparison and verification](../qualification/context-eval-2026-11-02/results.md).

## 2026-11-01 Link counts on incident list rows (REV-56)

The incident list's Linked alerts column showed "—" on every row. On the local stack,
the four open Global incidents each held one current link in PostgreSQL. `GET
/incidents` returned no count field; only the detail computed one. The user chose to
return the detail's counts on every list row (register REV-56; incident operations 7,
14 and 16; system completion 10). Merged with merge commits on 2026-11-02 at the user's
request, after rebasing each branch onto main and repinning: domain #18 (`40e5b17`, which
also contains the count-test fixture, domain #17 `6142bf4`), API #14 (`c9c5a12`, pins domain
`40e5b17`), contracts #8 (`b1f9988`), frontend #17 (`054dc33`, pins `@keep/contracts`
`b1f9988`; `npm run generate` reproduces the committed client), design #22 (`1f9672e`) and
this delivery change. CI `verify` passed on each pull request before it merged. This
delivery change pins the merged main heads in the manifest and the service pins in
`pyproject.toml` and the lock. Ingestion #11 (`d5c6922`), processor #10 (`8b30d56`),
correlation #9 (`12f45fa`) and indexer #14 (`c088f81`) move their domain pins to
`40e5b17` so that the delivery environment resolves one domain; the documentation-only
merges indexer #13 (`04c290d`) and API #13 (`4a906a7`) are included. The local-stack checks below ran on the source
before the rebase; the shared local stack was not redeployed from main.

- Domain: `incidents/counts.py` runs the detail's count query grouped over an
  incident-id array. `linked_counts()` keeps its contract and its 503
  `maintenance_proof_unavailable`. `page_linked_counts()` returns `total_linked`,
  `suppressed` and `unavailable` per row, with `suppressed` None where proof is
  missing. `shared/display_names.py` documents the three fields on
  `IncidentDisplayNames`.
- API: `incidents/listing.py` counts the page's rows in its repeatable-read
  transaction; the OpenAPI unit test lists the new fields.
- Contracts: `product.openapi.json` and `openapi.json` regenerated with
  `qualification/generate_http_contracts.py`, which changed only the three additive
  fields.
- Frontend: `linkedSummary()` shows "N linked", adding nonzero suppressed and
  unavailable parts. `generated.ts` is regenerated from the local contracts. Also
  `incident-filters.spec.ts` "incident rows show their linked alert counts" and
  `docs/ui-design.md`.
- Design: REV-56, the sections above, verification plan "Incident list link counts
  (REV-56)", `check_docs.py` REV-01..56. Delivery: this entry, the readiness note,
  `verify_documents.py` REV-01..56 and two `test_incident_listing.py` cases.
- Executed on 2026-11-01 with a worktree environment holding editable worktree
  siblings:
  - Unit: contracts 43, domain 562, migrations 5, API 224, ingestion 103, processor 49,
    correlation 2 and indexer 93 passed. Delivery: 255 passed, 65 skipped and 1 failed.
    The failure, `test_local_v2_setup.py::test_send_verifies_kafka_admission_search_and_tenant_isolation`,
    is REV-55's S3 sender test running on main-level packages; this change does not
    touch it.
  - Integration, on a disposable PostgreSQL 18.2 (port 55491, removed afterwards):
    `test_incident_listing.py`, `test_product.py`, `test_incident_auto_resolution.py`,
    `test_incident_retirement.py`, `test_incident_note_revision.py` and
    `test_display_names.py` gave 43 passed and 10 skipped (retirement cases without
    Elasticsearch). The new cases compare list rows with the detail under the API
    role, and time a 200-row page over 20,000 links in 0.20–0.23 s.
  - `check_contracts.py`, `verify_boundaries.py`, `verify_documents.py`,
    `check_context.py` and design `check_docs.py` passed.
  - Frontend: typecheck passed and the changed files pass Prettier. The full
    `format:check` reports this Windows checkout's CRLF endings in 103 files, as the
    workspace checkout does. `incident-filters.spec.ts` and `workspace.spec.ts`: 33
    passed on installed Chrome; the pinned Playwright Chromium is not installed here.
- Local stack, run `50ef7917-361f-4ddb-ac1c-5a556cc22d91`, at the user's request: the
  worktree API served 58100 and the worktree UI served 3443; the stack API, ingestion,
  workers, data and migrations were unchanged.
  - Before the fix the column showed "—". After it, Global showed "1 linked" on its four
    open incidents, and all nine Global rows equalled their detail counts. Local Demo
    showed "3 linked" and "0 linked". The 375-pixel layout had no page overflow.
  - S1 5 passed; S2 1 passed (alert `675d9c61-5e76-4c07-9015-f0a6901dcf75`); S3 verify
    passed 17 checks and send admitted 4 alerts (Local Demo detail 200, Global 404).
  - S4 manual, on incident `d9841fdd-ebf1-4ac5-a4cb-12d2c0ea2e1e`: create, link the S2
    alert ("1 linked" in the list), note, resolve (link kept, alert firing, ownership
    released, Resolved list "1 linked"), reopen (cycle 2, ownership back), each followed
    by a reload. Cleanup unlinked the alert and resolved the incident with the alert
    unchanged.
  - The swap was then restored: the workspace UI is back on 3443 and its process
    record updated, with both `livez` returning 200 and all three workers healthy.

## 2026-11-01 Context topics and intents

Navigation and tooling changes only; no product behavior changed. The context
catalog now has 27 subject topics and five intents (`question`, `change`, `review`,
`investigate`, `operate`) instead of 23 change routes, and a generated 31-line
topic index sits in the workspace AGENTS.md. `context.py plan` infers or accepts an
intent, says what to do and when the work is finished, matches stemmed words, and
returns the selected text with `--content`; unmatched requests list ranked `find`
candidates. The eight natural questions that the route layer left unresolved or
partial on 2026-10-31 now select their expected topics. Context, documentation and
focused unit checks passed. The paired planning trial scored the route layer 51/56
and the topic layer 49.5/56 (change tasks 27 vs 25, questions 24 vs 24.5), with
fewer tool calls and slightly more tokens for topics; one run per cell shows no
effect either way ([trial](../qualification/context-eval-2026-11-01/results.md)).
Merged with merge commits at the user's request: design #21 (`d0ac727`, the same tree
as its tested head `f72c299`) and delivery #29, rebased on `main` after REV-55 merged;
the manifest pins design `d0ac727`. See
[executed evidence](../qualification/context-topics-2026-11-01.md).

## 2026-10-31 Alert provider and Grafana alert rule URL (REV-55)

The user asked to add `provider` (`grafana` when the alert arrived through the Grafana
webhook, `api` otherwise) and `alert_rule_url` (the URL of the Grafana rule that fired
it) to both alert schemas, chose Grafana-only rule URLs, a backfill of existing alerts
from their stored deliveries, and alert detail plus Feed and preset search and a
Provider column. Register REV-55; alert operations field inventory, 3, 7 and 24;
operator operations 18; alerts technical 6 and 26. Committed on 2026-10-31 on
`codex/alert-provider` branches cut from main, opened as pull requests and merged with
merge commits on 2026-11-02 at the user's request: contracts #7 (`8b67b2e`), domain #16
(`241f398`), migrations #8 (`89ffdb0`), design #20 (`e6e581e`), API #12 (`c6c59f3`),
indexer #12 (`2ccb222`), processor #9 (`b8e5802`), correlation #8 (`d5357a7`), ingestion
#10 (`6cd0814`), frontend #16 (`0eef6ed`) and delivery #28 (`6255670`). CI `verify` passed on each
pull request before it merged. Branch heads: contracts `ee9ae71`, domain `1dee02d`
(pins contracts `ee9ae71`), migrations `b5d9775`, design `c946e86`, processor `7565435`,
indexer `8f7159c`, API `4ce81f1`, correlation `19aa5c6` and ingestion `f252e50` (each
pins domain `1dee02d`; API, correlation and ingestion change nothing else) and frontend
`45a6f04` (its contracts pin is unchanged: no HTTP schema changed). This delivery change
pins the merged main heads in the manifest and the service pins in `pyproject.toml` and
the lock; the services' own locks keep domain `1dee02d` and contracts `ee9ae71`, which
have the same trees as their merge commits. Delivery #28's first CI run failed in
`test_local_v2_setup.py`: its fake server predated the S3 sender's Grafana delivery, and
it now answers the operator lookup and the Grafana post. The checks below ran on the
same source before it was committed, and the shared local stack runs it at the user's
request; it was not redeployed from main.

- Contracts: `http_url()` holds the existing `runbook_url` rule; `rule_url()` reads a
  retained Grafana member's `generatorURL` and returns it only when it meets that rule
  and the 2,048-character limit, else none. Native schemas, OpenAPI and Kafka envelopes
  are unchanged.
- Migrations: 0060 adds nullable `alerts.provider` and `alerts.alert_rule_url` with
  checks (`api`/`grafana`; a rule URL only with `grafana`); README, checksums and chain
  tests.
- Domain: each applied delivery sets both fields from its `adapter_version` and
  retained bytes, outside the identity, semantic revision and rule fields;
  `alert_provider()` reads a missing provider as `api` for v1 and none for v2 in CEL,
  presentation and search documents; `provider` (nullable enum) and `alert_rule_url`
  join the searchable catalog and allowed columns. `keep.alerts.provider_backfill`
  fills live alerts from their latest applied source event under the tenant
  coordinator and publishes a non-semantic `provider-backfill` projection change.
- Processor: `python -m keep.provider_backfill` (README). Indexer: the Elasticsearch
  equivalence test adds provider and rule-URL cases. API, correlation and ingestion:
  no code change.
- Frontend: alert detail shows Provider and an Open alert rule button beside Open
  runbook; Provider is a selectable column and editor field; `alert-provider.spec.ts`;
  `docs/ui-design.md`.
- Design: REV-55, the specs above, verification plan "Alert provider (REV-55)",
  `check_docs.py` REV-01..55. Delivery: this entry, the readiness rollout note,
  `verify_documents.py` REV-01..55, `tests/integration/test_alert_provider.py`, the
  local runtime's "Alert provider upgrade (REV-55)" procedure and the S3 sender, which
  now also sends one Grafana webhook alert with a `generatorURL` and checks every
  alert's provider and rule URL in search and detail.
- Executed on 2026-10-31 with delivery's `.venv` holding editable siblings. Unit:
  contracts 57 (14 new), domain 569 (7 new), migrations 5, API 224, ingestion 103,
  processor 49, correlation 2, indexer 93. On a disposable PostgreSQL 18.2 (port
  55491) and Elasticsearch 9.0 (port 59291, plain HTTP), both removed afterwards:
  migrations unit and Alembic 39 (chain to 0060, upgrades through 0059);
  `test_alert_provider.py` 4, `test_alert_name.py` 3, `test_grafana_admission.py` and
  `test_alert_name_rules.py` (2 skipped without Elasticsearch), 9 passed; Elasticsearch
  compatibility indexer 1 and domain 5. Full delivery integration suite: 208 passed,
  276 skipped for unset services, 1 failed:
  `test_ninety_day_report_on_twenty_thousand_cycles_is_within_budget` (REV-53) hit the
  4-second statement timeout while seeding about 200,000 incident activity rows, alone
  too; it touches only incident tables and was not investigated further. Design
  `check_docs.py`; delivery `verify_documents.py`, `check_context.py`,
  `check_contracts.py` and `verify_boundaries.py` passed.
- Frontend: `tsc --noEmit`, Prettier on changed files and `next build` passed. Playwright
  in installed Chrome: `alert-provider.spec.ts` 3, `alert-name.spec.ts` 3,
  `preset-columns.spec.ts` 8 and `redesign.spec.ts` 6 passed. The stack's UI dev server
  was stopped for this run and restarted by Start.
- Shared local stack, 2026-10-31, at the user's request: backed up `keep_local` to
  `.local/runtime/pre-0060-provider.dump`; `Start -Restart` applied 0060 (head 0060) and
  stopped at `search_mapping_mismatch`; the search rebuild (job `dca59f01`) completed
  and switched the alias; `Start` then `local-v2.ps1 -Action Start -Restart` (17 gateway
  checks). The backfill filled 69 alerts (33 and 36 in the two tenants, none
  unresolved) and a rerun filled none; every provider matched its latest delivery
  route (v1 36 and v2 31 `api`, 2 `grafana` whose earlier Grafana deliveries had no
  `generatorURL`). S1 5 passed, S2 1 passed, S3 verify (17 checks) and send passed (run
  `a7855fa0`: three native alerts `api`, the Grafana one `grafana` with its rule URL,
  Global detail 404). A temporary Playwright journey with real Keycloak sign-in as
  `local-editor` (screenshots under ignored `.local/verification/rev55/`): Grafana
  alert detail shows Provider Grafana and Open alert rule with the URL, `_blank` and
  `noopener noreferrer`; an API alert shows API and no rule link; real-index CEL
  `provider == "grafana"`, `provider == "api"` and an `alert_rule_url` prefix returned
  1, 3 and 1 of the run's alerts after retrying the documented one-second compile 503;
  a new-preset preview filtered by provider shows the Provider column; dark theme at
  390 px without page overflow.
- Not run: S4, the full mocked Playwright suite, `integration-real.spec.ts`,
  Kafka-broker integration cases, and a delivery from a real Grafana alert rule (the
  sender posts a webhook-shaped body, so Grafana's own `generatorURL` was not observed).

## 2026-10-31 Optional alert name on native v2 (REV-54)

The user asked for an optional v2 `name` defaulting to `key_field`, with Grafana alerts
named by the alert rule, and approved the plan with one change: a supplied name is part
of the v2 identity. Register REV-54; [alert operations](https://github.com/keep-alert-operations/keep-design/blob/main/specs/spec-alert-operations.md#5-v2-identity-encoding)
field inventory, 1, 3, 5, 7 and 24; operator operations 18. Committed on 2026-10-31
on `codex/alert-name` branches cut from main, opened as pull requests and merged with merge
commits at the user's request: contracts #6 (`9aad257`), domain #15 (`42cbf58`), migrations
#7 (`f139f26`), API #11 (`6af7304`), indexer #11 (`4a70311`), processor #8 (`85c8f19`),
correlation #7 (`5dca645`), ingestion #9 (`881064f`), frontend #15 (`dfefba5`), design #19
(`144b00d`) and delivery #26 (`afc661b`). CI `verify` passed on each pull request before it
merged. Branch heads: contracts `97f374e`, domain `5ce59b3` (pins contracts `97f374e`),
migrations `8f2e4fc`, design `bb56bcf`, API `40a3f4a`, indexer `62e5fd1`, processor
`74c763a`, correlation `b156344` and ingestion `a398431` (each pins domain `5ce59b3`;
processor, correlation and ingestion change nothing else) and frontend `7967efb` (pins
`@keep/contracts` `97f374e`). This delivery change pins the merged main heads in the manifest
and the service pins in `pyproject.toml` and the lock; the services' own locks keep domain
`5ce59b3` and contracts `97f374e`, which have the same trees as their merge commits.
Redeployed on the shared local stack from these main heads;
not deployed elsewhere.

- Contracts: `name` is an optional v2 identifier (256 characters, no control characters);
  a named delivery uses identity format 2 (`alerts:v2:identity:2`, the name appended) and an
  unnamed one keeps format 1 byte for byte. Grafana maps the required `alertname` label.
  Ingestion OpenAPI regenerated with `generate_http_contracts.py`; Kafka envelopes unchanged.
- Migrations: 0059 adds nullable `alerts.name` (no rewrite); README, checksums, head,
  chain-length and upgrade-from-0058 tests.
- Domain: `alert_name()` resolves the effective name (supplied, else v2 `key_field`, else
  null) for CEL evaluation, presentation, correlation fields and group keys and search
  documents; `name` joins the catalog, rule fields, sort, columns, grouping and `q` tokens;
  maintenance proof omits an absent name so earlier proof stays byte-identical.
- API: the maintenance window alert list returns the name. Indexer: reconciliation tokens
  include the name.
  The local search bootstrap also accepts a serving index the rebuild CLI produced
  under the same local binding, so the local stack can take a mapping change that
  rewrites every document: it must match a completed local rebuild job for that index and
  epoch and carry that job's metadata (indexer unit 93 with 5 new cases).
- Frontend: the Feed title cell shows the name with the message under it; alert detail,
  dismiss and link dialogs and incident and maintenance lists use the name; Group by and
  sort offer Alert name; the title column is labelled Alert; `generated.ts` regenerated;
  `docs/ui-design.md`.
- Design: REV-54, alert operations, operator operations 18, alerts technical 6, preset
  operations 4, verification plan "Alert name (REV-54)", `check_docs.py` REV-01..54.
  Delivery: this entry, the readiness rollout note, `verify_documents.py` REV-01..54, the
  Grafana admission fixture, the local runtime's "Search mapping changes" procedure, and the
  S3 sender (`local_v2_verify.py send`), whose three demo alerts now carry names (High CPU
  usage, Slow API responses, Background queue backlog) and are checked by name; the user
  chose this over a readable default, so unnamed alerts keep their key as the name.
- Executed on 2026-10-31 on the uncommitted branches, with delivery's `.venv` holding
  editable siblings and an isolated PostgreSQL 18.2 (port 55490) and Elasticsearch 9.0
  (port 59290, plain HTTP) holding synthetic data only; the shared local stack was not
  touched. Unit suites: contracts 43, domain 562 (9 new), migrations 5, API 224, ingestion
  103, processor 49, correlation 2, indexer 88 and delivery 256 (65 skipped for unset
  services). Migrations unit and Alembic integration 38 passed, including upgrade from
  0058. Elasticsearch compatibility: domain 5 and indexer 1, with `name` equality,
  prefix, presence and `q` checked against native evaluation. Delivery integration, by
  module: `test_alert_name.py` 3 and `test_alert_name_rules.py` 2 (a maintenance window
  on `name` suppresses the named alert and the unnamed one by its key, and its alert list
  returns the effective names; a correlation rule on `name` opens an incident only for the
  named alert), `test_kafka_first.py` 6 (3 skipped without a broker),
  `test_kafka_maintenance_inline.py` 16, `test_source_driven_maintenance.py` 2,
  `test_search_pipeline.py` 2, `test_search_rebuild.py` 7, `test_grafana_admission.py` 2
  (the rule name is stored in the payload), and maintenance, correlation,
  preset grouping, dismissal, product and display-name modules in one batch (65 passed,
  12 skipped).
  Failures in that first batch were environmental and passed on rerun: native CEL
  compiles missing the one-second deadline on a loaded machine (503
  `cel_compilation_unavailable`), Elasticsearch 5-second client timeouts (index creation
  takes about 3 s idle here) and a session database dirtied by an earlier run killed by its
  timeout. The new rules tests retry that documented 503. Not run: the full delivery
  integration suite (it exceeded a 50-minute limit without a summary), Kafka-broker cases
  and the indexer search-bootstrap cases, which need HTTPS Elasticsearch. Design
  `check_docs.py`; delivery `verify_documents.py`, `check_context.py`, `check_contracts.py`
  and `verify_boundaries.py` passed.
- Frontend: `tsc --noEmit`; Prettier on every changed file (`format:check` flags only CRLF
  working copies of untouched files on this Windows checkout). Playwright in installed
  Chrome (the pinned headless shell is not installed): `alert-name.spec.ts` 3 plus the
  affected columns, grouping, dismissal and link-incident specs, 26 passed. The real HTTPS
  browser/API/PostgreSQL case in `integration-real.spec.ts` seeds a named v2 alert in a
  specific tenant: the detail API returns its name and 64-character key, the page heading
  is the name with the message under it, and the v1 alert keeps its message; the existing
  acknowledge-and-note case passed alongside it. Earlier attempts timed out with about
  2.6 GB of memory free and passed once the isolated Elasticsearch was stopped. Not rerun after the last CSS change: the mocked spec (Next.js refuses a second dev server
  in this checkout while the stack's UI runs from it); the change passed on the live stack.
- Shared local stack, 2026-10-31, run `cfd8f14b-14a6-4067-aac9-54fb4b97020d` (ledger and
  screenshots under ignored `.local/verification/`), at the user's request: stopped the
  stale REV-53 worktree API (58100) and UI (3443) after the user approved it; `Start
  -Restart` applied 0058 and 0059 to `keep_local` (head 0059) and stopped at
  `search_mapping_mismatch` as expected; the search rebuild (job `8e70281c`) copied all 52
  documents into `keep-local-alerts-8e70281c-…` and switched the alias, existing v2 alerts
  named by their key; `Start` then started the workers; `local-v2.ps1 -Action Start
  -Restart` was also needed, because plain Start leaves the v2 private ingestion on old
  code (a first send against it rejected `name` as an unknown field and admitted a Grafana
  alert without `alertname`). One rebuild CLI `start` returned the generic
  `search_rebuild_unavailable`; the same `start_rebuild` call succeeded at once, cause not
  established. Then S1 identity 5 passed, S2 native v1 1 passed, S3 gateway verify (17
  checks) and send (3 alerts, isolation) passed, and S4 in Chrome with real Keycloak
  sign-in as `local-editor` passed (High severity, link to the S2 alert, a note kept over
  reload, resolve leaving the alert firing, reopen starting a second cycle; the note check
  was resumed on the same incident after a hidden duplicate matched). REV-54 through Kong:
  unnamed and named v2 alerts 202, the named repeat updated the same alert (resolved), a
  renamed one became a separate alert, a blank name 422 `invalid_string` on `name`, and
  Grafana 207 with the `alertname` member accepted and the other rejected on
  `labels.alertname`. In the browser: Feed rows show each name with its message, the
  unnamed alert its key; Group by Alert name; `name ==` CEL finds exactly the named
  alert; free-text `outage` finds the renamed one; the alert page heading is the name with
  the message beside it; dark theme and 390 px without page overflow.
  After the sender change, `local_v2_verify.py send` admitted and verified the three named
  demo alerts in Local Demo (run `4c164e53`); earlier unnamed demo alerts keep their keys.
- Local redeploy from main, 2026-10-31, after the merges: all eleven checkouts on `main`,
  clean and matching the manifest (`workspace.py inventory`); `local-runtime.ps1 -Action
  Start -Restart` completed in one pass (migrations at 0059, the search bootstrap accepted
  the rebuilt index, the three workers healthy, local v2 restarted with its 17 gateway
  checks). S1 5 passed, S2 1 passed, S3 verify and send passed, the send confirming the
  three demo alerts by name. S4 and the alert-name browser and Grafana journey were not
  rerun after the redeploy; they passed earlier the same day on identical trees.
- Full mocked Playwright suite in installed Chrome: 236 passed, 10 skipped, 2 failed under
  load (a correlation-rules loading state and expired sign-in recovery, outside this
  change); both passed when repeated. `next build` passed. Domain's first rerun after the
  browser suite hit the CEL compile deadline; the next run passed 562.
## 2026-10-30 Incident reports by period (REV-53)

The user approved the [incident reports mock](https://claude.ai/artifact/NxBWGUChKyvq1CnRJmxoky)
(option A, incidents only; noise reports left for later) and the
[implementation plan](../docs/incident-reports-implementation-plan.md). Register REV-53;
[incident operations 20](https://github.com/keep-alert-operations/keep-design/blob/main/specs/spec-incident-operations.md#20-incident-reports-i5-n3-rev-53).
Merged to main through pull requests with merge commits on 2026-10-31, after REV-52
(design #17 `dbccc7a`, frontend #13 `06a8d7b`), at the user's request: design #18
(`bb0a03e`), contracts #5 (`b01b099`), migrations #6 (`4abfd60`), API #10 (`81638f5`)
and frontend #14 (`6fd65f7`; it merged main to keep both REV-52 and REV-53
paragraphs in `docs/ui-design.md`). CI `verify` passed on every pull request. This
delivery change pins those merged heads in the manifest, `pyproject.toml` and the lock;
the frontend and design heads include REV-52, which had no delivery entry of its own.
Domain, ingestion, processor, correlation and indexer are unchanged.

- Migrations: 0058 indexes `incident_cycles(tenant_id,opened_at)`, `(tenant_id,resolved_at)`
  where resolved and `incident_activity(incident_id,recorded_at)` for `assignment` and
  `eligibility_lost`; README, checksums, head and chain-length tests, and an upgrade test
  that the report's reads use the leaf indexes on all 32 partitions.
- API: `GET /api/tenants/{tenant_id}/reports/incidents` (`reports/incidents.py`, pure
  `reports/figures.py`). One read-only repeatable-read transaction after `authorize`
  (view): cycles opened or resolved in the period and the previous period (1.2 s budget,
  503 `query_deadline`, 100,000-cycle limit 422 `report_too_large`), then the period's
  assignment history in a savepoint (0.7 s budget; on timeout first response and the
  assignee breakdown are reported unavailable). Day and week bins are computed with the
  pinned tzdata, so DST days have 23 or 25 hours. The history read is set-based: per-cycle
  lookups took about 2 s on 20,000 cycles, and planning a literal 20,000-element id array
  took 0.55 s, so the array goes through a scalar subquery.
- Contracts: regenerated with `generate_http_contracts.py`; additive only (one path and
  18 `Report*`/`IncidentReport*` schemas, no existing path or schema changed).
- Frontend: Reports rail item, `reports-pages.tsx`, `styles/reports.css`, `chart-1` and
  `chart-2` tokens (validated with the dataviz palette checker for both themes), the
  incident list reading its filters from the URL once, `generated.ts` regenerated from
  the local contracts, `docs/ui-design.md` and `DESIGN.md`. `.impeccable/design.json`
  was not regenerated.
- Design: REV-53, incident operations 20 and preamble, system completion 3 and 10,
  specification map, verification plan "Incident reports (REV-53)", `check_docs.py`
  REV-01..53, context `task-map.json` and rendered routes. Delivery: this entry, the
  plan, `verify_documents.py` REV-01..53 and the readiness rollout note.
- Executed on 2026-10-30 on the uncommitted worktrees, with delivery's `.venv` holding
  editable siblings and an isolated PostgreSQL 18.2 container with synthetic data only:
  migrations unit and Alembic integration 37 passed; `test_incident_reports.py` 5
  passed (lifecycle through the API, exact figures on seeded history with a deleted rule,
  a retired incident and another tenant, the partial result on a forced history timeout,
  access and validation, and a 90-day report over 20,000 cycles and 200,000 activity
  rows in 0.69 s through the API); API report unit tests 14 passed. Coordinated unit
  suites passed: contracts 33, domain 553, migrations 5, API 224, ingestion 103,
  processor 49, correlation 2, indexer 88 and delivery 256 (65 skipped for unset
  services). Five API unit tests that start the native CEL compiler first failed on its
  one-second deadline while the browser suite ran alongside; they passed on an idle rerun.
  Design `check_docs.py`; delivery `verify_documents.py`, `check_context.py`,
  `check_contracts.py` (OpenAPI matches the application) and `verify_boundaries.py`
  passed. Frontend: `tsc --noEmit` and `next build` passed (frontend has no lint script;
  `format:check` flags only CRLF working copies of untouched files on this Windows
  checkout, and every changed file passes Prettier). Playwright in installed Chrome (the
  pinned headless shell 1243 is not installed): the full suite 234 passed and 8 skipped;
  `incident-report.spec.ts` 6 passed (default period request, figures and deltas, the
  breakdown and its link into the filtered Incidents list, 90 days and custom past
  retention, 24 hours, Compare off, first load, empty, partial with Retry, failure with
  Retry, refresh keeping figures, keyboard definitions, table view, dark and 390 px); the
  real HTTPS browser/API/PostgreSQL case in `integration-real.spec.ts` passed (empty
  period, held first load, figures from real incident commands, breakdown with "(you)",
  light and dark at 1280 and 390 px with no page overflow, a failed report recovering on
  Retry, and the Critical row opening the filtered Incidents list); its screenshots were
  reviewed.
- Executed on the shared local stack, 2026-10-30, at the user's request: the worktree
  API ran on 127.0.0.1:58100 and the worktree UI replaced the main UI on
  https://localhost:3443; the main API, ingestion and workers were unchanged, and Kafka
  was started from the main Compose configuration. Migration 0058 was not applied to
  `keep_local`, so main's migration history stays valid; the report is correct
  without it. S1 identity 5 passed and S2 native v1 1 passed (run from the main
  frontend checkout as black-box suites). S4 with real Keycloak sign-in as
  `local-editor` passed in installed Chrome: explicit High severity, link to the run's
  alert, a note kept over reload, assignment, Investigating, Resolved with the alert
  still firing, and a reopen starting a second cycle with the link kept. The Reports
  page then showed this activity (24 hours in Global: 4 opened, 3 new and 1 reopened,
  1 resolved and reopened, first response 378 s); light and dark at desktop and
  390 px, first load, a failed report recovering on Retry, and Local Demo's empty
  24 hours were captured. Two earlier attempts left synthetic incidents: their notes
  returned 409 because the test typed before the live refresh updated the notes
  revision after linking, which the page reports as "The resource changed". Ledger and
  screenshots are under ignored `.local/verification/6966c7d1-3625-4146-8cd7-8044589efb1d`.
- Not run: S3 (Kong and the local v2 services were stopped; ingestion is unchanged),
  Kafka- and Elasticsearch-bound suites, CI and production qualification.

## 2026-10-29 Plainer alert actions and a steadier dismiss dialog (REV-51)

After trying REV-49 on the local stack the user asked to drop the "…" from Dismiss,
Link to incident and Assign in the row menu and on the alert page, to give every
alert-page action an icon, to stop the dismiss dialog flagging an empty custom number
as an error, and to keep the dialog one size. Frontend only; no API, contract or
migration change. Merged to main through pull requests on 2026-10-29: frontend #12
(`1a3dfc5`) and design #16 (`c973b4d`), whose CI `verify` passed; this delivery change
pins both heads in the manifest.

- Frontend: `icons.tsx` gains view, resolve, reopen, assign, link, clock, undo and
  external icons; `alerts.tsx` uses them on View alert, Resolve/Reopen alert, Dismiss,
  Assign, Link to incident, Open runbook and the band's Change and Undismiss;
  `alert-table.tsx` drops the ellipses from its row menu. `dismiss-dialog.tsx` treats an
  empty custom field as waiting (neutral message, no red border, Dismiss disabled) and
  stacks both modes, the longest summary and command errors in fixed grid cells.
  `docs/ui-design.md` describes it. Bulk actions and incident pages keep "Assign…".
- Tests: `dismissal.spec.ts` gains an empty-custom and constant-size case; its
  refresh case compares runs with and without a dismissal ending, with the live
  stream held so reconnect reloads cannot fall in the window. Label expectations
  updated in ui-cleanup, link-incident, redesign, workspace, local-runtime and
  integration-real specs.
- Design: REV-51; alert operations 29 and incident operations 5 wording;
  `check_docs.py` expects REV-01 through REV-51. Delivery: `verify_documents.py`
  expects REV-51; client guide step "Select **Assign**" (the HTML edition was edited to
  match because no `marked` module is installed to rerun `build-guide.mjs`).
- Executed against the running local HTTPS dev server (mocked API routes, installed
  Chrome): `tsc --noEmit` passed; the dismissal spec passed 20 of 20 repeats; 75 tests
  across dismissal, ui-cleanup, link-incident, redesign, workspace, grouping,
  quick-views, alert-drag-select, loading-states, theme and alert-evidence passed. In
  the signed-in local app the dialog measured 546 px in every state at 1024 px and
  668 px at phone width; a real click on the empty custom field showed the neutral
  message. Design `check_docs.py`, delivery `verify_documents.py` and
  `check_context.py` passed.

## 2026-10-29 Free panel width and height, sized on the grid only (REV-50)

The user asked to remove Width and Height from the panel create/edit dialog, remove the
panel's maximum height and let width grow one column at a time to the full page width.
See the design register REV-50 and dashboard operations 4. It was built as REV-49 with
migration 0056; the timed alert dismissal merged REV-49 and 0056 first, so it was
renumbered REV-50 with migration 0057 and rebased onto those mains. Merged to main
through pull requests on 2026-10-29 with merge commits, in dependency order: domain #13
(`d34e038`), contracts #4 (`9f4736f`), migrations #5 (`2d0e8c7`), API #8 (`5bb8de8`),
ingestion #7 (`b20440a`), processor #6 (`fcd38b4`), correlation #5 (`2535bea`) and
indexer #9 (`f605f5b`) (each pins domain `d34e038`), frontend #10 (`4b3a266`, pins
contracts `9f4736f`) and design #14 (`cf76bb7`). Every PR's CI `verify` passed on its
final head before its merge. This delivery commit pins those heads in the manifest and
lock. Domain keeps pinning contracts `ae5ce85`: only the HTTP schema files changed, which
the contract check reads from the workspace checkout. Old layouts stay valid.

- Domain: `Panel.w` is an integer 3–12 and `Panel.h` an integer from 2, still inside
  x+w <= 12 and y+h <= 100; new `tests/unit/test_dashboard_panel_size.py`.
- Migrations: 0057 replaces the `dashboard_panels` checks `w IN (3,4,6,12)` and
  `h IN (2,3,4)` with `w BETWEEN 3 AND 12` and `h >= 2`; the grid check is unchanged.
  No stopped-writer window; run it before the updated API. The signed-in journey found
  it: without it PostgreSQL rejected a 7 by 8 panel, which the API reports as 503
  `database_unavailable`.
- Contracts: panel `w`/`h` enums become integer ranges in `openapi.json` and
  `product.openapi.json`, on top of `set_dismissal`.
- Frontend: the panel dialog drops the Width and Height selects; `dashboard-layout.ts`
  validates whole sizes from 3 by 2; pointer resize snaps to the nearest whole column
  and unit up to the row edge and the grid bound; arrow keys step by one. Below 1024
  pixels the handles stay hidden, so size can no longer be changed there.
  `generated.ts` matches `npm run generate` from contracts `9f4736f`.
- Tests: `dashboard-layout.spec.ts` adds a keyboard case (width 3 to 12 one column at a
  time, height 2 to 9, no size fields in the dialog, saved `w: 12, h: 9`) and
  `placePanel` checks; the responsive cases edit the title instead of the removed
  Height select.
- Executed on the rebased code: domain unit suite 553 passed; migrations unit and
  Alembic integration on a disposable PostgreSQL 18.2 container 35 passed (chain to
  0057, upgrade through 0056); frontend `tsc --noEmit`; design `check_docs.py`; delivery
  `verify_documents.py`, `check_context.py`, `check_contracts.py` and
  `verify_boundaries.py`; Poetry 2.3.1 `check --lock` in delivery and all five services.
  Before the rebase (frontend on `79412f6`, isolated copy, installed Chrome):
  `dashboard-layout` 37 of 38 passed; the failure, "picking up a settling panel
  preserves its visible position", fails intermittently on base `79412f6` too.
  `preset-choices`, `dashboard-counts` and `redesign` passed. API unit failures seen
  then were native-CEL tests that pass on rerun alone.
- Signed-in local journey (2026-10-29, before the rebase, without the dismissal): the
  local Product API was restarted on the new domain with the launcher's environment
  and process record, and the migration then numbered 0056 was applied with
  `scripts/local_identity.py database`. As Local Administrator on Global at 1440 by 900,
  a new `smoke-rev49 panel size` dashboard got a `testing` panel; the Create and Edit
  panel dialogs show no Width or Height. Arrow keys gave 5 by 6 and a corner drag
  snapped to 7 by 8. Save before the migration returned 503; after it the create
  returned 201 and reload read `w: 7, h: 8`. Widening stopped at 12; the update returned
  200 and reload read `w: 12, h: 10`. Deleting the smoke dashboard returned 503
  `recovery_not_ready` (local recovery gate closed), so dashboard `b1bfe88c-…` remains.
- Local stack: its ledger recorded that pre-renumbering `0056_free_panel_size.sql`; the
  row was removed and `alembic_version` set back to 0055 so the merged 0056 and 0057
  apply through the migration step.
- Not run: the journey on the merged code, `next build`, the full Playwright suite and
  delivery integration tests against PostgreSQL.

## 2026-10-29 Dismiss an alert for a time window (REV-49)

The user asked to dismiss an alert for minutes, hours or until a date, approved the
[dismiss mock](https://claude.ai/artifact/Nvp1SJzsc29Y1HYSnfcK99) (dismissed alerts are
suppressed) and chose that the first source update after a dismissal ends may restart
correlation, as an ended maintenance window does. See the design register REV-49 and
alert operations 29. Merged to main through pull requests on 2026-10-29 with merge
commits, in dependency order: contracts #3 (`ae5ce85`), migrations #4 (`5086d7e`),
domain #14 (`3b1bf0e`, pins contracts `ae5ce85`), API #9 (`07f50bf`), indexer #10,
processor #7, correlation #6 and ingestion #8 (each pins domain `3b1bf0e`), frontend #11
(`672a0c6`, pins contracts `ae5ce85`) and design #15 (`9b3c07c`). Every PR's CI
`verify` passed before its merge; the API run first failed on the OpenAPI display-field
test and the frontend run on Prettier, both fixed before merging. This delivery commit
pins those heads in the manifest and lock.

- Migrations: `0056_alert_dismissal` adds `alerts.dismissed_until`, `dismissed_at`,
  `dismissed_by`, a completeness check and a partial index. Additive; the stored
  `suppressed` flag keeps meaning source and maintenance causes.
- Contracts: `DismissalValue` and the `set_dismissal` alert command kind (not bulk);
  HTTP schemas regenerated with `qualification/generate_http_contracts.py`.
- Domain: `alerts/dismissal.py`; `apply_command` validates firing-only, server-clock
  durations and the 30-day bound; a new occurrence ends a dismissal; the first source
  input or command at or after the end clears it. Reads, CEL `suppressed`, feed and count
  filters and incident counts treat a running dismissal as suppression at their clock.
  Correlation treats a recorded dismissal as suppression until a write clears it;
  dismissing calls `release_alert`; a maintenance release during a dismissal creates no
  qualifier. Search documents carry `dismissed_until` only when present; feed, group
  and count responses return `next_change_at` from a global aggregation in the same
  request.
- API: `set_dismissal` behind `KEEP_ALERT_DISMISSAL_ENABLED` (default off), the reason
  written as a note in the same transaction, command and detail responses with
  `dismissal`.
- Frontend: `dismiss-dialog.tsx`; Dismiss…, Change dismissal… and Undismiss in the row
  menu and on the alert page; "Suppressed · until" indicator; detail band and history
  labels; Feed and alert page refresh at the end. Client regenerated with `@keep/contracts`
  pinned to `ae5ce85`.
- Rollout: run 0056; deploy the indexer and writers; rebuild the search index so it has
  the `dismissed_until` mapping (strict mapping; local bootstrap compares it exactly);
  then enable the flag; then the UI. Rollback is the flag; older code ignores the
  columns, so a dismissed alert becomes visible rather than hidden.
- Executed (this checkout, editable worktree sources, disposable PostgreSQL 18 on
  127.0.0.1:55491, local Elasticsearch 9.0 test indices, no Kafka binding):
  unit suites: domain 551 and API 210 with only CEL one-second compile-deadline timeouts
  failing (different tests each run; they pass on rerun), contracts 33, migrations
  unit and Alembic integration 34, indexer 88, processor 49, correlation 2; new
  `test_dismissal.py` (domain, 10), contracts `test_alert_dismissal_command.py` and
  delivery `test_alert_dismissal.py` (4, with `test_product` 9) passed. The delivery
  integration suite run file by file had failures in 20 files; rerunning those files on
  this branch and on `main` (`keep-workspace` checkout, same bindings) gave 17 failing
  tests here and 69 on `main`. The only branch-only failures were `test_cel_routes`
  compile-deadline timeouts, which then passed 2 of 3 reruns, matching `main`'s latency.
  Kafka-bound cases were skipped without `KEEP_TEST_KAFKA_BOOTSTRAP`. Design
  `check_docs.py`, delivery `verify_documents.py`, `check_context.py` (after
  `context.py render`), `check_contracts.py` and `verify_boundaries.py` passed.
  Frontend with installed Chrome: `tsc --noEmit` and Prettier on changed files passed;
  new `dismissal.spec.ts` (5 cases, run twice) and the related grouping, quick-views,
  preset-columns, redesign, workspace, alert-drag-select, preset-settings-tabs,
  loading-states, alert-evidence, live-workspace-recovery, theme and ui-cleanup specs
  (87) passed; the real HTTPS browser/API/PostgreSQL journey (`integration-real.spec.ts`,
  new dismissal case: dialog, error state, dismiss with reason, band, reload, change to
  one minute, return by time alone, undismiss, history labels, phone width) passed. The
  existing real smoke passed once and later timed out in its 15-second fixture call
  on the loaded host.
- Not run: S1–S4 on the shared local stack (its database and search index were left
  untouched; it needs 0056 and a rebuild first), Kafka-bound integration, the search
  rebuild against a mapping change, and delivery CI on the pinned heads.

## 2026-10-28 Link an alert to an incident from the alert (REV-48)

The user asked to link an alert to an incident from the alert page and from the Feed
row's ⋯ menu. See the [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-48--link-an-alert-to-an-incident-from-the-alert-2026-10-28).
Frontend only: it reuses the existing link and move commands; no API, contract or
migration change. Merged to main through pull requests on 2026-10-28 by rebase:
frontend [#9](https://github.com/keep-alert-operations/keep-frontend/pull/9) as
`4fb364c` (on `79412f6`, which merged drag-to-select as #8) and design
[#13](https://github.com/keep-alert-operations/keep-design/pull/13) as `d2f1f1f`.
The workspace manifest names those heads. Tests and the local journey ran on
drag-to-select commit `4c5fb8f` plus this change; `4c5fb8f` and `79412f6` have
identical trees, and the rebased commit passes `tsc`. CI: frontend and design
`verify` passed on the pull-request heads before the merges.

- Frontend: new `link-incident.tsx` (`LinkIncidentDialog`: search active incidents,
  choose one, Link at its revision, or Move with both revisions when another active
  incident owns the alert); `alerts.tsx` opens it from the alert page (beside Assign…)
  and the Feed rows; `presets-pages.tsx` from preset result rows; `alert-table.tsx`
  and `alert-groups.tsx` carry `onLinkIncident` to the row menu; `incidents.css`
  styles it; `docs/ui-design.md` describes it.
- Tests: new `link-incident.spec.ts` (4 cases: Feed menu link body and path; alert page
  move body with both revisions and the owner marked Linked here; Escape returns
  focus without a command; viewers see no action); `ui-cleanup.spec.ts` expects the
  third menu item.
- Design: REV-48; incident operations 5; `scripts/check_docs.py` expects REV-01
  through REV-48. Delivery: `verify_documents.py` expects REV-01 through REV-48.
- Executed with installed Edge against the already-running HTTPS dev server (mocked
  API routes, as the specs define): `tsc --noEmit` passed; Prettier passed on every
  changed file; `link-incident`, `alert-drag-select`, `ui-cleanup`, `grouping`,
  `quick-views`, `preset-columns`, `preset-settings-tabs`, `alert-evidence`,
  `redesign`, `incident-notes` and `incident-filters` passed (`ui-cleanup` after its
  menu expectation was updated). Design `check_docs.py`, delivery
  `verify_documents.py` and `check_context.py` passed.
- Signed-in local journey (run `fdbfd6a6-dd0f-49b4-8ffd-18f34272b9c4`, ledger under
  `.local/verification/`): the user signed in as Local Administrator on Global; the
  running dev server served this working tree against the unchanged local API. From
  the Feed row menu a synthetic firing alert with no incident was linked to a new
  `smoke-fdbfd6a6` incident (link 200; the row showed it); from the alert page the
  dialog named that owner, marked it Linked here and offered Move to incident, which
  moved the alert to a second smoke incident (move-alerts 200). Both incidents' and
  the alert's activity recorded link and move. Cleanup unlinked the alert and resolved
  both smoke incidents. The only console error was one `view-state` 500 shortly after
  sign-in, before any link command.
- Not run: the full Playwright suite and `next build`.

## 2026-10-28 Preset editor settings in tabs (REV-47)

The user found the preset create/update screen overloaded and chose option D of the
[preset editor options canvas](https://claude.ai/artifact/CkERUg32kLwT2AuWdzSJML),
keeping Validate CEL. See the [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-47--preset-editor-settings-in-tabs-beside-the-preview-2026-10-28).

Merged to main through pull requests on 2026-10-28: frontend
[#7](https://github.com/keep-alert-operations/keep-frontend/pull/7) as `e578791`
and design [#12](https://github.com/keep-alert-operations/keep-design/pull/12) as
`715eb5a`, both rebased onto unchanged mains (`9270f25`, `b63ac17`). The workspace
manifest names those heads. Frontend only: no API, contract or migration change.
CI: design `verify` passed; frontend `verify` (format, typecheck, `next build`) passed
on the pushed commit before the merge, and the pull-request run of the same commit
passed just after it.

- Frontend: `definition-editor.tsx` splits the editor into the preview panel (draft
  strip, quick views, table) and a Preset settings panel (Name, then Filter, Columns,
  Sort and Group by tabs); `cel-editor.tsx` replaces the preset-only `fieldChips` row
  with a `referencePopover` option and reports validity through `onValidity`;
  `presets.css` and `alerts.css` restyle them. `docs/ui-design.md` and `DESIGN.md`
  describe the screen.
- Tests: new `preset-settings-tabs.spec.ts` (6 cases: keyboard tabs and kept state,
  hidden-tab problem flags, empty name, 422 save opens Filter, Add columns and the
  saved body, popover and Escape); `preset-columns`, `grouping` and `cel-editor`
  updated for the tabs, the column list name, the Group by radios and the popover.
- Design: REV-47; `scripts/check_docs.py` expects REV-01 through REV-47. Delivery:
  `verify_documents.py` expects REV-01 through REV-47.
- Executed on the final code with installed Chrome against the already-running HTTPS
  dev server (mocked API routes, as the specs define): `tsc --noEmit` passed;
  Prettier passed on every changed file; the four affected specs plus quick-views and
  ui-cleanup ran 35 passed; an earlier run of the related specs (quick-views,
  ui-cleanup, configuration-history, workspace, redesign, loading-states, theme,
  preset-choices, navigation-session filters) ran 216 passed, 7 skipped, before three
  CSS-only fixes found by screenshots (popover clipped by the settings panel, tab bar
  cut off at 375 pixels, radio labels stacked by the global label rule). Screenshots
  at 1440, 1024, 900 and 375 pixels in light and dark were reviewed. Design
  `check_docs.py` passed; the Impeccable detector reported only three pre-existing
  radius advisories.
- Not run: `next build` (it would share `.next` with the running dev server), the
  full Playwright suite, a signed-in journey on the local stack (Docker and the API
  were down), and CI. `prettier --check src tests` still reports 54 untouched files
  whose working copies have CRLF endings.

## 2026-10-27 REV-39–46 merged to main

The user asked to merge the grouping work together with the then-uncommitted REV-39–41
and REV-46 code and the client-guide refresh. Each is its own commit; every repository
fast-forwarded main to its branch (`codex/alert-grouping`, or
`codex/always-on-correlation-maintenance` for correlation, processor, indexer and
ingestion). Python services pin keep-domain `98986b6`, frontend pins keep-contracts
`749f670`, and delivery's manifest and lock name the merged heads.

Executed on the final code before the repins, with editable siblings (Windows, Python
3.13, a disposable PostgreSQL 18.2 container):

- Unit: domain 541, API 210, indexer 88, ingestion 103, processor 49, migrations 5 and
  correlation 2 passed. The processor's two receive-lead tests first failed because
  REV-41 moved their log values into the message; the tests now read the message.
- Integration: migrations Alembic 28 passed (chain 0052→0055); processor 3 passed;
  delivery 419 passed, 36 skipped, 12 failed while the browser suite ran in parallel.
  All 12 (cutover literal check, inline maintenance, maintenance alert test, idle
  reconciliation, scalability page statements) passed when rerun with their modules,
  24 passed.
- Frontend: `tsc --noEmit` passed; with installed Chrome against the running HTTPS dev
  server, 208 passed, 7 skipped and 2 failed waiting on a first page compile (grouping
  Save as preset, theme persistence); both specs passed on rerun, 8 passed.
- Documents and boundaries: design `check_docs.py`, `verify_documents.py`,
  `check_context.py`, `check_contracts.py` and `verify_boundaries.py` passed.
- REV-46 signed-in local journey: see the REV-46 entry below.

Not run: Elasticsearch- and Kafka-bound integration cases (no isolated bindings were
supplied, so they skipped), the S1–S4 real-stack suites, and CI on the pushed commits.
The local stack's database was already at 0055.

## 2026-10-27 Resolve an incident when all its linked alerts resolve (REV-46)

The user asked that an incident resolve when all of its linked alerts are resolved. See
the [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-46--resolve-an-incident-when-all-its-linked-alerts-resolve-2026-10-27).

Committed on `codex/alert-grouping` in domain, API, frontend, design and delivery,
above the REV-39–41 code commits, and merged to main with REV-39–46 on 2026-10-27. No
migration or contract change: `cause` is free text.

- Domain: `incidents/state.py` adds `became_resolved` and
  `resolve_when_alerts_resolved` (same effects as manual resolution, cause
  `alerts_resolved`, activity `alerts-resolved`, alert history
  `incident-alerts-resolved`); the source processor and the deferred
  `expire_alert` call it after publishing the transition.
- API: `alerts/routes.py` calls it after single commands and once after a bulk loop.
- Frontend: incident detail, Cycles and Activity name the new cause; alert history names
  the release; the New incident facts no longer say nothing resolves automatically.
  Test: `worker-scope.spec.ts` adds one case and updates the facts text.
- Design: REV-46; incident operations preamble and 4/12; correlation rules 15;
  verification plan Incidents; `scripts/check_docs.py` expects REV-01 through REV-46.
- Delivery: new `tests/integration/test_incident_auto_resolution.py` (4 cases);
  `test_product.py` bulk case now expects the incident resolved; client guide 03/04;
  `verify_documents.py` expects REV-01 through REV-46.
- Checks on the final backend code, in a throwaway PostgreSQL 18.2 container:
  the new file plus `test_product.py` ran 11 passed, 2 failed; the two failures were
  CEL cold-compile deadlines in preset tests and both passed alone. Correlation,
  Kafka correlation batching, source-driven and inline maintenance, inactivity pages,
  incident listing, alert cleanup, incident retirement, correlation cleanup and note
  revision suites ran 81 passed, 1 skipped. API `test_alert_ownership.py` and domain
  lock/preparation unit tests passed; Ruff passed.
- Frontend: TypeScript and Prettier passed; with installed Chrome against the running
  HTTPS dev server, `worker-scope`, `incident-filters` and `incident-notes` ran 18
  passed, and `worker-scope` 6 passed after the copy change.
- Documents: design `check_docs.py` passed; delivery `verify_documents.py` had no errors.
- Signed-in local stack, 27 October, as `local-editor` in Global with the stack restarted
  on this code (migrations at 0055), using the two synthetic `smoke-40060096-…` v1 alerts:
  a new High incident linked both; resolving alert a left it Open; resolving alert b
  resolved it, with "when all linked alerts resolved" in the detail, Cycles ("Cycle 1
  resolved when all linked alerts resolved") and Activity, and alert b's history read
  "Released from its incident after all of the incident's linked alerts resolved". A new
  firing v1 admission for alert a (202) opened occurrence 2 with no incident, and the
  incident stayed resolved.

## 2026-10-27 Assigned to me, quick-view toggle and a shorter Reset (REV-45)

The user asked for a quick filter for alerts assigned to them, for pressing a selected
quick view again to return to All, and for the grouping toolbar's Reset to saved button
to read Reset. See the
[design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-45--assigned-to-me-quick-view-toggle-and-a-shorter-reset-2026-10-27).

Committed locally on the `codex/alert-grouping` branches, not pushed: design
`9d18998` (from `1326e47`), frontend `7d72ad9` (from `04e6827`) and this delivery
commit (from `781e861`). The frontend's existing uncommitted `administration.tsx`
edit is not part of this change and stays uncommitted. No API, domain, contract,
migration or indexer change: `assignee_id` was already in the Feed CEL catalog and the
quick-count batch allows 24 queries.

- Design: REV-45; alert operations, Product API and screens; preset section 4 (Reset);
  verification plan; `scripts/check_docs.py` expects REV-01 through REV-45.
- Frontend: `alert-table.tsx` adds Assigned to me (`assignee_id` equal to the signed-in
  principal's ID, escaped as a CEL string) after a divider without a dot, and pressing
  the selected view again selects All; `composeCel` takes that ID on the Feed, preset
  results and editor preview; `presets-pages.tsx` labels the grouping button Reset with
  a "Back to the saved grouping" tooltip; `DESIGN.md` and `docs/ui-design.md` follow.
  Tests: new `tests/quick-views.spec.ts` (3), and `ui-cleanup.spec.ts` and
  `grouping.spec.ts` updated.
- Delivery: `verify_documents.py` expects REV-01 through REV-45.
- Checks on the final code:
  - Documents: design `check_docs.py` passed; delivery `verify_documents.py` had no
    errors and `check_context.py` exited 0.
  - Frontend: TypeScript passed; Prettier passed on every changed file. Installed
    Chrome against the running HTTPS dev server: the full suite before the toggle ran
    205 passed, 7 skipped, 3 failed (two `dashboard-counts.spec.ts:247` live-refresh
    modes and `preset-columns.spec.ts:268`, whose table did not render within 5
    seconds); all three passed alone, and the dashboard test passed 6 of 6 repeated.
    After the toggle, the quick-view, cleanup, grouping, redesign, history, workspace,
    correlation-tester and preset-columns specs ran 72 passed, 0 failed.
- Not verified: the signed-in local stack (the user chose to skip the live browser
  check and rely on the tests); the full suite was not rerun after the toggle.
- Pending: pushing and the REV-44 pins listed below.

## 2026-10-27 Group alert results by one field (REV-44)

The user asked to group Feed and saved-preset alerts by a field, each group a mini
table, approved the [alert grouping mock](https://claude.ai/artifact/FhJsfdk4VB7kAXkjBfx9Dm)
and the plan, and chose most-alerts-first ordering with a 1,000-value cap. See the
[design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-44--group-alert-results-by-one-field-2026-10-26).

Committed locally on new `codex/alert-grouping` branches, one per repository, not
pushed: design `1326e47` (from `dbe6c9c`), migrations `322e72e` (from `e34fdea`),
domain `279c6be` (from `d4fb748`), API `ccb0733` (from `08bf1ec`), contracts `749f670`
(from `5420c8f`), frontend `04e6827` (from `55ed846`) and this delivery commit (from
`b58a2f6`). The user's own uncommitted always-on correlation work (migrations
0053/0054 and the domain, API, indexer and frontend edits, including a staged domain
deletion) stays out of those commits and uncommitted in the same checkouts. The
migration chain-count expectations in `test_migration_package.py` and
`test_alembic.py` count 0053 and 0054 as well, so they stay uncommitted with that
work.

- Design (`codex/ui-cleanup` @ `dbe6c9c` + edits): REV-44; preset sections 3, 4, 8,
  14 and 16; alert operations 24; technical baseline 17; product model; verification
  plan; `scripts/check_docs.py` expects REV-01 through REV-44.
- Migrations (@ `e34fdea` + the user's 0053/0054): `0055_preset_group_by` adds
  nullable `presets.group_by`, chained after 0054, with its checksum, README note and
  chain tests.
- Domain (@ `d4fb748`): `GROUPABLE` and the optional `PresetDefinition.group_by`;
  `SearchReader.groups` (one composite aggregation for exact counts on the rows'
  PIT, compiled `display_status` filters, 1,000-value cap, one multi-search for the
  shown groups' first rows) and `page(group=...)` for group continuations; group
  labels and response models.
- API (@ `08bf1ec`): preset saves persist `group_by`, and a null value is left out
  of command fingerprints; `POST /alerts/groups`, `POST /presets/preview/groups`, and
  group rows on `GET /alerts` and `POST /presets/preview`.
- Contracts (@ `5420c8f`): `product.openapi.json` and `openapi.json` regenerated with
  `qualification/generate_contracts.py`, additions only.
- Frontend (`codex/ui-cleanup` @ `55ed846`): Group by control, grouped results
  (`alert-groups.tsx`), Feed and preset wiring with Reset to saved, editor field,
  history comparison, styles, `DESIGN.md` and `docs/ui-design.md`; `generated.ts`
  regenerated from the local contracts snapshot (the `@keep/contracts` pin still
  needs advancing after contracts are committed).
- Indexer: no change; every groupable field already has an exact keyword mapping.
- Delivery: `tests/integration/test_preset_grouping.py`; `check_docs.py` and
  `verify_documents.py` expect REV-01 through REV-44.
- Checks on the final code, against the working trees above (including the user's
  uncommitted work):
  - Documents: design `check_docs.py` passed; delivery `verify_documents.py` had no
    errors and `check_context.py` exited 0; `check_contracts.py` reported the OpenAPI
    contract matches the application.
  - Migrations: unit 5 passed; Alembic integration 28 passed (fresh install, upgrades
    from every listed revision through 0054, CLI, privileges) on a disposable
    PostgreSQL 18 cluster.
  - Domain: unit 541 passed; on a real two-shard Elasticsearch 9.0 index, the new
    grouping compatibility tests 4 passed (exact ordered groups, continuations
    without gaps, cursors bound to their group, the empty group last, group-list
    continuation, status groups equal to the Status quick views, the 1,000-value
    cap); the indexer's existing reader compatibility test 1 passed.
  - API: unit 210 passed; with real PostgreSQL, identity and Elasticsearch bindings,
    the configuration, count, read, deletion, retention, command-retention,
    display-name and new grouping suites 66 passed, and the search pipeline, restore
    fencing, product and scalability suites 37 passed; ruff check passed.
  - Frontend: TypeScript passed; Prettier passed on every changed file. The controlled
    Chrome suite (installed Chrome 155, isolated `KEEP_NEXT_DIST_DIR` server) ran 206
    passed, 8 skipped, 0 failed, including the new `tests/grouping.spec.ts` (6). Two
    earlier runs against the shared HTTPS dev server each had one failure of
    `scalability-users.spec.ts:150`, which passed 6 of 6 alone and in the isolated run.
  - Real browser (temporary harness, not committed): a separate API process on the
    final code, a disposable database, a two-shard index of 12 synthetic alerts and
    the running HTTPS dev frontend in Chrome. Severity groups had exact counts in
    severity order with the Severity column hidden, Show 2 more and Show fewer, and
    Collapse and Expand all. Status groups matched the quick-view counts. Assignee groups
    showed the directory name with "(you)" and Unassigned last. Application groups put
    the most alerts first. Save as preset carried the grouping, the preset persisted
    it across reload, the temporary change offered Reset to saved, and an editor change
    to Node put No value last. The run also showed a switch of grouping field briefly
    rendering the previous groups under the new labels; that was fixed and a
    regression test added.
- Local runtime stack, 2026-10-27, at the user's request: after the user hit
  `request_failed` (the API still ran pre-grouping code and returned 405), the
  launcher stopped the API, ingestion, frontend and workers. It restarted the stopped
  Kafka, Kong and Grafana containers and migrated `keep_local` from 0053 through
  0054 and 0055 with the workers stopped. `python -m keep.kafka_cutover
  --record-topic-identity` then verified the broker history and recorded both topic
  IDs, and `local-runtime.ps1 -Action Start` restarted everything on the current
  code (3 workers healthy, local v2 17 gateway checks passed). Two earlier launcher
  attempts stopped with an unhelpful error and a third, captured run completed;
  every step also passed when run alone.
- Signed in through local Keycloak in the desktop browser pane (Local Demo
  tenant, 27 alerts). Feed by Severity gave Critical 5, High 4 and Warning 18, with
  status summaries summing to the quick views (17 Firing, 8 Acknowledged, 2
  Resolved), the Severity column hidden, and Show 5 more growing Warning to
  10 of 18. Feed by Assignee put "Local Administrator (you)" (9) before Unassigned
  (18). The "shilat" preset (`true`, saved without grouping) opened normally; a
  toolbar change to Status gave Firing 17, Acknowledged 8 and Resolved 2 with that
  preset's own columns minus Status, and Reset to saved restored one table without
  changing the saved preset.
- Not verified: the harness run answered the live event stream with one idle event,
  and the signed-in check did not wait for a live invalidation, so live refresh of a
  grouped view is unobserved. Saving a grouping on an existing local preset was not
  done, to leave the user's presets unchanged (covered by the harness run and API
  tests). Dark mode and the production index shard layout were not checked, and the
  p99 search targets are unmeasured.
- Pending: the migrations branch needs the user's 0053 and 0054 committed beneath it
  (0055's `down_revision` is `0054`); pushing; advancing the API's domain pin, the
  frontend's `@keep/contracts` pin and their locks to published commits; and
  delivery manifest pins. The checks above ran on the combined working trees before
  the commits split them.

## 2026-10-26 Quieter alert, preset and dashboard screens (REV-43)

The user asked to quieten the Feed, saved presets and dashboards and approved a mock
before implementation. See the [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-43--quieter-alert-preset-and-dashboard-screens-2026-10-26)
and the frontend [UI mapping](https://github.com/keep-alert-operations/keep-frontend/blob/main/docs/ui-design.md).

- Frontend commit `55ed846` on local branch `codex/ui-cleanup` (from `4b9ed52`), also
  fast-forwarded into local `main`; not pushed: row ⋯ menus with Assign to me or
  Unassign and Resolve or Reopen; no standing Live pill (a quiet notice only when
  delivery is degraded, unavailable or search lags); no revision numbers on those
  screens; lighter quick views with dots and no Active view; plain severity and status
  text, no source line or New chip in rows; times relative to now with the exact time
  in the tooltip. `DESIGN.md`, `.impeccable/design.json` and the docs follow.
- Checks on the final code: TypeScript and Prettier passed; the controlled Chrome
  suite (installed Chrome 155, isolated `KEEP_NEXT_DIST_DIR`) ran 200
  passed, 7 skipped, 0 failed; the preset specs reran 23 passed after a late presets-list
  grid fix. Prettier flags only the checkout's CRLF copies.
  New `tests/ui-cleanup.spec.ts` covers the quick views, the row menu (keyboard,
  Escape, no navigation), relative times, the alert detail and the presets list.
- Real local stack (Chrome, signed in through local Keycloak, run ledger
  `e819557e-a363-42a1-b209-528b2dc3edc1`): Feed header empty while live delivery was
  connected; quick views without Active; a synthetic S2 alert went through Assign to
  me (persisted after reload), Unassign, Resolve and Reopen from its row menu and ended
  firing and unassigned as before, with a second occurrence recorded by the reopen;
  alert detail without revision or source line; presets and dashboards lists without
  revisions; 390px and dark renders.
- Not verified: S2 itself stopped at admission, because local ingestion `/readyz`
  returned 500 and admission 503 (an existing environment fault, left untouched); the
  Global tenant had no saved presets or dashboards, so those screens were checked only
  with controlled fixtures; S1, S3 and S4 were not rerun. No API, contract, migration or
  deployment changed.

## 2026-10-26 Ocean palette on the existing UI (REV-42)

After a redesign round with five palette prototypes, the user kept the existing
frontend design and replaced only its colors with the Ocean palette, in light and
dark. See the [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-42--ocean-palette-on-the-existing-design-2026-10-26)
and the frontend [UI mapping](https://github.com/keep-alert-operations/keep-frontend/blob/main/docs/ui-design.md).

- Frontend local branch `design/6-ocean-palette`: `329cf83` recolors the UI and the
  Keep Keycloak theme; `4b9ed52` adds `DESIGN.md` and `.impeccable/design.json`.
  Not pushed or merged. Every color is a semantic role in `src/app/theme.css`, defined
  once per theme; layout, type, components, copy and behavior are unchanged.
- On that branch: TypeScript passed; Prettier passed apart from the checkout's existing
  CRLF conversion; the isolated `next build` passed; the controlled Chrome suite ran
  194 passed, 7 skipped and 1 failed. The failure, `scalability-users.spec.ts:150`, is a
  request-count race that passed 10 of 10 isolated runs on the branch and with the
  previous CSS.
- Synthetic-fixture renders at 1440 and 390, light and dark, covered the Feed, alert
  detail, incidents, presets, rules, maintenance, dashboards, administration, sign-in
  states and the Keycloak template. The impeccable detector and finish review ran; the
  review's two fixes were applied.
- Not verified: authenticated browsing with real data, the theme inside a running
  Keycloak, and browsers other than Chrome. No dependency, migration, API or deployment
  changed.

## 2026-10-26 Kafka topic incarnation detection (REV-41)

Follow-up to the REV-40 reset: the source processor itself now refuses a recreated
received topic. See the [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-41--kafka-topic-incarnation-detection-in-the-source-2026-10-26)
and [evidence](../qualification/kafka-topic-incarnation-2026-10-26.md).

- Migration 0054 adds `received_topic_id` and `changed_topic_id`; cutover records both.
  The source compares the received topic's ID on every assignment and refuses a
  different (`source_topic_identity_changed`) or unrecorded
  (`kafka_topic_identity_unrecorded`) one before any producer, offset or input.
- Another delivery at a recorded coordinate is `source_coordinate_conflict` and fences
  the partition with no timed retry. Retained failures log the exception class and
  AppError code or SQLSTATE in the message.
- `python -m keep.kafka_cutover --record-topic-identity` records the IDs for an
  earlier cutover or after a reviewed reset, only while broker history matches.
- IDs compare by the low 32 bits of each half: confluent-kafka 2.15.1 on Windows
  reports no more.
- Open: the local application database still needs the reviewed rollout (0054, then
  the recording command); the correlation and search groups do not check the changed
  topic's identity.

## 2026-10-24 Always-on correlation and maintenance (REV-39)

User decision: correlation rules and maintenance windows are always on, with no
capability gate; per-rule and per-window Enable/Disable stays. An unset capacity
budget is unlimited, and restore no longer turns these features off. See the
[design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md#rev-39--always-on-correlation-and-maintenance-2026-10-24).

- Migration 0053 deletes the `correlation` and `maintenance` gate rows and restarts
  rules saved blocked with `consumer_not_integrated` at a new evaluation epoch.
  Stop every writer before applying it.
- Domain `keep.shared.capacity` treats a missing or null budget as unlimited and
  rejects an invalid one with `capacity_profile_invalid`; correlation and
  maintenance budgets no longer need `qualified`.
- Removed: the maintenance activation command and runbook, the REV-30
  `scripts/local_correlation.py` preview and its profile flags, and the API's
  `processing_ready` field. New rules are created `healthy`.
- Maintenance always prepares its catalog. Alerts without a current checkpoint still
  fail reads with `maintenance_proof_unavailable`; the existing stack runs the
  maintenance warmup once per tenant
  ([upgrade steps](../docs/local-runtime.md#always-on-correlation-and-maintenance-rev-39)).
- Window deletion still needs the `recovery` and `human_auth` gates and the recovery
  evidence store.
- The local launcher always starts the correlation worker. Earlier load-test
  baselines ran with correlation and maintenance off.
- The CEL compile child is a plain subprocess importing only the compiler; the
  spawned child had re-imported each worker's entrypoint and exceeded the
  one-second deadline in the processor and correlation workers.

Executed 2026-10-25 on uncommitted `codex/always-on-correlation-maintenance`
working trees with editable siblings (Windows, Python 3.13.5, PostgreSQL 18.2 in a
disposable container for tests):

- Unit/integration: migrations 30 passed (including the 0053 upgrade test); domain
  unit 538 passed; API unit 167 passed (two modules not importable without
  `httptools`); correlation and processor unit passed; delivery 712 passed, 35
  skipped, 9 failed only on missing `httptools`/`poetry` in the delivery `.venv`
  (four further modules skipped for the same import); correlation/maintenance
  real-CEL subset rerun after the compiler change: 44 passed, 2 REV-34 skips.
  Frontend `tsc --noEmit` passed.
- Local stack: `keep_local` backed up to
  `.local/runtime/pre-always-on-20261025.dump`, Start applied 0051–0053, warmup
  completed 22/22 Global and 12/12 Local Demo alerts. Browser (real sign-in): feed
  and alert detail load; a maintenance window was created; a native v1 alert
  matching it arrived firing and suppressed with one maintenance cause; a new rule
  was created enabled and healthy and a matching v1 alert produced a correlation
  incident; Platform health lists no correlation/maintenance gates. Test rule and
  window were disabled and the incident resolved (run ledger
  `.local/verification/561756da-3cac-4b63-b5a4-2e695d197a2c`).
- Not verified: native v2 (S3), because the private ingestion listener needs
  `httptools`, missing from the delivery `.venv` before this change. No load,
  staging or production evidence is claimed.

## 2026-10-24 Context layer follow-ups

Navigation, guidance and test-documentation changes only; no product behavior
changed. Design CI now fails on a renamed or duplicated catalog section (design#10,
merged and pinned), and the context gate checks that design's heading parser
matches the resolver. Entrypoint checks ignore checkout line endings. Specs gain
Current scope notes under 59 superseded sections (design branch, not yet merged).
Agents are told to choose routes explicitly, and the 22 incident integration tests
cite their requirement IDs and sections.

A paired planning-only evaluation scored 28.5/29 with the layer and 27/29 without,
using about 6% more tokens with it; one run per cell does not establish an effect.
Documentation, context and focused unit checks passed. Six existing unit tests
failed locally on missing `httptools`/`poetry` modules, and the tagged integration
suites were collected but not run. See [executed evidence](../qualification/context-layer-followups-2026-10-24.md).

## 2026-10-24 Incident inactivity/retention labels removed

Incident creation help and detail no longer promise automatic inactivity
resolution or retention removal, which REV-34 defers. Last activity remains;
recorded inactivity resolutions in history still describe those past events.
The client guide no longer says some screens show those deadlines. API,
contracts and generated client are unchanged.

TypeScript, changed-file formatting and 45 affected synthetic Chrome checks passed
on frontend 42e91ce; desktop and phone renders were inspected against a synthetic
API fixture. S1–S4 were not run: PowerShell 7 is not installed and Docker was not
running. See [executed evidence](../qualification/incident-deadline-labels-2026-10-24.md).

## 2026-10-22 Integration test hygiene

Test-only and tooling changes; no product code changed. Search tests bind
Elasticsearch before the API starts; the ingest-route, REV-27/REV-34 and
Kafka-first-outbox tests match current behaviour; broker tests restore
`kafka_pipeline_control`; the correlation-cleanup tests no longer need a draft
fixture; the BrowserReal seed uses the Kafka-first source step;
`workspace.py install` restores pip and installs requirements siblings added since
the repin. The [runbook](../docs/runbooks/development.md#verification-commands)
lists every test binding.

Executed on delivery 82c6c72 and frontend bba55ef (pinned siblings, fresh private
PostgreSQL 18.2, Elasticsearch 9.0.0 and Kafka 4.0.0): delivery integration 436
passed, 13 skipped (Kong opt-in and REV-34 deferred-scheduler prototypes), 2 failed
on the native-CEL compile deadline and passed when rerun alone; delivery unit 293
passed, 3 skipped; BrowserReal 1 passed. Not executed: S1–S4, the Kong cases.

## 2026-10-19 Pipeline round-trip reduction

A throughput/latency review led to these changes in domain 6d4cfa6, processor
f483832 and migrations c5f3e9c, pinned by api, correlation, indexer and ingestion:

- Tenant-scoped and opted-in READ COMMITTED units take the restore guard inside
  their own transaction, so they no longer open two extra transactions per unit.
- Each Kafka source alert takes the tenant coordinator once; its
  `tenant_work_state` statements drop from 9 to 3; new alerts are inserted once and
  `publish()` is pipelined.
- Maintenance/correlation preparation reads gates (removed by REV-39), catalog and checkpoints in one
  snapshot (4 → 2 transactions per alert), loads rule conditions in one query and
  reuses warmed CEL programs.
- The source processor publishes one Kafka transaction per partition batch. A
  receipt up to 1 s ahead of the tenant clock is waited out without a fault (two
  assistant-selected design-register entries).
- Migration 0051 indexes unconfirmed source results for assignment catch-up. It
  blocks writes to that table while building, so it runs in the stopped-writer
  window.

Executed on the final code: per-repository unit suites (domain 463 with native CEL,
processor 26, api 139, indexer 65, ingestion 5, contracts 16, migrations 26 with
PostgreSQL, delivery 222). The delivery integration suite ran against local
PostgreSQL 18.2, Kafka 4.0 and Elasticsearch 9.0. Its remaining failures also fail
on unmodified HEAD code, come from tests sharing one database (they pass on a fresh
one), or need the absent `.local/0032_correlation_retention.sql.draft` fixture. The
5 delivery unit failures need Poetry inside delivery's venv.

Not executed: the S1–S4 smoke on the full stack (PowerShell 7 was unavailable, and
the owner chose to skip it), before/after load measurement, a restore drill, and
real-broker rebalances under load. PRs were opened 2026-10-19 for merge by the
owner. Deployment is not recorded here.

## 2026-10-11 Alerts page renamed Feed

The frontend sidebar, page title and breadcrumbs now use Feed. Alert details have
one Feed return breadcrumb, while saved-preset context remains. Existing resource
URLs and API contracts are unchanged; design and verification guidance reflect
the user correction.

Five targeted synthetic Chrome checks, TypeScript, changed-file formatting and
the isolated production build passed. Desktop and narrow renders were inspected.
See [executed evidence](../qualification/feed-rename-2026-10-11/README.md).
No dependency, migration or deployment changed.

## 2026-10-09 dashboard Count provenance removal

Removed the Count provenance button, details panel and reserved action row from
ordinary, narrow and fullscreen dashboard views. Count context/revision checks,
automatic/manual refresh, accessible status and visible stale/error feedback remain.
This supersedes the provenance presentation in the earlier text-cleanup entry.

Forty-seven affected synthetic Chrome checks, TypeScript, changed-file formatting
and the isolated production build passed. Desktop, 800px and 390px renders were
inspected; local API/UI checks returned HTTP 200. See
[current evidence](../qualification/dashboard-provenance-removal-2026-10-09/README.md).
No backend contract, dependency or migration changed.

## 2026-10-09 dashboard helper/status text cleanup

Removed the requested visible draft reminder, panel-opening hint, drag/resize help
and tenant/live/capture/revision line. Accessible help and hidden count status
remain; metadata stays available through Count provenance. Save/Discard, live
refresh, errors and stable panel positions continue.

Forty-seven affected synthetic Chrome checks, TypeScript, changed-file formatting
and the isolated production build passed. Desktop/narrow screenshots were inspected.
See [current evidence](../qualification/dashboard-text-cleanup-2026-10-09/README.md).
No API contract, dependency or migration changed.

## 2026-10-09 dashboard toolbar correction

Discard changes replaces Pause updates in the dashboard toolbar, with existing
dirty/locked guards and confirmation. Duplicate discard entries and Preview draft
counts were removed, including preview requests/state. Fullscreen has no pause
control; automatic and manual count refresh remain. Backend contracts are unchanged.

The affected synthetic Chrome suites passed 57 checks, followed by three targeted
new/history draft checks after hiding the empty actions menu. TypeScript, changed-file
formatting and the isolated production build passed. Desktop/narrow renders were
inspected; API/UI health returned HTTP 200. See
[toolbar evidence](../qualification/dashboard-toolbar-2026-10-09/README.md).

## 2026-10-08 fluid dashboard motion and upward compaction

Panels now follow drag/resize pointer movement in pixels, with a compacted drop
placeholder and smooth settling. Vertical gaps close after movement, resizing,
creation, deletion and reordering. Older sparse layouts display compacted for
editors, viewers and fullscreen; opening remains clean, while the next explicit
changed Save persists compacted coordinates. This supersedes preserving empty
vertical gaps in the earlier layout entry below.

The final synthetic Chrome suite passed 57 affected tests. TypeScript, changed-file
formatting, generated contract drift and isolated production build passed; final
browser/type/build receipts have matching frontend content. Screenshots at desktop,
800 and 390 pixels were inspected. Full repository formatting still reports 62
files outside this task. API/UI health checks returned HTTP 200. See
[executed checks and rendered evidence](../qualification/dashboard-fluid-2026-10-08/README.md).
No API contract, dependency, migration or production rollout changed.

## 2026-10-08 inline dashboard editing correction

The regular dashboard now provides name-click editing with a pen icon, a single
panel Create/Edit dialog, panel options including Delete, and direct dragging and
resizing. Save enables only for changed complete drafts and disables after Save or
reverting all changes. Cancel preserves the existing dashboard draft. New and
retained-history drafts use the same composer.

The final synthetic Chrome suite passed 46 affected tests, with type, changed-file
formatting, isolated production build and contract generation/drift checks passing.
Final design/delivery document checks passed. Full repository formatting
still reports 62 files outside this task. Production build and final document checks
are recorded in [current evidence](../qualification/dashboard-inline-2026-10-08/README.md).
No backend contract, dependency, migration or production deployment changed.


## 2026-10-08 dashboard panel dragging and resizing

The frontend dashboard editor supports drag grips, corner resize handles,
grid snapping and valid downward displacement, with keyboard controls and explicit
Save. Metadata edits preserve manually arranged positions. The existing API
layout/revision contracts remain in use; no migration or package change is needed.
Thirty-three synthetic browser checks, types, changed-file formatting and an
isolated production build passed. Repository-wide formatting still reports
66 unchanged baseline files. See [executed scope and screenshots](../qualification/dashboard-layout-2026-10-08/README.md).
Real-database persistence and production deployment were not requalified by this work.

## 2026-10-04 local startup repair

The independent-repository development stack now starts successfully with its
preserved credentials and data. The offline Kafka cutover completed after a
backup and verified legacy drain. The public Ingestion API is launched separately
from the Product API. An operator rotation proof bug was corrected and the local
demo operation completed normally. Fresh ES compatibility checks, the real
browser workflow, 17 v2 gateway checks and a three-alert v2 tenant-isolation
check passed. See [revisions, commands and limitations](../qualification/local-startup-2026-10-04.md).
This establishes local core execution only; refreshed automatic correlation,
maintenance, protected recovery and production qualification remain outstanding.
(REV-39 later made correlation and maintenance always on.)

## 2026-10-01 repository CI audit

Reviewed all twelve organization repositories, including the retained monorepo.
The design checker now accepts REV-38 and its repair branch passes GitHub Actions.
The legacy monorepo workflow was disabled at the user's request. Contracts and
the Alembic migrations branch already passed their hosted checks.

Configured the approved read-only `APPCHI_REPOSITORIES_TOKEN` as a repository secret
in all eight private-dependency consumers. Frontend also required disabling
checkout credential persistence so npm uses the private contracts credential.
All eleven active repositories now have successful hosted runs at the recorded
revisions, including frontend's full build. Delivery main and its Alembic branch
also passed. Frontend/design fixes remain on their published repair branches.

Separate locked local environments passed 545 Python tests, with 65 delivery tests
skipped; lint, wheels, contracts, boundaries and documentation checks passed.
The credential expires 2026-12-30 and must be rotated in all eight consumers.
See [per-repository hosted evidence and changes](../qualification/ci-repair-2026-10-01.md).

## 2026-10-01 Alembic migration runner (REV-38)

`keep-migrations` now executes its unchanged 44 SQL files through one Alembic
revision chain. Verified legacy adoption preserves checksum history/timestamps,
uses the original transaction/advisory lock, and rejects inconsistent histories.
Both migration ledgers deny API/worker access. Existing deployment entrypoints
remain; four delivery test fixtures now use the packaged migration directory.

Local verification passed 21 migration tests, 27 affected application SQL tests,
wheel execution outside the checkout, lint/build and a separate locked delivery
installation. The first consumer run's native-CEL availability failure and the
successful isolated rerun are recorded in [conversion evidence](../qualification/alembic-migrations.md).
Dependency/manifest pins identify the new migration and design commits. Publication,
image build and rollout remain separate; no existing application database was migrated.

## 2026-10-01 independent repositories (REV-37)

The application, packages, migrations, design and delivery tooling are split into
eleven independent repositories. See [split verification](../docs/repository-split-verification.md)
for executed evidence, the load-sensitive CEL rerun and remaining CI credential
setup. Production qualification remains unperformed.

## 2026-09-30 Product API live publishing (REV-36)

The Product API now owns background live hint publishing alongside its existing
Redis subscriber and SSE delivery. The separate live CLI role is rejected and
launchers/deployment guidance exclude it. Migration 0047 adds only minimal hint
outbox SELECT/DELETE policies for the API role; domain RLS remains unchanged.
Bounded publication runs outside the HTTP event loop and drains before pool
shutdown. Tests and remaining rollout qualification are recorded in
[worker-scope evidence](../docs/worker-scope-implementation.md). The running stack
was not restarted or migrated for this change.

## 2026-09-30 directory worker deferral (REV-35)

Automatic directory synchronization is nice-to-have. Continuous company/local
directory startup is rejected; local launchers start API/UI with a one-off trusted
identity bootstrap and provide an explicit Refresh action. The worker deployment
guidance, identity/access design and decision records now defer the automatic
five-minute LDAP-change propagation gate. Identity evidence, OIDC, current grants,
known revocations and session/restore safeguards remain in force. Executed checks
and limitations are recorded in [worker-scope evidence](../docs/worker-scope-implementation.md).
The running stack was not restarted and no company service was changed.

## 2026-09-30 worker scope correction

User-requested worker deferrals and synchronous operator provisioning are tracked
in [the implementation record](../docs/worker-scope-implementation.md), with the
normative correction in [worker scope](https://github.com/keep-alert-operations/keep-design/blob/main/specs/spec-worker-scope.md). Earlier Kafka-first
qualification remains historical evidence, not verification of this later change.
No shared service or running local application rollout was performed for this change.


### Kafka-first alert redesign â€” 2026-09-30

REV-33 implements stateless Kafka admission, per-receipt UUID/time preservation,
transactional changed-event/offset publication after PostgreSQL application,
Kafka-triggered correlation, inline maintenance effects, manual resolve invalidation,
versioned search reconciliation, packaged Kong policy enforcement and fenced offline
cutover. Forward migrations and generated HTTP/event/frontend contracts accompany
the code. All eight previously open technical decisions are explicitly labelled
assistant-selected in [the normative pipeline](https://github.com/keep-alert-operations/keep-design/blob/main/specs/spec-kafka-alert-pipeline.md).

Executed evidence includes **530 backend unit passes (65 optional-service skips)**,
7 real Kafka/PG/ES protocol checks, 3 cutover checks, 8 search/rebuild checks,
69 operator/Kong checks, 57 recovery checks and 7 Chrome CEL checks. Maintenance
and API regression reports, later focused checks, actual failures/reruns and static
verification are listed in the [implementation record](../docs/kafka-first-implementation.md).
These suites overlap and are not a single aggregate test count.

Production qualification remains unperformed. Protected rollback reconstruction
was already incomplete and remains fenced, now explicitly requiring independent
Kafka delivery/retired-key evidence. Maintenance retention holds remain conservative
until replay boundaries are verified. Capacity, multi-node gateway propagation,
production clock/ACL/service bindings and the full fault matrix still need evidence.
The existing local application database was **not automatically cut over**; its
launcher requires the [offline cutover and renewed local evidence](../docs/runbooks/kafka-first.md).
Earlier dated runtime entries below describe their historical pipeline and must
not be read as current Kafka-first startup evidence. No production or shared company
service was changed.

### Quick sorting in alert and preset results â€” 2026-09-28

REV-32 adds a transient ascending/descending/regular-order cycle to server-sortable column headings in All alerts and saved preset results. The preset override sends a read-only candidate preview with one sort field and returns to the saved definition on the third click; neither path saves a preset. Sort changes restart pagination and clear selection. Derived and composite headings without a supported server sort remain static.

Frontend TypeScript and changed-file formatting passed. **13 focused Chrome browser checks passed** across preset columns and alert redesign, including request-cycle and cursor-reset regressions with controlled API responses. This is frontend verification; production qualification remains unperformed.

### Local correlation preview â€” 2026-09-27

**Superseded by REV-39 (2026-10-24):** the preview, its activation and profile were removed; correlation and maintenance are always on. The record below is history.

The user asked to make correlation rule creation work in the isolated local stack. Assistant-selected REV-30 adds a finite, explicitly unqualified development preview profile. The API and correlation worker accept it only in `development`; source/evidence/epoch bindings and an audited local activation protect startup. The current local profile limits each tenant to two enabled rules, ten live groups per rule, 50 evidence rows per rule and 100 per tenant, plus finite CEL and digest ceilings. Maintenance remains gated and activation refuses any retained maintenance window or effect.

The focused disposable-PostgreSQL run passed **31 checks** covering configuration and automatic runtime, including a rule created and processed with the local-preview opt-in. Its JUnit report and scope/limit record are in `.local/runtime/correlation-preview-tests.xml` and `.local/runtime/correlation-preview-evidence.json`. Ruff and PowerShell parsing passed. The actual local database gate was activated with an audit entry; the API `/readyz` returned 200 and the source and correlation workers reported ready. No rule was created in the user's existing tenants during setup. The `indexer-hints` and `correlation-hints` Kafka consumers remain degraded on a quarantined historical `changed` offset whose authoritative outbox proof is missing; the PostgreSQL scan workers remain ready, and the local launcher reports these optional hints separately.

This preview is not DEL-03 capacity qualification: the 250/s 24-hour run, 500/s recovery, combined maintenance replay, supplied production allocation and service-failure evidence remain unperformed. Production/staging still reject the unqualified preview profile.

### Bare CEL field identifiers â€” 2026-09-27

CEL accepts allow-listed fields as bare identifiers such as `application` and `has(application)`. Assistant-selected compatibility keeps `alert.application` accepted for saved source; new editor suggestions, field chips, string-method signatures, `has()` completion, quick views and examples use bare names. Unknown identifiers and context-disallowed fields remain rejected. The change is additive within `keep-cel-v1`; saved source is not rewritten and no data/index migration is needed (REV-29).

Frontend TypeScript checking, scoped Python lint and Markdown link/fence plus REV-number checks passed. Runtime test suites were not run for this request.

### Current alert JSON viewer â€” 2026-09-27

Added **View alert** to alert detail. It opens a native modal with the already loaded alert detail response in formatted, scrollable JSON. Readers can inspect it without editing permissions. Close, Escape and backdrop dismissal use native dialog behavior; showing JSON performs no fetch or state change. Updated alert/system/UI design, verification plan, decision history/register (REV-28). Scoped TypeScript checking passed; visual/browser runtime checks have not been run for this addition.

Implementation authorized 2026-09-22. **The entire initial release is not complete.** Local core workflows run and tests have executed; integration qualification and production readiness are separate. The user will deploy nonproduction in a private network unavailable to this agent. Missing code is distinguished below from unavailable environment evidence.

### Assignment-based alert status â€” 2026-09-27

Implemented REV-27 across alert detail, feeds/presets, bulk actions, incident links and maintenance summaries. One detail Assign menu offers self, eligible other users and unassignment. Current Status is Firing when unassigned and firing, Acknowledged when assigned and firing, and Resolved whenever resolved. Separate acknowledgement commands/fields are retired from current presentation. New occurrences clear assignment; resolution preserves it. Current command/replay presentation applies eligibility masking without rewriting receipts.

The API exposes virtual `display_status`; feed CEL lowers it to the existing lifecycle/assignee index fields. Legacy snapshots, history, physical fields and saved CEL/sort meanings remain compatible. New preset defaults and current legacy-column adaptation use a single Status column. No schema migration or index rebuild is required. Updated authoritative specifications, UI mapping, verification plan, decision history/register and generated OpenAPI/TypeScript contracts. See [verification evidence](../qualification/alert-ownership-2026-09-27/README.md).

Executed checks: TypeScript and scoped Python lint passed; 12 design documents passed 82 local-link checks, fence checks and sequential REV-01â€“REV-27 checks. The initial focused backend run had **114 passed, 4 failed** in 66.89 seconds: four existing CEL expression cases exceeded the configured one-second compiler deadline. All 11 new ownership cases passed in that run. Later response eligibility masking and updated browser/integration cases received static review; they were not rerun as runtime tests. A final read-only review reported no remaining findings. The recorded local API was restarted and `/livez` succeeded; the running frontend uses development reload. Browser, real PostgreSQL/Elasticsearch end-to-end and production qualification are not established by this change.

### Return to a saved preset from alert detail â€” 2026-09-27

Saved preset results now record their alert-list context before opening a row. The alert detail shows a Presets breadcrumb and Back to preset action, while Previous/Next follows the visible result page (REV-25). No runtime tests or production qualification were performed for this correction.

### Clickable preset list rows â€” 2026-09-27

The existing primary link on each preset row now covers the full row. Edit, History and the actions menu retain independent controls (REV-26). No runtime tests were performed for this correction.

### Unified local dependency Compose stack â€” 2026-09-27

Consolidated PostgreSQL 18.2, Elasticsearch 9.0.0, Redis 7.4.2, Kafka 4.0.0, Keycloak 26.7.4, Kong 3.9.1, Kong's PostgreSQL 16 database and Grafana 11.6.0 under [`deploy/local/compose.yaml`](../deploy/local/compose.yaml). The Python API, Next.js UI and workers remain editable host processes started by the local launcher. All container ports bind to loopback.

The existing Keep database was exported locally and restored into the Compose PostgreSQL volume; 24 documents were copied from the prior local Elasticsearch projection. The previous native database and Elasticsearch data files remain available as rollback copies. All eight long-running Compose services report healthy and the Kong migration job completed. The API `/livez` returned HTTP 200; an unauthenticated session check returned its expected HTTP 401 instead of `database_unavailable`, all nine workers completed healthy turns, and the existing 16 local v2 gateway checks passed. The Keep login page is at https://localhost:3443. This local stack does not qualify production or the initial release.

### Local authenticated v2 ingress â€” 2026-09-24

User-authorized local v2 setup now runs dedicated Kong 3.9.1/Grafana 11.6.0 containers and the existing pinned mTLS ingestion/provisioning paths. The local launcher creates `Local Demo Sender` through authenticated operator APIs, verifies the remote resources and serving-member identity, and bootstraps only the initial development gate. Production/shared databases and restore fences are rejected. The [local v2 guide](../docs/local-v2.md) records commands and bindings (REV-22).

Executed: **17 focused tests passed** (15 local bootstrap/proof tests and two real TLS transport tests; two existing dependency deprecation warnings), with JUnit at `qualification/pytest-local-v2.xml`. Ruff passed. **16 live gateway checks passed** after restart, covering missing/invalid/duplicate keys, query/body credentials, forged identity, public listener rejection, client-certificate enforcement, worker-only proof and Grafana Bearer conversion. Initial activation also verified that a prepared key remained rejected until normal saga completion.

Five synthetic native v2 alerts reached Local Demo. The final three-item batch was checked through authenticated receipt polling, authoritative detail and Elasticsearch-backed feed APIs; repeated submission returned the same receipt, and Global detail access returned 404. An earlier third sample was correctly rejected for an unsupported severity before the sample was fixed. Repeated Start and restart preserved the operator/key and remote volumes. Nonsecret live results are under `.local/operators`; no company service was contacted. This does not qualify production, fleet propagation, capacity, recovery or scheduled Grafana notification delivery.

### Stable dashboard refresh â€” 2026-09-24

Reproduced the user's incoming-alert layout jump: the tenant search-lag banner moved panels down 49 pixels before the count batch could add another warning. Routine search/count/suppression progress now uses existing status areas, and an in-flight count request no longer gives every retained panel a stale pattern (REV-21). The narrow status layout keeps the label readable. Actual search failures and blocked source processing retain explicit errors.

**28 Chrome browser checks passed in 40.2 seconds**, covering dashboard counts, live recovery, loading states and themes with controlled API responses. The new regression failed before the fix and now checks unchanged panel bounds through held refreshes, indexing lag, suppression progress and recovery in desktop, narrow and fullscreen views. TypeScript and changed-file formatting passed.

### Clickable alert rows â€” 2026-09-24

Expanded existing alert links across their rows in feeds, preset results/previews, incident linked alerts and maintenance summaries. Selection, row actions and incident links remain independently clickable; keyboard focus outlines the row.

TypeScript and changed-file formatting passed. **22 existing Chrome browser checks passed in 43.6 seconds** across redesign, preset columns, navigation, incident filters and maintenance editing with controlled API responses. A direct browser interaction check also verified non-link cells and row padding, selection, middle-click opening a new tab, keyboard Enter, incident-link navigation and preset rows both with and without a Message column. The default bundled Chromium run could not launch; the successful run used installed Chrome.

### User-selectable dark mode â€” 2026-09-24

Added a Light/Dark switch to the account menu and Keep sign-in screen (REV-20).
The reference light palette remains the first-use default even when the OS prefers
dark. An explicit choice is stored locally and applied before page content paints,
including on navigation, reload and signed-out Keep pages. Every reference CSS
color now has a dark counterpart across the shared shell and feature styles;
the preference stores no tenant or identity data. External Keycloak pages retain
their separate appearance.

TypeScript and the optimized production build passed. **6 focused Chrome browser
checks passed** against controlled API responses: 2 theme checks cover both
switch directions, signed-out use, colors, navigation and reload; 4 existing
navigation checks cover session preservation, tenant isolation, expiry and
expired-sign-in recovery. This is frontend verification, not production
qualification or an accessibility audit.

### Persistent workspace during navigation â€” 2026-09-24

Moved the session-owning workspace from the dynamic catch-all page to the shared
operational route-group layout (REV-19). Internal navigation now preserves that
mounted workspace instead of flashing the initial session-check screen. Tenant
content still resets on tenant changes; session checks, expiry and sign-out keep
their existing implementation. The public expired-sign-in page stays outside
the operational layout.

Both navigation/session-retention regressions failed before the correction.
**All 4 focused browser checks passed** afterward, covering the main pages,
administration tabs, Home, Back/Forward, tenant-content isolation during loading,
periodic session expiry and independent expired-sign-in recovery. Route type
generation, TypeScript and changed-file formatting passed.

A broader 52-case browser run did not complete: the reused test server stalled
with page-load timeouts. It was stopped after verifying its workspace command
and port 3100; a clean retry reported slow filesystem access and stalled during
startup, so that optional run was interrupted. Those broader checks are not
reported as passing for this change. The app service on port 3443 was left running.

### Stable loading and refresh states â€” 2026-09-24

Fixed confirmed empty states being replaced by loading text during background
refreshes on the seven main lists, saved preset results, and related notes/history
views. The maintenance timeline retains its completed empty message. Routine
Alerts refreshes no longer insert an unavailable warning above the table; actual
failures still show it. Saved preset empty results retain their completed query
identity, so changed filters cannot reuse the old empty-state claim (REV-18).

All seven list regressions failed before the correction. **48 browser checks
passed in 1.7 minutes**, including the loading-state suite, notes, history, audit,
incident filters and redesign checks. After adding saved-preset query identity,
**25 final browser checks passed in 44.8 seconds**: all 11 loading-state cases,
6 preset-column cases and 8 configuration/history cases. These overlapping runs
use controlled API responses and the actual frontend. They cover initial loading,
same-query empty-state positions, empty-to-populated updates, changed filters,
failed initial/refresh requests, retained rows and access-loss behavior.
TypeScript and changed-file Prettier checks passed. No service restart or data
migration is needed for this frontend correction.

### Preset columns on creation â€” 2026-09-24

Fixed a renderer shortcut that replaced a preset's initial configured columns
with composite Alert/Ownership cells. Explicit preset and editor column lists
now render each field in order, including the default selection. New forms use
the default order specified in preset section 3; existing saved orders are preserved.
This supersedes the default-preset grouping adaptation recorded in REV-14.

The creation regression failed before the fix. **6 focused browser tests passed
in 18.0 seconds**, covering initial/customized creation, reload, editor preview,
original saved defaults, sorting, draft changes and navigation/suppression with
Message hidden. These tests use controlled API responses. TypeScript and changed-file
Prettier checks passed. No backend or stored preset migration was needed.

### Username/password sign-in â€” 2026-09-24

At the user's request, Keep login now requires only username and password.
The running isolated Keycloak application flow and enrollment settings were
updated, and the API was restarted with protected `pwd` authentication evidence.
Existing accounts, passwords and groups were preserved. Fresh setup and the
saved import use the same policy; the separate Keycloak console retains MFA.
The current [identity contract](https://github.com/keep-alert-operations/keep-design/blob/main/specs/spec-identity-configuration.md) supersedes the
historical application TOTP behavior recorded in the September 23 results below.

Executed evidence: **5 real browser tests passed in 40.6 seconds**, covering all
three password-only account logins, tenant group roles, live membership changes
and signed provider logout. **29 OIDC unit tests passed** ([report](../qualification/pytest-password-login.xml))
and **2 local setup tests passed** ([report](../qualification/pytest-password-setup.xml)),
covering protected password claims, rejection of invalid claims, retained
configurable stronger policies, fresh realm setup and credential preservation.
Changed Python passed Ruff; TypeScript and changed browser-test formatting passed.
Company-service qualification and production deployment remain unperformed.

Sign-in recovery follow-up: a fresh local username/password sign-in succeeded
after the reported expired/consumed callback. HTML browser callbacks with an
expired, consumed or missing transaction now redirect to a public recovery page
with an explicit fresh sign-in link. The old code cannot create a session; JSON
clients retain 401. Stale authenticator-code text was removed from the login shell.
**11 real PostgreSQL session tests passed in 12.59 seconds** ([report](../qualification/pytest-login-recovery.xml)),
including a regression that failed before the fix. Ruff, TypeScript and changed-file
Prettier checks passed. The local API was restarted with the fix; the actual browser
reached the recovery page and completed a new username/password login from it.

### Running local core stack â€” 2026-09-23

Follow-up access fix: the interactive browser initially rejected the generated
certificate with `ERR_CERT_AUTHORITY_INVALID`. After explicit user approval,
the exact development certificate was added to Windows `CurrentUser\Root`.
Both services passed normal Windows HTTPS validation, and the Codex browser
displayed Keep and Keycloak sign-in without an exception. This later approval
supersedes the earlier observation below that Windows trust was unchanged.
The launcher itself still does not modify OS trust.

At the user's request, the core services are running at **https://localhost:3443**:
real Keycloak, HTTPS Next.js, FastAPI, PostgreSQL 18.2, Elasticsearch 9.0.0,
Kafka 4.0.0 and Redis 7.4.2, with the directory worker and nine processing/hint
workers. The [local runtime guide](../docs/local-runtime.md) gives credentials,
start/stop/status commands, ports and prerequisites. This uses the existing
workspace installations/data; it is not a verified fresh-machine installer.

Executed evidence:

- **1 real browser acceptance test passed (19.5 seconds)** through password/TOTP,
  native v1 admission, source processing, real Elasticsearch search, connected
  live events, acknowledgement, notes and updated search. Safe identifiers are
  in `.local/runtime/browser-evidence.json`; synthetic alerts remain in Global.
- **2 actual Elasticsearch search/count compatibility tests passed (15.73
  seconds)**: [report](../qualification/pytest-local-runtime-es.xml).
- **24 focused backend tests passed (13.52 seconds)**, including restricted-role
  PostgreSQL search bootstrap and restore-fence preservation:
  [report](../qualification/pytest-local-runtime.xml).
- Repeated startup and all nine worker readiness checks passed. Changed Python
  passed Ruff; frontend TypeScript and the new browser test's formatting passed.

The live browser check exposed buffering by development proxy compression;
SSE responses now retain `Cache-Control: private, no-store, no-transform` through
the API middleware. The browser test verifies connection before continuing.
Windows probe reader locks no longer terminate durable workers, and launcher
health checks identify the Python child behind the Windows virtualenv launcher.
An initial duplicate test-module filename was corrected before the passing
combined backend run.

Assistant-selected local setup choices: reuse the existing isolated stores,
run Kafka/Redis in a separate Compose project, use loopback Kafka port 19092
because the original port is reserved, and activate only the initial search
gate after successful real compatibility evidence and strict local binding
checks. No production contracts or required capacity profiles were relaxed.
Maintenance, automatic correlation, v2/Kong/Grafana and protected
retention/recovery remain gated. The full suites, cold start after reboot,
OpenShift and private company-service qualification were not run in this increment.

### Local identity delivery â€” 2026-09-23

The user requested local Keycloak with custom users/groups instead of external
LDAP. This development exception is implemented in the
[local identity guide](https://github.com/keep-alert-operations/keep-delivery/blob/30b56ee558637a891a0f759ebcf724754d642f0e/docs/local-keycloak.md). Docker 29.5.2 now runs isolated
Keycloak 26.7.4; its image is digest-pinned in the dedicated Compose file. A
native-user/group reader publishes through the existing guarded directory path
every 60 seconds. Three real password/TOTP accounts, separate API/worker database
logins, HTTPS startup/stop/status commands, persistent local credentials and a
`Local Demo` tenant are available. Production LDAP behavior remains unchanged.

Executed against the actual Keycloak, Next.js, FastAPI and PostgreSQL services:
**5 browser acceptance tests passed (59.8 seconds)**: three human sign-ins,
group-based admin/edit/view roles, live group removal/restoration and signed
provider logout through the container-to-host HTTPS callback. TOTP replay
protection remains enabled; tests wait for fresh codes. Backend and Keycloak
verify the explicitly supplied certificate. Browser tests use a test-only TLS
exception; Windows trust was not changed and interactive browsers may warn.

This supplies working local identity, not whole-application completion or
company-service qualification. Existing recovery, visibility, CEL timing and
other release limitations below remain open.

Focused backend verification: **22 passed (29.17 seconds)**, covering the new
adapter and real PostgreSQL publication; evidence is
[pytest-local-keycloak.xml](../qualification/pytest-local-keycloak.xml). Four
dependency deprecations and one pytest cache-permission warning were reported.
Changed Python files passed Ruff, and frontend TypeScript/Prettier checks passed.
The full application suites were not rerun for this identity-only increment.

## Dependency-ordered milestones

| Order | Acceptance criterion | Current status |
|---|---|---|
| 1 | Locked clean installs, startup, migrations, strict contracts, generated client and CI | Partial: local installs/build/migrations work; complete response/event contracts and release gates remain |
| 2 | Identity, tenancy, durable v1/v2 admission and operator credential isolation | Partial: SQL/API and executable remote adapter tests pass; actual SSO/Kong qualification pending |
| 3 | Alert lifecycle/history, native CEL and real ES parity, operational UI | Partial: real PG-to-ES-to-API flow passed; UX/observation completeness pending |
| 4 | Connected maintenance, incidents, correlation and protected recovery | Partial: automatic correlation, maintenance replay, protected alert/incident retirement and search rebuild tested; ordinary command/configuration cleanup implemented; rollback reconstruction remains |
| 5 | Complete operators, shared presets/dashboards and live/admin workflows | Partial: connected remote executor, definitions/history/counts/preview, audit and CEL editors implemented; complete UI/remote qualification ongoing |
| 6 | Full verification, measured profiles, release and support handoff | Local correctness evidence exists; external compatibility, security/load/recovery/rollout gates remain open |

## All 55 original issue IDs

Every row is **partial**; listed tests do not establish acceptance of the whole issue. Authoritative descriptions remain in [design register](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md). Test evidence is in [backend tests](../tests) and [browser tests](https://github.com/keep-alert-operations/keep-frontend).

| ID | Implemented entry point | Evidence and remaining acceptance |
|---|---|---|
| A1 | [Tenant create/rename and fixed Global](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/tenant_routes.py) | Restricted API-role tenant creation/replay passed; global administration create UI and browser checks added |
| A2 | [OIDC, LDAP nested graph and publication](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/identity) | Adapter/session and real PG checks; actual local Keycloak native-user MFA/group/logout acceptance passed; company LDAP/Keycloak qualification pending |
| A3 | [Trusted evidence and session guards](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/identity) | Outage/negative evidence tests; real five-minute propagation and restore pending |
| A4 | [Grants and assignee authorization](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/access.py) | PG role/continuity and assignment cleanup checks; actual directory propagation qualification pending |
| A5 | [Tenant isolation, CSRF and audit APIs](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/tenant_routes.py) | Isolation/admin-read and protected audit cleanup checks; wider privilege review pending |
| L1 | [Strict native validation and raw bytes](https://github.com/keep-alert-operations/keep-ingestion/tree/main/src/keep/ingestion) | Native/HTTP validation tests pass |
| L2 | [Immutable identity and occurrences](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/alerts/lifecycle.py) | Real PG duplicate/conflict and lifecycle tests |
| L3 | [Durable admission, retry and capacity](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/ingestion/service.py) | Real PG concurrent caps/replay; complete transport/temporal qualification pending |
| L4 | [Manual revisions, no-ops and pending guards](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/alerts/routes.py) | Commands/bulk and maintenance-enabled command tests |
| L5 | [History, raw source and notes](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/alerts/history.py) | PG history tests; full render/read-your-writes protocols pending |
| L6 | [Inactivity and protected alert retirement](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/inactivity.py) | Expiry/intent/final/cancel and physical cleanup tests; rollback reconstruction remains |
| O1 | [Pinned mTLS and Grafana admission](https://github.com/keep-alert-operations/keep-ingestion/tree/main/src/keep/ingestion) | Real TLS tests; Grafana provenance/partial batches/retry tests; installed Kong pending |
| O2 | [Operator SQL/API and durable jobs](https://github.com/keep-alert-operations/keep-api/tree/main/src/keep/operators) | Ten PG workflow tests; executable bound executor and HTTP/PG ledger tests; installed-service qualification pending |
| O3 | [Prepared/current/retiring keys and erasure](https://github.com/keep-alert-operations/keep-api/tree/main/src/keep/operators) | PG copy/rotate/revoke/generation tests; independent revocation restore fences incomplete |
| O4 | [Routing labels and remote capability/CAS adapter](https://github.com/keep-alert-operations/keep-api/tree/main/src/keep/operators) | Controlled remote facts only; executable controlled-writer profile connected; installed Kong/Grafana qualification pending |
| Q1 | [Checked native CEL and ES translator](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/cel) | 63 CEL checks and actual ES parity; measured cost budgets pending |
| Q2 | [Typed field/predicate profile](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/cel) | Null/presence/string/time and catalog/editor/span checks; upgrade/capacity qualification pending |
| Q3 | [Suppression and exact count batches](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/configuration/count_routes.py) | Shared-PIT counts/preview and incident authoritative derived counts connected; private combined-load qualification pending |
| Q4 | [PIT pagination, sort and captured clock](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/search/reader.py) | Real ES/API tests; all browser query workflows pending |
| C1 | [Condition evidence and persisted rules](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/correlation) | Native core, PG configuration and automatic SQL runtime tests; qualified capacity missing |
| C2 | [Expiry, repeats and resets](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/correlation/evidence.py) | Durable historical replay and delayed maintenance qualifier tests; rollback restore still missing |
| C3 | [Eligibility, ownership and grouping](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/correlation) | Cross-resource runtime, concurrent consumer and context-boundary tests; private qualification pending |
| C4 | [Rule validation, diagnostics and budgets](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/correlation/routes.py) | PG/native validation and tests; full editor/capacity qualification pending |
| C5 | [Deterministic complete winner selection](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/correlation/evidence.py) | 150-alert pure core and 102-alert atomic PG attachment tests passed; sustained workload qualification missing |
| C6 | [Rule CRUD, epochs and histories](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/correlation/routes.py) | Revision/group reset and protected deletion/physical cleanup tested; exact retained-name discovery and no-revival holds tested; private qualification pending |
| C7 | [Incident and alert boundaries](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/incidents/routes.py) | Manual PG races and automatic context hooks, including deleted-origin resolve/reopen; restore qualification pending |
| C8 | [Durable journal and correlation state](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/correlation) | Automatic processing, exact replay and concurrent consumer tests; generalized recovery pending |
| M1 | [Maintenance SQL configuration and source bridge](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/maintenance) | Real source/manual and input-head-fenced warmup tests; atomic activation checks implemented; capacity qualification pending |
| M2 | [Temporal causes and delayed reconstruction](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/maintenance/temporal.py) | Overlap/delay/fan-out and exact correlation replay tests; private qualification pending |
| M3 | [Pinned timezone conversion and revisions](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/maintenance) | Timezone/API and DST-aware schedule editor tests pass; private timezone/deployment qualification pending |
| M4 | [Suppression with unchanged lifecycle](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/maintenance/runtime.py) | Source repeat/ack/no-op/note/inactivity tests; combined automatic incidents pending |
| M5 | [Durable bounded fan-out and qualifier effects](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/maintenance/processing.py) | SQL job/materialization/correction tests; atomic baseline activation tested; rendered observations/capacity pending |
| I1 | [Atomic manual incident creation](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/incidents/routes.py) | PG/API/browser and automatic creation/attachment checks; capacity qualification pending |
| I2 | [Incident status/cycles/assignment](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/incidents/routes.py) | PG lifecycle/reopen, automatic context reopen and assignment cleanup checks; private qualification pending |
| I3 | [Link/unlink/move and retained reads](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/incidents) | PG ownership/move/retired-reference tests |
| I4 | [Qualifying activity and inactivity](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/inactivity.py) | Real PG expiry plus ten protected retirement/cleanup tests; private recovery qualification remains |
| I5 | [Token search, counters, notes and history](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/incidents) | Note history and complete list filters/sorts implemented; 16 PG query tests and four focused browser cases pass; private qualification pending |
| D1 | [Immutable projections, journal and outbox](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/alerts/repository.py) | PG atomicity and referenced content digest verification; strict received/changed schemas and durable rebuild hold; broader consumer cleanup qualification pending |
| D2 | [Leased relay, receipt checkpoints and workers](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/pipeline.py) | Four real PG crash/fence/poison checks; actual Kafka transport test passed; Windows broker cleanup failed, full compatibility pending |
| D3 | [Independent evidence and alert retirement](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/recovery) | Failure-injection tests; real ES rebuild/cutover tested; restore fencing and checkpoint staging tested; evidence reconstruction/reopening missing |
| D4 | [Coordinator, locks, receipts and references](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/shared/transactions.py) | Real PG races; complete cross-domain qualification pending |
| D5 | [SQL migrations, partitions and RLS](https://github.com/keep-alert-operations/keep-migrations) | Migration/partition denial checks; least-privilege review and remaining families pending |
| R1 | [30-day inactivity and 90-day resolution lifetime](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/inactivity.py) | PG lifecycle/expiry checks; all-resource retirement missing |
| R2 | [Logical retirement and replay fences](https://github.com/keep-alert-operations/keep-domain/blob/main/src/keep/recovery/retirement.py) | Alert/incident body and command cleanup tested; ordinary command and configuration/maintenance/rule cleanup implemented; rollback reconstruction remains |
| R3 | [Resource histories and audit APIs](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/configuration/read_routes.py) | Preset/dashboard event references, revision holds and deletion fences tested; audit filters/UI connected; other families ongoing |
| R4 | [Stable intent/final/cancel evidence IDs](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/recovery) | Cancellation/retry/race tests; generalized cleanup/restore missing |
| U1 | [Tenant-scoped product UI](https://github.com/keep-alert-operations/keep-frontend) | 79 controlled browser cases and fresh real HTTPS/PG browser flow passed; 11 later history/test cases passed; final integrated rerun pending; UX/accessibility qualification ongoing |
| U2 | [Shared native compiler and validation APIs](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/cel) | Native compiler/profile and connected autocomplete/span editor tests; remaining domain-test UX/qualification pending |
| U3 | [Shared presets, dashboards, references and counts](https://github.com/keep-alert-operations/keep-domain/tree/main/src/keep/configuration) | PG definitions/references/protected delete/cleanup and real ES counts; history reuse UI and retained-only deleted discovery tested; full UX qualification pending |
| U4 | [Redis hints and coalesced PG/SSE reconciliation](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/live.py) | Registry/outbox and fetch-stream heartbeat tests; actual Redis, rendered observations and combined-load qualification pending |
| U5 | [Strict HTTP, receipts and opaque cursors](https://github.com/keep-alert-operations/keep-api/blob/main/src/keep/main.py) | HTTP/PG tests; complete response/event types and remaining endpoints pending |
| N1 | [Development capacity profile](../qualification/development-capacity.json) | Explicitly unqualified; no sustained-load or allocation evidence |
| N2 | [Locked stack and workload artifacts](../deploy/) | Local install/build checks; separate migration/API/worker/network templates structurally checked; actual OpenShift validation and service bindings pending |
| N3 | [Readiness and private qualification handoff](../docs/runbooks/private-qualification.md) | Failure gates implemented; real outage/recovery/SLO evidence absent |
| N4 | [CI and executable verification](../legacy/monorepo-checks.yml) | Local evidence below; actual CI/release/security/rollout acceptance not run |

## Executed evidence and current checkpoint

Migrations **0001â€“0039**, with intentionally unused 0010, are final and checksummed. Do not edit published SQL. Migration 0039 preserves alert note author, revision actor and human activity display-name snapshots; legacy absent names remain unknown. Visibility input capture and authority fences are integrated, but rendered measurement is unfinished.

| Check | Most recent completed result |
|---|---|
| Full backend with PostgreSQL/Elasticsearch | **843 passed, 1 failed, 1 skipped in 1371.97 s**, through migration 0039. The failure is a native CEL one-second compiler deadline on `true == true`; the isolated 63-case CEL rerun had 62 passed and one further deadline failure on a different expression (32.35 s). Compiler timing remains unresolved; see `qualification/pytest-cel-rerun.xml`. The limit is unchanged. Full-run JUnit is `qualification/pytest-results.xml`; this is not an all-green result. |
| Alert detail and saved maintenance tester | 15 passed in 18.80 s, real PostgreSQL. One repeatable-read detail snapshot; unavailable unprovable suppression; independent permitted CEL test inputs. |
| Alert authorship/history/product | 11 passed in 16.95 s through 0039, real PostgreSQL, including rename between note creation/edit/delete and later reads. |
| Configuration pagination and retention | 26 passed in 28.82 s, real PostgreSQL; dashboard sort/ties/deleted metadata and generation-bound pagination. |
| Shared cursor and history regressions | 58 passed in 42.25 s; context changes return specified 409, malformed encoding stays 400. |
| Controlled Chrome browser suite | **97 passed, 1 real-backend case skipped in 4.1 min**, including both null-body authorization-loss cases. This is the complete final controlled rerun. |
| Separate real HTTPS browser workflow | **1 passed in 34.5 s**: Chrome â†’ Next.js â†’ FastAPI â†’ isolated PostgreSQL admission, acknowledgement and note persistence. Synthetic verified session exists only in the test fixture. |
| Frontend | Formatting, TypeScript and optimized Next.js build passed after the final null-error-body correction and both browser regressions. |
| Backend static/generated contracts | Ruff lint and formatting passed for all 215 Python files; OpenAPI and internal event schema checks passed. |
| Release inventory/manifest checker | 25 passed, 1 Windows symlink privilege case skipped in 5.21 s. Integrity checks do not establish release qualification. |
| Documentation | 47 Markdown files: local links, fences and all 55 original issue IDs passed. |

Real local services are PostgreSQL 18.2 at loopback 55432 and Elasticsearch 9.0.0 at loopback 59200. PostgreSQL concurrency and native CEL/Elasticsearch parity use the actual services. Isolated database/index fixtures clean up their generated resources. Remote-adapter unit tests use controlled responses and do not establish private-service compatibility.

The Kafka transport/offset check passed once; a later native Windows log-directory rename failure stopped the broker. Its latest full-suite test is skipped without a broker. Six Python dependency deprecation warnings remain. Docker and the isolated Keycloak container have now been exercised as described above; application container builds, actual CI execution and OpenShift execution remain unverified. No company LDAP/Keycloak, Kong, Grafana, Redis or independent recovery-evidence service qualification has run.

## Implemented in this continuation

- Dashboard counts coalesce requests, use compiler-derived relative-clock refresh, distinguish unavailable/stale/partial results, retry a changed definition once, and support pause and modal fullscreen keyboard behavior. Lists expose panel/editor metadata and bound ordering. Preset selection pages/searches beyond the first 200 entries while preserving chosen references.
- Deleted alert notes and maintenance/correlation definitions have retained-history discovery and pagination. Source JSON renders as plain text. Saved maintenance tests evaluate persisted UTC schedules, including ended windows, without rescheduling or creating causes.
- The shared frontend request helper preserves 401/403 status even when an error body is JSON null, so denial still clears protected drafts; both new Chrome regression cases passed in the full run.
- Alert detail derives suppression from one PostgreSQL snapshot and refuses an unprovable retained maintenance timeline. Note and activity authorship survives directory renames. Configuration cursor generation comparison and shared cursor error status were corrected.
- Bounded maintenance/correlation/configuration/operator-diagnostics cleanup, directory semantic authority fences and visibility input capture have real PostgreSQL regressions. Capture is prerequisite evidence, not a rendered-latency measurement.
- Restore begin/status/collect/assess remain fail-closed. Read-only assessment reports unresolved proof rather than opening gates. Strict permission/operator/credential authority descriptor and digest models have 64 unit checks, but are not connected producers; see the [authority integration plan](../docs/recovery-authority-implementation-plan.md).

## Next implementation dependencies

1. Diagnose intermittent native CEL compilation deadline failures without weakening the one-second bound; the isolated rerun also failed on a different expression.
2. Finish protected permission/credential authority producers, independent baseline/epoch coverage and restore reconstruction/reconciliation. Hashes cannot reconstruct lost grants; unknown credentials must stay invalidated. Existing collection and assessment cannot reopen capabilities.
3. Complete eligibility classification independent of fetch success, response-bound offers, browser post-render acknowledgements and explicitly configured telemetry handoff. Preserve missing/unclassified outcomes. The [visibility integration plan](../docs/visibility-observations-implementation-plan.md) records the next PostgreSQL detail slice and the separate search/count proof requirements.
4. Finish response-contract coverage and remaining diagnostics/accessibility review, then connect acceptance evidence to all specification scenarios. Existing browser checks are not a complete accessibility audit.
5. Run feasible release/security/container checks and supplied-environment compatibility, load, crash/rollback and rollout exercises. Sustained load, recovery guarantees and rolling production SLOs remain unqualified.

No capability is enabled merely to remove an unavailable response. Maintenance/correlation are always on (REV-39); their qualification still needs complete temporal proof and measured capacity; operator jobs retain pending/needs-attention without verified remote execution. Test fixtures opening gates are not deployment approval.

## Resume and run

Use the [development runbook](../docs/runbooks/development.md), [frontend verification](https://github.com/keep-alert-operations/keep-frontend/blob/main/docs/frontend.md), [local Elasticsearch runbook](../docs/runbooks/local-elasticsearch.md) and [private qualification](../docs/runbooks/private-qualification.md). The user will supply bindings inside the private network; no private endpoint or credential needs to be sent here.

```powershell
scripts/dev.ps1 -Action Install
scripts/dev.ps1 -Action Check
$env:KEEP_TEST_DATABASE_URL='postgresql://keep_migrator@127.0.0.1:55432/postgres?connect_timeout=5'
$env:KEEP_IDENTITY_TEST_ADMIN_URL=$env:KEEP_TEST_DATABASE_URL
$env:KEEP_TEST_ELASTICSEARCH_URL='http://127.0.0.1:59200'
backend/.venv/Scripts/python.exe -m pytest backend/tests -q --basetemp=.local/pytest-final -p no:cacheprovider --junitxml=qualification/pytest-results.xml
backend/.venv/Scripts/ruff.exe check backend/keep backend/tests
backend/.venv/Scripts/python.exe qualification/check_contracts.py
scripts/verify.ps1 -Suite Browser -BrowserChannel chrome
scripts/verify.ps1 -Suite Build
$env:KEEP_REAL_BROWSER_DATABASE_ADMIN_URL=$env:KEEP_TEST_DATABASE_URL
scripts/verify.ps1 -Suite BrowserReal -BrowserChannel chrome
```

Serialize the full native-CEL backend suite, Next build and browser runs on this workstation: compilation has a deliberate one-second deadline. Use only disposable synthetic test data. Normal interactive sign-in requires configured Keycloak and trusted directory publication; no development login bypass was added.

## Consequential decisions and release state

Assistant-selected implementation choices preserve the normative contracts: bounded child-process CEL compilation; immutable migration checksums; transport-derived private TLS identity; PostgreSQL leases/ordering/reconciliation; explicit service bindings and capacity allocations; historical names left unknown when no snapshot exists; and conservative unavailable states when proof is missing. [REV-06â€“REV-10](https://github.com/keep-alert-operations/keep-design/blob/main/decisions/design-register.md) record the API/implementation clarifications. No owner service versions, capacity guarantees, infrastructure retention or backup policy were invented.

**Locally runnable:** implemented workflows verified with isolated services and test-only synthetic identity; ordinary sign-in needs real identity configuration. **Integration-qualified:** no. **Production-ready:** no. Actual service bindings, trust/schema/version compatibility, independent recovery guarantees, measured allocations, container/security evidence and OpenShift rollout remain required. Production deployment and changes to shared services are neither authorized nor performed.

## UI reference implementation â€” 2026-09-24

The frontend now uses the user's supplied Option B full-system visual reference across the application shell, alerts, details, shared lists/editors/history, incidents, rules, maintenance, dashboards and administration. The [UI mapping](https://github.com/keep-alert-operations/keep-frontend/blob/main/docs/ui-design.md) records provenance and adaptations; REV-12 updates the visual contract. Warm light surfaces, local Geist fonts, icon navigation, compact tables and CEL controls, split editors/details, notes alongside history and threshold count cards replace the prior presentation. Quick views and inline alert commands use the existing API contracts.

Executed for this change with installed Microsoft Edge through Playwright 1.63.0: **100 passed, 7 skipped** in the complete 107-case browser run (3.0 minutes). The seven opt-in real-environment cases were not executed in that run. After the final action-column width and query-hint spacing adjustment, all **3 focused redesign checks passed** (10.7 seconds). `tsc --noEmit` passed, and the final isolated Next production build compiled, checked TypeScript and generated its routes successfully. These browser cases use intercepted synthetic data and do not qualify backend or identity integrations.

1440 Ã— 900 browser review included alerts, alert detail, presets and dashboards; a 390-pixel viewport check verified the shell did not overflow horizontally. [Review screenshots](../qualification/ui-redesign-2026-09-24/README.md) contain synthetic data from an isolated temporary API. The final alerts table measured equal scroll/client widths at desktop size. No claim of certified pixel equality across all 21 reference states, complete accessibility acceptance, production qualification or external Keycloak theme customization is made.

## UI redesign continuation â€” 2026-09-24

Resumed the supplied Claude Code session after its rate-limit interruption. The screen rebuild and most test updates were already present; this continuation completed integration verification and corrected a remaining preset regression. Custom saved/draft column choices now control the displayed fields and their order, with accurate sort indicators and mandatory navigation/suppression when Message is omitted. The reference's compact default layout is retained (assistant-selected adaptation recorded as REV-14). The saved-preview pagination test now captures the cursor request independently of concurrent quick-view count requests. Formatting left unfinished in the CEL editor tests was completed.

Fresh executed evidence after the correction:

| Check | Result |
|---|---|
| Complete controlled browser suite, installed Chrome / Playwright 1.63.0 | **111 passed, 7 skipped, 118 total in 3.4 minutes**. Skips require opt-in real backend/local identity environments; they were not executed in this continuation. |
| Focused custom-column and redesign regressions | **7 passed in 23.9 seconds**, including saved field ordering, unsaved removal/reordering, narrow-screen navigation/suppression without Message, observed mutation revisions and the fixed palette. The first two column checks were observed failing before the implementation fix. |
| Frontend static checks | Prettier and `tsc --noEmit` passed. |
| Isolated optimized production build | Next.js 16.3.5 compiled, completed TypeScript validation and generated its routes in `.next-codex-ui-build`. The original `tsconfig.json` and `next-env.d.ts` bytes were restored after Next's automatic output-path edits. |
| Display-name enrichment unit checks | **5 passed in 8.35 seconds**; four existing dependency deprecation warnings. |
| Generated contracts | OpenAPI and internal event schemas match the current application models. |

The browser suite reused the controlled server on loopback port 3100. Manual preset/editor review used the existing isolated synthetic API/frontend on port 3190 and the mock screenshots recovered from the attached session's scratch files. Fresh 1440 Ã— 900 screenshots, the [browser output](../qualification/ui-redesign-2026-09-24/browser-tests.txt) and [build output](../qualification/ui-redesign-2026-09-24/production-build.txt) are retained with the [review evidence](../qualification/ui-redesign-2026-09-24/README.md). This supersedes the earlier UI browser checkpoint above. These fixtures do not qualify real integrations or production behavior, and this continuation did not repeat a certified pixel comparison of every artboard. REV-13's incident-activity actor-name gap remains: captured historical names are not present and are not reconstructed from today's directory.

## Approved login theme â€” 2026-09-27

Implemented the approved Keep password form as a client-specific Keycloak 26.7.4
theme (REV-23), with local Geist, light/dark appearance, password visibility,
provider errors and directory-support help. The unified local Compose file mounts
the theme read-only; fresh imports and the existing-installation configuration
step select it only for `keep-web`. Initial unauthenticated entry starts the
OIDC flow with the requested local path. Signed-out and expired-sign-in recovery
remain explicit; authenticated workspace navigation retains its mounted session.

Executed evidence for this change:

- Recreated only the isolated local Keycloak service and applied the client theme;
  its HTTPS discovery and configuration step completed successfully.
- Opened `/auth/login?fresh=true` in Chrome and observed the rendered branded
  Keycloak form. [Rendered form](../qualification/login-theme-2026-09-27/login.png).
- Frontend `tsc --noEmit --incremental false`, Python Ruff lint for
  `scripts/local_identity.py`, and changed-file diff whitespace checks passed.
- Formatted the changed frontend component, theme CSS/JavaScript and Python helper.

No automated tests were added or run for this change, and no credential submission
was performed during the visual preview. End-to-end authentication regression and
production qualification remain unperformed for this theme. Shared company
Keycloak infrastructure was not modified.

## Appearance switch â€” 2026-09-27

Replaced the signed-out and account-menu text appearance buttons with one
accessible sun/moon switch component. It retains the user's saved theme and the
light default. Automated tests were not run for this UI update.

## Private OpenShift load-test handoff â€” 2026-10-05

Added the [deployment and testing guide](../docs/runbooks/openshift-load-testing.md),
staged infrastructure/application rendering, native test-user preparation and k6
workloads. Service Dockerfiles now include runtime checks and required Linux CEL
libraries; Kong/theme and PostgreSQL/Redis/generator images have build recipes.
[Executed evidence and limitations](../qualification/openshift-load-test-handoff.md)
distinguish local checks from unexecuted private-cluster qualification. The
[subsequent initialization implementation](../qualification/cluster-initialization-2026-10-05.md)
adds explicit initial-development search activation and a private operator proof
helper, with Jobs/workloads and operating instructions. Execute them against the
actual bindings before search/UI/v2 load; capability and recovery gates remain.
## Scalability implementation handoff â€” 2026-10-07

The user requested implementation of the system review for 5,000 alert deliveries
per minute, 100 active users and 50 tenants. The current uncommitted editable
source combination adds bounded bulk indexing, delta reconciliation with separate
repair-audit progress, tenant retry isolation, incremental maintenance continuation,
scoped/differential correlation work, batched quick counts, PIT disposal, stable
activity/live behavior, off-thread authorization SQL and aggregate request budgets.
Forward migrations 0048 through 0050 are required before the updated writers. Original
published migration bytes remain unchanged.

The [implementation evidence](../qualification/scalability-implementation-2026-10-06.md)
records commands, successful checks, corrected regressions and measured limits.
Testing stopped at the user's request. Coordinated units passed 780 cases with
65 skips; the final narrow clock correction passed 14 focused cases. Migration
and real-search checks passed 26 cases, and controlled browser checks passed
144 cases with seven opt-in skips. The production frontend build passed. Final
local startup completed, including 17 live gateway/authorization checks. The
planned real-browser OIDC/alert/note scenarios were not run before testing stopped.
The requested-rate cohort failed latency, and the final 100-user/50-tenant
diagnostic at two alerts/second still returned 195 errors in 382 reads despite
exact final alert counts. No sustainable maximum or passing target capacity was
established. All temporarily paused BI containers were restored.
No DEL gate, immutable release, company-service qualification or production
readiness is claimed. The existing 250/second sustained and 500/second recovery
requirements and deferred worker scope remain.

Source publication was subsequently authorized. Coordinated
`codex/scalability-hardening` branches, immutable dependency pins and the workspace
manifest are recorded in [publication evidence](evidence/scalability-publication.json).
Pre-existing unrelated work remains local. No additional tests were run; this is
source publication, not a merged or qualified deployment.

## Python tooling migration — 2026-10-12

At the user's request, all nine Python repositories, active scripts, documentation,
CI and service container builds now use Poetry 2.3.1. Native-generated locks preserve
the prior versions, Git pins and original artifact hashes. All nine isolated installs,
wheel builds and Ruff checks passed; final owned units report 813 passed and 65
unbound real-service skips. Contracts, import boundaries, documents and Docker
static checks passed. Existing running environments and unrelated work were preserved.
The [migration evidence](../qualification/poetry-migration-2026-10-12.md) records
initial harness/environment failures and corrected reruns. Source publication was subsequently authorized; the workspace manifest identifies
the coordinated sibling revisions. Runtime package pins, DEL gates and production
qualification remain unchanged. The report distinguishes full working-tree tests
from exact staged-tree publication checks.

## Performance improvements — 2026-10-23

At the user's request, every remaining item from the 2026-10-20 performance review
of `main` was implemented and merged. Each item became one PR per affected
repository and went through fresh-context review rounds until nothing remained to
fix. Consumers were repinned to producer merge commits, and CI passed on every
final `main`.

The changes cover four areas:

- **Worker paths:** fewer transactions and statements in the worker, changed-event,
  correlation and `read_committed` paths.
- **Search hints and reconciliation:** shared search-hint bulks, index-ordered
  reconciliation pages, watermark-only view-generation bumps and due-first indexer
  scheduling.
- **API reads and live updates:** a 4-transaction feed page with migration 0052,
  cached idle SSE wake-ups, and bounded live-hint deletes.
- **Ingestion and frontend:** single-parse ingestion, one Kafka ack poll thread,
  httptools/uvloop serving with a request-smuggling fix found in review, and
  coalesced frontend live invalidations.

The [implementation evidence](../qualification/performance-improvements-2026-10-23.md)
records each item, its PRs, the measured local effects, the defects found in
review and the merged revisions.

On the merged revisions:

- **Delivery integration suite:** 449 cases passed, 2 known-flaky cases failed,
  and 13 were explicitly skipped.
- **Frontend:** generation, formatting, typecheck and build passed. The controlled
  browser suite passed 190 cases, with 2 timing failures that also occur on
  earlier code.

Not run:

- the S1–S4 local-stack smoke baseline and the real-backend browser journeys,
  because PowerShell 7 was unavailable;
- the before/after load comparison, which the user stopped.

The figures are local diagnostics. They establish no capacity, release or
production readiness.
