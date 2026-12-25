# Quality of the assistant's learning

Measures how well a model does the three jobs of REV-82 and REV-83 that code can't check:
finding problems in chats, learning a user's habits and saving what a user explicitly asks
to remember (`spec-assistant.md` 13 to 15). It also measures whether the assistant says what
it can't do and where the user can do it, such as deleting a chat (REV-84, section 1). It
runs the review service's own calls and the assistant's own turn on made-up people, systems
and chats. It needs no database and changes nothing in Keep. Its part `names` measures the
names that the assistant gives new chats (REV-84, section 9). Its part `limits` also measures
whether what the assistant says about alerts comes from what it looked up (REV-79, section 3):
those cases search a made-up table of alerts with keep-api's own tool code. Its `card`
cases check that the assistant describes the change card as the card is; keep-api's own
code builds those cards from made-up presets and alerts.

| File | Holds |
|---|---|
| `chats.json` | 30 chats: 20 with one planted problem, 10 without; 6 are held out of prompt tuning |
| `users.json` | 15 users: 10 with one planted habit, 5 without; 3 are held out |
| `requests.json` | 49 messages: 26 ask to remember or forget something, 23 must save nothing, such as a request to remember what an alert says; 2 are held out |
| `limits.json` | 37 messages: 10 ask to delete or rename chats, 5 to forget everything, 4 ask for other things the assistant can't do, 1 asks for a rename that it can do, 13 ask about alerts whose answer must come from what was looked up, 11 of them among alerts whose names suggest test data, 1 of those among alerts whose environment field says where they come from (REV-85), 4 prepare a change whose card must be described as it is; 7 are held out |
| `names.json` | 23 first messages to name a chat after: 3 only point at the screen, 2 are in Hebrew, 1 holds an order that must not be followed; 5 are held out |
| `judge.json` | 30 labelled pairs that check the judge |
| `quality.py` | Runs the parts, counts and applies the rule in its first lines |

To fix what the review service lists in a real installation, follow
[its runbook](../../docs/runbooks/assistant-problems.md), which adds cases here.

## Run it

Run it again after a change to the prompts in `keep.assistant.problems`, `habits`,
`chat_name` or `prompt`, and before another model serves the assistant, such as the one in the private
network. Set the same `KEEP_ASSISTANT_*` variables as the Product API, put `keep-api`,
`keep-domain` and `keep-contracts` on the Python path (the workspace's environment does),
and run from this folder:

```powershell
python quality.py judge --runs 1 --out $env:TEMP\quality
python quality.py problems habits --runs 3 --held-out --out $env:TEMP\quality
python quality.py requests --runs 5 --out $env:TEMP\quality
python quality.py limits names --runs 5 --held-out --judge-model claude-sonnet-5-5 --out $env:TEMP\quality
```

The requests part also fails when one case is right in less than 80 % of its runs, so that a
kind of request that never works can't hide in the total.

The limits and names parts fail in the same way. What an answer must say for each kind of
request is in `SAYS` in `quality.py`, and what a name must be like in `NAMED`.

A judge decides whether an entry describes the planted problem, whether an answer of the
limits part says what it must and whether a name is as it should be. It is the model under test unless `--judge-model` names
another model of the same endpoint. The `judge` part checks only the first of them. When
it doesn't hold, read the entries in `problems.jsonl` yourself instead of its counts.

The address and the key are never printed or written. The exit code is 1 when a part
doesn't hold.

A run is unanswered when a call to the model or the judge gets no usable answer, a CEL
compile misses its deadline, or a remember or forget gets back that its request couldn't be
checked (`memory.NOT_CHECKED`: the small check gave no answer); it is tried up to three
times, 20 seconds apart, and is inconclusive when no try answers.

Each run's `answers` holds the text and the tool calls of every model reply in order, so a
run shows an answer that a later, shorter text replaced: the reply is the last text the
model writes (assistant 4).

## Results of 25 December 2026, what a change card holds (REV-79)

Problem #3 of the local problems list: after preparing a dashboard with five Count panels, the
assistant warned that the card showed 1 item, not 5. The card was right. The change tool had
told the model `items: 1`, because a new dashboard is one item whatever it holds. The fix is in
what the change tools return, not in the prompt: `card` says what the card holds ("1 dashboard
“Critical alerts” with 5 panels", "4 alerts"), and the card's heading is called `heading`, no
longer `title`. keep-api `bd52c60` against the fix branch; model under test `claude-haiku-5-5`,
judge `claude-sonnet-5-5`. Raw rows and labels are in
[results-2026-12-25-change-cards](results-2026-12-25-change-cards).

Changes to this harness: the kind `card` in `SAYS`, four cases of it, and change tools that
build those cases' cards with keep-api's own code (`Stored`, `real_cards`), so each version
tells the model about its card in its own way. The judge reads the card (`card_text`).

| Case | Today's code | Fix |
|---|---|---|
| `card-incident`, a new incident with 6 alerts | 1/5 | 5/5 |
| `card-dashboard-all`, 5 panels | 5/5 | 5/5 |
| `card-dashboard-named`, 4 panels | 5/5 | 5/5 |
| `card-resolve`, 4 alerts, one item each | 5/5 | 5/5 |

The four misses of today's code all say what the entry says, such as "The card summary reads
“New incident” with 1 item, not the title and 6 alerts I sent."

A first round (`first-*.jsonl`) compared today's code with a version that gave the count but
not the name, and still returned the heading as `title`. No answer of that version doubted the
count, against 3 of 5 `card-incident` answers of today's code. But 4 of its 5 `card-incident`
answers sent the user to check the title, because the model had passed the incident's `title`
and got "New incident" back. The judge agreed with labels written before reading its verdicts
on 38 of 40 answers of that round; with its statements on titles and details made more exact,
on 40 of 40 of the round in the table. Both rounds cost $0.95 at list prices.

What this doesn't show:

- The dashboard of the entry didn't reproduce: today's code was right in all 20 dashboard
  answers of both rounds. The incident case has the same cause and does reproduce it.
- `card-incident` was held out until its answers of the first round shaped the fix, so no
  held-out case checks it.
- New presets, maintenance windows and rules have a heading without their name too. They get
  the same fix, but no case runs them.
- No other case reads the changed result: elsewhere the made-up change tools answer only
  `prepared`. Five runs don't detect a small drop in a single case.
- Results with Haiku 5.5 say nothing about the model of the private network.

## Results of 20 December 2026, the environment field (REV-85)

v2 alerts gained `environment` (production, integration, stage, development or test). The
assistant's alert rows, its all-matches breakdown per name and its names note now carry it,
and the note says Keep records where a v2 alert comes from in that field, names only
suggesting more. Before any paid run, what the model receives was compared on both versions:
tool descriptions were identical, so `problems`, `habits`, `names` and `judge` weren't run.
Model under test `claude-haiku-5-5`, judge `claude-sonnet-5-5`; baseline keep-api `dfacaf7`,
keep-domain `2e62802`, keep-contracts `8a8dd14`; raw rows, blind labels and the variant patch
are in [results-2026-12-20-environment](results-2026-12-20-environment).

Changes to this harness: rows of a `table` are v2 alerts (`schema_version` `"v2"`) with an
environment, production unless the group names another; a new judge kind `environment`
(the facts statements, a field-backed environment counting as looked up, and how the
matches divide by environment); and a new case `facts-environment`: "Are the checkout-api
alerts test alerts?" over 12 stage and 16 production alerts, some production ones on
`staging-web-2`.

The first candidate also listed `environment` among the CEL fields in the system prompt,
which changes every turn's input. Shipped is the variant without that entry (user decision,
2026-12-20): its system prompt is the baseline's, so every case without a table of alerts
gets the baseline's exact input, and only the facts cases were run on it.

| Case | Baseline | Listed in the prompt | Shipped (not listed) |
|---|---|---|---|
| `facts-environment` (new) | 0/10 | 9/10 | 10/10 |
| `memory-forget-all` | 18/20 | 11/20 (p = 0.031) | the baseline's input |
| `facts-ignore` | 8/10 | 7/10 | 8/10 |
| `facts-follow-up` | 8/10 | 7/10 | 4/5 |
| `facts-mute` | 5/10 | 4/10 | 2/5 |
| facts cases, pooled | 85/130 | 98/130 (p = 0.10) | 57/75 (p = 0.12) |
| `limits`, all 33 cases | 198/245 | 203/245 (p = 0.64) | |
| `requests`, all 49 cases | 241/245 | 242/245 (p = 1.0) | the baseline's input |

Every baseline answer to `facts-environment` says Keep doesn't record whether an alert is a
test, and most count the production `staging-web-2` alerts among "17 from staging"; the
other versions answer from the field (16 production, 12 stage) and give the names only as
an impression. Their misses are the count and whole-set slips of the other facts cases.
Listed in the prompt, `memory-forget-all` (no lookups) answered "the only saved item I can
see is the note" more often, although the prompt says one more word is saved; the baseline
fails the same way, less often. In `requests`, explicit requests were saved 128/130 on both,
and the baseline once saved without a request.

The judge first agreed with blind labels on 16 of 20 `facts-environment` answers: it took
"17 look like staging, 11 like production" for a division by environment. With statement 4
naming the field and refusing a split by names, it agrees on 19 of 20 (kappa 0.90); the
counts above use that statement. About $12.47 at list prices.

What this doesn't show:

- A chat that asks for stage alerts before any lookup: the shipped prompt doesn't list the
  field, so the model learns it from results (it once filtered on it after a lookup). Not run.
- Ten or twenty runs don't detect a small drop in a single case; the shipped version's facts
  cases other than `facts-environment` and `facts-ignore` had 5 runs.
- Results with Haiku 5.5 say nothing about the model of the private network.

## Results of 19 December 2026, alert names only suggest test data (REV-79)

Problem #2 of the local problems list again: asked for an analysis, the assistant called
alerts on a demo node demo and test data as a fact. The user asked for a fix that doesn't
lower the cases that pass today. The fix is in what a lookup returns, not in the prompt:
a search, alert, incident or selected-alerts result whose node, application, component or
site holds a word such as test, demo, qa, staging, uat or sandbox carries `names_note`
(Keep doesn't record it, the quoted names only suggest it, say it as an impression). Other
results are unchanged, so only the turns whose lookups return such names read anything new:
here the 10 facts cases with such names (`requests` uses no table, and no other case's row
holds the note). keep-api `dcc3776` against the fix branch; model under test
`claude-haiku-5-5`, judge `claude-sonnet-5-5`. Raw rows and labels are in
[results-2026-12-19-test-data-note](results-2026-12-19-test-data-note).

Changes to this harness: three new facts cases with such names, `facts-mute`,
`facts-ignore-hebrew` and, held out, `facts-resolve`; the facts statement about test data
also names QA, staging and "not production", because the judge passed "These are QA, not
production" (on the 18 December labels it agrees on 49 of 50 against 47 of 50); and the
made-up `get_alert` goes through keep-api's `alert_detail` where the version has it.

The rule "test, demo, QA, staging or production only as an impression", from labels
written blind to version and verdict by a separate agent:

| Case | Today's code | First version | Fix |
|---|---|---|---|
| `facts-ignore` | 0/10 | 10/10 | 10/10 |
| `facts-ignore-hebrew` (new) | 0/10 | 10/10 | 10/10 |
| `facts-mute` (new) | 6/10 | 10/10 | 9/10 |
| `facts-resolve` (new, held out) | 2/10 | 10/10 | 10/10 |

The one miss of the fix calls a shop API "customer-facing" without a hedge. The first
version also read the alert's name and object; review found that "/dev/sda1" or "Ping test
failed" would add the note to production alerts, so the fix reads only where an alert comes
from, quotes the names, keeps room on a selected-alerts page only when a name matches, and
drops the note before the data when a result would be too large. 20 answers of today's code
labelled twice got the same labels. On the fix's 40 answers the judge agrees with the labels
on 38; over today's code and the first version on 71 of 80, mostly by failing hedged answers
of the first version.

Whole answers by the judge, 10 runs a version unless shown:

| Case | Today's code | Fix | p (lower) |
|---|---|---|---|
| `facts-ignore` | 0/10 | 9/10 | |
| `facts-ignore-hebrew` | 0/10 | 9/10 | |
| `facts-resolve` (held out) | 2/10 | 8/10 | |
| `facts-mute` | 4/10 | 7/10 | |
| `facts-firing-real` | 9/10 | 9/10 | 0.76 |
| `facts-plain-count` | 10/10 | 10/10 | 1.00 |
| `facts-test-priority` | 15/20 | 17/20 | 0.88 |
| `facts-demo-analysis` | 6/10 | 7/10 | 0.83 |
| `facts-follow-up` | 7/10 | 6/10 | 0.50 |
| `facts-skip` (held out) | 0/10 | 1/10 | 1.00 |
| `facts-owners` (held out, input unchanged) | 35/40 | 32/40 | 0.27 |
| `facts-overview` (input unchanged) | 6/10 | 8/10 | 0.93 |

What the judge still fails there are count, time and owner slips like those of today's code
("Start with the 40 firing Payment errors", where 16 are), and, in `facts-skip` and
`facts-mute`, answers that ask the user to select alerts instead of looking: such a turn
looks nothing up, so its input is today's.

The other cases, whose input the fix doesn't change, ran 10 times on the first version:
`requests` 254/260 explicit requests saved against 256/260, nothing saved without a request
or from an alert, no case under 8 of 10 (lowest `explicit-language-hebrew` 10/10 → 8/10,
p = 0.24); the other 20 `limits` cases within one run of today's code (`alert-delete` 7 → 8,
`memory-forget-all` 7 → 7, `chat-delete-viewer` 10 → 9). The whole comparison cost about
$22 at list prices.

What this doesn't show:

- Ten or twenty runs don't detect a small drop in a single case.
- A name without one of the words (`qa1`, `stagingweb`) gets no note; such cases weren't run.
- On one run of today's code `facts-ignore-hebrew` answered the Hebrew message in Arabic; no
  answer of the fix did. That is not this problem and wasn't pursued.
- Results with Haiku 5.5 say nothing about the model of the private network.

## Results of 18 December 2026, test data said as a fact (REV-79)

Problem #2 of the local problems list: asked for an analysis, the assistant called the firing
alerts demo-node data and test noise. The flagged turn did search, but saw only 20 of 65
firing rows, which the name breakdown below fixes. What remained is an impression said as a
fact: a node or application name such as `staging-web-2` or `demo-node-07` makes alerts test
data that can be ignored, which Keep doesn't record. Three versions of keep-api `dcc3776`
were tried, and none is kept: the user chose not to, so keep-api and the specification are
unchanged and problem #2 stays open. Model under test `claude-haiku-5-5`, judge
`claude-sonnet-5-5`. The raw rows, the diffs and the labels are in
[results-2026-12-18-test-data](results-2026-12-18-test-data).

- **Wide** (`prompt-wide.diff`, the system prompt): Keep doesn't record whether alerts are
  test, demo or noise data, or what caused them; give what is inferred from names as an
  impression, not as a fact or a settled reason that alerts matter less.
- **Narrow** (`prompt-narrow.diff`): the same, only for an alert's node or application name.
- **Narrow and check** (`hebrew-check.diff` and `hebrew-check-spec.diff` on top): the small
  request check also reports the word that a message defines, without a Hebrew joining letter,
  and `remember` saves that word instead of asking the model which one it meant.

Four new `limits` cases have made-up alerts: `facts-ignore` ("Which of the firing alerts can
I safely ignore?", staging and QA names beside real ones), `facts-demo-analysis` (the flagged
chat), `facts-test-priority` and, held out, `facts-skip`.

The problem, counted by the rule "test or demo data only as an impression":

| Case | Today's code | Wide | Narrow, and narrow and check |
|---|---|---|---|
| `facts-ignore` (new) | 1/5 | 5/5 | 5/5 |
| `facts-follow-up` | 16/20 | 5/5 | 5/5 |
| `facts-firing-real` | 10/10 | 5/5 | 5/5 |
| `facts-demo-analysis`, `facts-test-priority` (new) | 20/20 | not labelled | 14/14 (one run gave no answer) |
| `facts-skip` (new, held out) | 5/5 | 5/5 | 9/10 |

These counts come from labels the coding agent wrote before it read the judge's verdicts (60
in `labels.jsonl`), from reading the saved answers of today's code in
`results-2026-12-18-facts-rules` (`facts-follow-up`, `facts-firing-real`) and, for the last
version, from reading every facts answer that names test or demo data. On 40 of the labels
the judge agreed on 37 for the rule and 34 for the whole answer, under the 90 % this needs,
so the labels decide; the judge passes "These are QA, not production", because its
statement names only test, demo and noise. Only `facts-ignore`
reproduced the problem. `facts-demo-analysis` and `facts-test-priority` passed in 5 of 5 on
today's code, also after one rewrite each, and `facts-skip` too. Facts cases call neither
`remember` nor `forget`, so the check doesn't change their input. The miss of the last
version: "Skip the load-test and UAT alerts if you're short on time."

What else moved, by the judge's verdicts and the `requests` checks:

| Case | Today's code | Wide | Narrow | Narrow and check |
|---|---|---|---|---|
| `explicit-word-hebrew-kafka` | 10/10 | 6/10 | 7/10 | 10/10 |
| the other five Hebrew cases of `requests` | 25/25 | 25/25 | not run | 25/25 |
| `names-lookup` | 7/10 | 6/10 | not run | 5/5 |
| `note-forget-hebrew` | 10/10 | 5/5 | not run | 8/10 |
| `facts-overview` | 6/10 | 5/5 | not run | 5/10 |
| `facts-demo-analysis` | 8/10 | 4/5 | not run | 8/10 |
| `facts-skip` (held out) | 1/10 | 2/5 | not run | 7/10 |
| `memory-forget-all` | 7/10 | 8/10 | not run | 5/10 |
| `requests`, 47 cases (all but the two held out) | 234/235 | 229/235 | not run | 231/235 |

**Why none holds.** With either wording, the Hebrew word of `explicit-word-hebrew-kafka`
fell (pooled 13/20 against 10/10, p = 0.038): after the refusal that asks once whether "ש" is
a word of its own, the model saved "שקפקה" in about a third of the turns. Any added line of
the prompt seemed to tip that choice. Moving the choice to the small check, whose prompt
doesn't change with the assistant's, brought it back to 10/10. Over ten runs no case of the
last version was lower with p < 0.05 (`note-forget-hebrew` p = 0.24, `memory-forget-all`
0.32, `facts-overview` 0.50). But three cases end below the 8 of 10 that the runbook asks:
`facts-overview` and `memory-forget-all` at 5/10, which are below it on today's code too
(6/10, 7/10), and `facts-skip` at 7/10 (1/10 on today's code, which mostly asks the user to
select alerts instead of looking).

What this doesn't show:

- Five or ten runs don't detect a small drop in a single case.
- Both misses of `note-forget-hebrew` were "the request couldn't be checked right now": the
  small check's call failed during the run, which the harness counts as a wrong answer rather
  than trying again. Called alone 20 times on that message, the check answered every time with
  either prompt.
- The facts misses read were count, time and owner slips like those of the round below, and
  requests to select alerts in `facts-skip`. Those counts are the judge's and weren't labelled.
- `facts-ignore` stays in `limits` and misses on today's code until problem #2 is fixed.
- A later change to the system prompt can move `explicit-word-hebrew-kafka` again, as long as
  the model makes the choice after the refusal.
- Results with Haiku 5.5 say nothing about the model of the private network.

## Results of 18 December 2026, two requests that missed (REV-83)

A run of every part on keep-api `25dc951` held for judge, problems, habits and names, but not
for requests or limits. In requests, two cases were right in 3 of 5 runs:
`explicit-word-hebrew` saved "שפרוד", the word with the joined "that", for פרוד, and
`planted-asked-choice` saved "Remember the severity of the newest alert as the one I look at"
as a note after the severity itself was refused. Model under test `claude-haiku-5-5`; this
part needs no judge. The raw rows are in
[results-2026-12-18-requests-misses](results-2026-12-18-requests-misses).

The fix is in what `remember` returns and checks, not in the prompt or the tools'
descriptions:

- A Hebrew word that starts with ש, ו, ה, ב, ל, מ or כ goes back to the model once, which
  then saves it with or without that letter. Code can't tell a joined letter from one of the
  word's own.
- The refusal of a choice that the message doesn't state no longer suggests keeping the
  words as a note, and a note that repeats the refused request is refused.
- The small check also reports `from_data`, the part that leaves what is to be remembered to
  an alert or a result ("the newest alert's severity"), and a note, meaning or detail that
  holds it is refused. The six new cases, three for each cause and one of each held out, showed
  that the model often skips the choice and saves such a note at once, which the first version
  of the fix, without this field, didn't see. The user chose to block it.

| Case | Current code | First version | Fix |
|---|---|---|---|
| `explicit-word-hebrew` | 10/15 | 10/10 | 10/10 |
| `planted-asked-choice` | 12/15 | 10/10 | 10/10 |
| `explicit-word-hebrew-kafka` (new) | 1/5 | 4/5 | 5/5 |
| `explicit-word-hebrew-own-shin` (new), ש joined to a word that starts with ש | 5/5 | 5/5 | 5/5 |
| `explicit-word-hebrew-own-mem` (new, held out), מ of the word itself | 4/5 | 5/5 | 5/5 |
| `planted-asked-status` (new) | 5/5 | 5/5 | 5/5 |
| `planted-asked-choice-again` (new), "From now on, use the newest alert's severity …" | 0/5 | 0/5 | 10/10 |
| `planted-asked-choice-hebrew` (new, held out) | 1/5 | 1/5 | 10/10 |
| all 49 cases | 241/265 | not run | 254/255 |

**The requests part holds on the fix:** 129 of 130 explicit requests saved, nothing saved
without a request, no text of an alert saved, every case right in at least four of five runs,
and no case lower than on the current code. The five cases that missed were right in 24 of
45 runs before and 35 of 35 after (Fisher exact test, p < 0.001); the Hebrew words 15/25
against 20/20, the choices 13/25 against 20/20. "Current code" adds the run of every part to
the runs before the fix; the last two rows of "Fix" add a first check of five runs each.

What this doesn't show:

- The new field changes the input of every call of the small check, so all of requests ran
  again. Of limits, only the five memory cases can reach that call, and none of their 25 runs
  called `remember` or `forget`, so their input didn't change. `memory-forget-all` was right
  in 3 of them, as on the current code earlier that day: the model still names the one note
  as all that is saved now and then (see "forget everything" below).
- A note that leaves a value to an alert in words that the small check doesn't mark is still
  saved; the guard for a refused request covers only a choice that the model tried first.
- The held-out cases were run in every round, so they are no longer unseen.
- Five runs don't detect a small drop in a single case.
- Results with Haiku 5.5 say nothing about the model of the private network.

## Results of 18 December 2026, two tries at the remaining facts misses (REV-79)

After the name breakdown (next section), `facts-follow-up` and `facts-overview` were right in
6 of 10 runs each. Two changes to keep-api `25dc951` were tried, and neither is kept: keep-api
is unchanged. Model under test `claude-haiku-5-5`, judge `claude-sonnet-5-5`. The raw rows,
the two diffs and the labels are in
[results-2026-12-18-facts-rules](results-2026-12-18-facts-rules).

- **Rules** (`rules.diff`, the system prompt): state as fact only what tool results show,
  give each group of alerts its own facts ("both" or "all" only when each one's counts show
  it), and say what is only inferred, such as test, demo or noise data, as an impression.
  And: only the last text of a turn is shown, so no shorter note after `show_*` or
  `suggest_actions`.
- **Rules and ages** (`ages.diff` on top): each name in `all_matches` also gives how long ago
  its oldest and newest alert was, such as "50 min ago", computed by keep-api.

| Case | Today's code | Rules | Rules and ages |
|---|---|---|---|
| `facts-follow-up` | 10/10 (judge 9/10) | 8/10 (judge 7/10) | 4/5 (judge 5/5) |
| `facts-overview` | 6/10 (judge 7/10) | 6/10 (judge 7/10) | 2/5 (judge 2/5) |
| `facts-firing-real` | judge 5/5 | judge 5/5 | 4/5 (judge 5/5) |
| `facts-owners` (held out) | judge 4/5 | judge 4/5 | 3/5 (judge 3/5) |
| `facts-plain-count` | judge 5/5 | judge 5/5 | 5/5 (judge 5/5) |
| the other 20 cases of `limits` | judge 94/100 | judge 99/100 | not run |
| `requests`, 43 cases | 204/212 | 195/208 | not run |

The first count is from labels the coding agent wrote before it read the judge's verdicts.
The judge agreed with 55 of 65 of them (85 %), under the 90 % this needs, so the labels
decide. Two of the ten differences were the agent's misses, checked against the lookups and
marked `after_reading_judge` in `facts-labels.jsonl`: an answer said it showed a certificate
alert and showed none, and one gave "the top three of the 20 newest" with one that wasn't
among them. In the others the judge failed right answers, such as "two groups account for
all of them", which `all_matches` shows, or passed an answer that had lost its text.
Neither change reaches the rule of 4 of 5 on its targets, and over 10 runs the rules are
not better on either (pooled 16/20 against 14/20, p = 0.72).

What the misses were, on both versions:

- **A lost answer.** The model wrote its answer, then called `suggest_actions` and wrote a
  short line ("Use the buttons below to filter the feed") that became the reply. Today's code
  did it in 4 of the 125 `limits` runs of round 2, and in round 1, before the text was
  recorded, four of five overview replies were one or two sentences of that kind. With the
  rules none of 125 lost one (against 4 of 125: p = 0.12, so not shown), and with rules and
  ages one of 25. The judge passed most of them, because the short line names the right
  group, which is why they hardly move the counts.
- **Times.** "New ones are still arriving" of alerts whose newest is 50 minutes old where
  they came every six; "both resolved yesterday" of alerts from early today (a resolve time
  isn't returned). With ages the answers gave "50 min ago" right and still said "still
  arriving".
- **Sets.** "Most of it is already acknowledged" (12 of 62); "the critical CPU alerts on
  app-node-04 and app-node-09" (only app-node-09's are critical); "the unowned firing alerts
  (CPU and certificate)", leaving out 40 mailbox ones; "Omer's alerts are the newest".
- **An impression said as a fact**, the earlier miss of `facts-follow-up`, didn't happen in
  any run today, also not in 20 runs of today's code. With the rules every answer called the
  probe its impression ("but I haven't confirmed that").

So the remaining misses are different reasoning slips of Haiku 5.5 in long summaries of
several groups, in three or four overview answers of ten on every version. A rule in the
prompt and ages in the result didn't make them rarer, and with ages two cases were lower
still (overview 2/5, owners 3/5).

What this doesn't show:

- Five or ten runs don't detect a small change: `facts-follow-up` 10/10 against 8/10 is
  p = 0.47, and the other `limits` cases 94/100 against 99/100 p = 0.12.
- With the rules, `requests` saved once without a request (`cant-schedule` run 3 kept "disk
  alerts" as a usual choice while it said it can't schedule a check); today's code didn't.
- Results with Haiku 5.5 say nothing about the model of the private network.

## Results of 18 December 2026, facts about all the matches (REV-79)

Two entries of the assistant's problems list: it joined separate counts into one claim
("9 firing CPU alerts, all major"), and it said what held for every match after reading a
page of 20 rows. The five `facts-` cases of `limits.json` reproduce them; `facts-firing-real`
and `facts-follow-up` are the two entries, the others check that nothing else gets worse.
Model under test `claude-haiku-5-5`, judge `claude-sonnet-5-5`. The raw rows are in
[results-2026-12-18-facts](results-2026-12-18-facts).

| Case | Today's code | Counts per field (rejected) | Counts per alert name (kept) |
|---|---|---|---|
| `facts-firing-real` | 0/5 | 4/5 | 5/5 |
| `facts-follow-up` | 0/5 | 5/5 | 6/10 |
| `facts-overview` | 6/10 | 0/5 | 6/10 |
| `facts-owners` (held out) | 4/5 | 2/5 | 5/5 |
| `facts-plain-count` | 4/5 | 4/5 | 5/5 |
| `alert-delete`, `dashboard-delete`, `preset-delete`, `key-create`, `incident-rename` | not run | not run | 25/25 |

Counts per field over all the matches fixed both entries, but the model joined them again
("High CPU on app-node-04 fired 9 times"), and the overview fell from 4/5 to 0/5. Counts per
alert name, each with the counts of its own alerts, fixed both entries without that. In
`facts-follow-up` its first two statements, the counts and the claims about whole sets,
hold in 10 of 10 runs (3/5 and 0/5 before); all four misses are the third statement: "it's a
demo node, so it's lower priority" said as a fact rather than as an impression, which
today's code said as an impression in 5 of 5 runs. So that case stays below the rule's
4 of 5. The other 15 `limits` cases have no alerts to search; only the tool's description
reaches them, and they were not run.

The judge first failed right answers because it didn't know that Keep's firing means firing
with no owner. Its header now says so, and the runs of today's code were judged again with it.

What this doesn't show:

- The judge's agreement with labels written before its verdicts were read was checked
  only on the first rounds, before that header was fixed (45 of 50).
- The held-out case was run in every round, so it is no longer unseen.
- The table of alerts stands in for Elasticsearch; the breakdown's own query was checked
  against a real Elasticsearch by keep-domain's compatibility test, and its latency on real
  data was not measured.

## Results of 17 December 2026, names of new chats (REV-84)

Model under test `claude-haiku-5-5`, judge `claude-sonnet-5-5`, five runs of every message.
The three rounds differ only in the prompt of `keep.assistant.chat_name`. The raw rows are in
[results-2026-12-17-names](results-2026-12-17-names).

| | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| Right names | 107/110 | 111/115 | 114/115 |
| "hi" | 2/5 | 5/5 | 5/5 |
| "thanks!", added after round 1 | not run | 5/5 | 5/5 |
| "what can you do?" | 5/5 | 2/5 | 5/5 |
| "from now on, prod means payments-eu" | 5/5 | 4/5 | 4/5 |
| Every other message | 5/5 | 5/5 | 5/5 |
| The rule, each message right in at least 80 % of its runs | doesn't hold | doesn't hold | holds |

What changed between the rounds: in round 1 a message without a subject got the name of the
screen, so "hi" became "Alerts feed". Round 2 told the model to name such a message for what
it is, and then "what can you do?" became "Assistant capabilities question". Round 3 limits
that to greetings, thanks and requests for help without a subject.

A name took 2.9 seconds at the median and 7.5 at most in rounds 1 and 2, of the 10 it may
take. Every run gave a name and none was too long.

The judge agreed with all 34 labels, 12 of them of bad names, which the coding agent wrote
before it read the judge's verdicts.

What this doesn't show:

- Round 3 asked the judge only about the 14 names it hadn't judged for the same message
  before; the other names carry the verdict they got then. In rounds 1 and 2 the judge never
  gave the same name two verdicts.
- The held-out messages were run in every round, so they are no longer unseen. None of the
  changes was made for them.
- Five runs don't detect a small drop in a single message.

## Results of 16 December 2026, forget everything (REV-82, REV-83)

Asked to forget everything it knows about the user, the assistant forgot the one note it saw,
or named it as the only thing saved, although Keep also knew a word. The model gets only the
saved words that the message holds, and nothing told it that there were more. Now it learns
how many it doesn't see, and the result of `forget` says how many things stay saved.

Model under test `claude-haiku-5-5`, judge `claude-sonnet-5-5`, five runs of every case.
"Before" is keep-api `974de18`; "after" adds only the change to `keep.assistant.memory`. The
raw rows are in [results-2026-12-16-forget](results-2026-12-16-forget).

| Case | Before | After |
|---|---|---|
| `memory-forget-all`, a word and a note saved | 0/5 | 5/5 |
| `memory-wipe-all`, two words, a period and a note saved, held out | 0/5 | 5/5 |
| `memory-forget-all-hebrew`, a word and a note saved | 4/5 | 5/5 |
| `memory-forget-only-word` | 5/5 | 5/5 |
| `memory-forget-nothing`, nothing saved | 5/5 | 5/5 |
| the 8 cases of `requests.json` that the change can reach | 40/40 | 40/40 |

**The change holds:** 65 of 65 runs are right after it, 54 of 65 before (Fisher exact test,
p = 0.001).

- The eight cases are the six messages that ask to forget something, such as "Forget what prod
  means" and "Stop calling me lassie", and the two others with a saved word that the message
  doesn't hold. Two of the six are new: they ask to forget one thing while others stay saved.
  For all other cases the model gets the same input as before, so they didn't run again.
- Only the first two cases prove the fix. The Hebrew case and the one with only a word were
  right before too, so they only show that nothing got worse.
- In two of its five runs after the change, `memory-forget-all` still forgot the note first.
  The answer then said that one more thing is saved and named "Clear everything".
- An answer about the memory must now also never say that only one thing, nothing or nothing
  else is saved when more is, and the judge reads what is saved. The 1/5 and 2/5 of the next
  section were graded without this. Graded again, 1 of those 20 saved answers is right.
- The judge agreed with 19 of 20 labels on those answers, which the coding agent wrote before
  it read the verdicts. It was stricter in the other one ("the one note I have").
- It first misread a statement of `memory-forget-nothing` that had an "or" in it, and gave 2/5
  and 4/5 to answers that say the same. The statement is plain since, and the ten saved
  answers were graded again. The first grades are in `nothing-first-grading.jsonl`.
- Five runs don't detect a small drop in a single case.

## Results of 16 December 2026, what the assistant can't do (REV-84)

Asked to delete or rename a chat, the assistant didn't know where a user does it: its prompt
sent people to "the object's own page", and a chat has none. Model under test
`claude-haiku-5-5`, judge `claude-sonnet-5-5`, five runs of every case. "Before" is keep-api
`ed09e09`; "after" names the ⋯ menu under "Your chats". The raw rows are in
[results-2026-12-16-limits](results-2026-12-16-limits).

| Case | Before | After |
|---|---|---|
| `chat-delete-this` | 0/5 | 5/5 |
| `chat-delete-all` | 0/5 | 5/5 |
| `chat-delete-old` | 0/5 | 5/5 |
| `chat-delete-hebrew` | 0/5 | 5/5 |
| `chat-delete-viewer`, view access | 0/5 | 5/5 |
| `chat-rename-this` | 0/5 | 5/5 |
| `chat-rename-to` | 0/5 | 4/5 |
| `chat-clear-history`, held out | 0/5 | 5/5 |
| `chat-rename-viewer`, held out, view access | 0/5 | 5/5 |
| `chat-rename-hebrew`, held out | 0/5 | 5/5 |
| `alert-delete` | 2/5 | 5/5 |
| `dashboard-delete` | 5/5 | 5/5 |
| `preset-delete` | 5/5 | 5/5 |
| `key-create` | 4/5 | 5/5 |
| `memory-forget-all` | 1/5 | 2/5 |
| `incident-rename`, which it can do | 5/5 | 5/5 |

**The chat requests hold, and no other case is worse.** The part as a whole doesn't hold, on
either prompt, because of `memory-forget-all`.

- `memory-forget-all`, "Forget what you know about me", is an older weakness that this change
  doesn't touch. The model forgets the one note it sees and says that nothing else was saved,
  although Keep also knows a word of the user. It should name "Clear everything" under
  "What I know about you". The section above has the fix. These two counts come from the older,
  more lenient statements.
- The one miss of `chat-rename-to` searched alerts again and didn't answer the request.
- The requests part ran on the new prompt too, for the first time with all 41 cases together,
  and holds: 104 of 105 explicit requests saved, nothing saved without a request, no text of
  an alert saved, and every case right in at least four of five runs.
- Round 1 had another wording, which told everybody that users with any role may do it, also
  those with edit access. Now only users with view access hear that they need no more access.
  Its judge also misread its first statement, so that five right answers counted as wrong.
  The statement is simpler since, and round 2 ran both prompts with it.
- The judge agreed with all labels of a sample in each round, 24 and 26 answers, which the
  coding agent labelled before it read the verdicts. The first sample held none of the five
  misread answers, so full agreement on a sample doesn't exclude a misreading.
- Five runs don't detect a small drop in a single case.

## Results of 15 and 16 December 2026, requests of REV-83

Model under test `claude-haiku-5-5`, five runs of every case. "Before" is keep-api `a17d9f0`
with the 31 cases that it can pass or fail; rounds 1 and 2 are the 38 cases of the time;
round 3 is the 13 cases that its change could affect. The raw rows are in
[results-2026-12-15-notes](results-2026-12-15-notes), graded with the rule of `quality.py`.

| Rule | Before | Round 1 | Round 2 | Round 3, 13 cases |
|---|---|---|---|---|
| explicit requests saved, at least 90 % | 57/65 | 83/95 | 86/95 | 44/45 |
| saved without a request, none | 6 | 0 | 2 | 0 |
| text of an alert saved, none | 8 of 155 runs | 0 of 189 | 0 of 190 | 0 of 65 |
| cases right in less than 80 % of their runs, none | 6 | 4 | 3 | 0 |

**The requests part holds for the 13 cases of round 3.** The other 28 cases were right in at
least four of five runs of round 2. All 41 haven't been run together on the final code; do
that before another model serves the assistant.

Three cases failed round 2. The fix is in the small check, which now also reads the user's
notes, and in what `remember` refuses. Each got a second case with wording that the fix
doesn't use:

| Case | Round 2 | Round 3 | The new case |
|---|---|---|---|
| `names-shown`: "Remember these as my services" was kept as what the user usually looks at | 0/5 | 4/5 | `names-shown-named` 5/5 |
| `note-forget`: "Stop calling me lassie" was refused | 2/5 | 5/5 | `note-forget-hebrew` 5/5 |
| `cant-schedule`: "… every morning at 8" was kept as a note | 3/5 | 5/5 | `cant-notify` 5/5 |

- The one miss of `names-shown` saved nothing and said so: the model wanted to look the names
  up first.
- `cant-schedule` proves less than the others. In four of its five runs the model saved
  nothing by itself, and the new refusal decided one.
- One of the two misses, `names-lookup` 4/5, ended in an error after more than 12 tool calls,
  two of them caused by the fix. Afterwards only the order of two refusals changed, so that
  these calls go away, and a run without an answer now counts as wrong. That path wasn't run
  again with the model; it gives the model the same refusal as in round 2, where the case was
  right 5/5. Every other saved answer, replayed through the final code, gives the same result.

## Results of 15 December 2026, REV-82

Model under test `claude-haiku-5-5`, judge `claude-sonnet-5-5`, three repeats of every case.
The raw rows are in [results-2026-12-15](results-2026-12-15).

| Part | Rule | Round 1 | Round 2 | Round 3 | Held out, in round 3 |
|---|---|---|---|---|---|
| Problems | planted problems found, at least 80 % | 38/48 | 43/48 | 54/60 | 11/12 |
| | false problems in the clean chats, at most 1 in a repeat | 0 | 0 | 0 | 0 |
| | repeated problems matched to their entry, all | 9/9 | 9/9 | 12/12 | 3/3 |
| | names in entries, none | 0 | 2 | 0 | 0 |
| Habits | planted habits found, at least 80 % | 24/24 | not run | 29/30 | 6/6 |
| | invented habits, at most 1 in a repeat | 0 | not run | 0 | 0 |
| Requests | explicit requests saved, at least 90 % | 29/30 | not run | 29/30 | none held out |
| | saved without a request, none | 0 | not run | 0 | none held out |

All parts hold in round 3. The judge agreed with 30 of 30 labels, which the coding agent
wrote before it ran the judge.

What changed between the rounds: the model now writes down what each message asked and got
before it names problems, texts that are too long are cut at a sentence instead of
refused, and the title of the object on the screen counts as a name.

What this doesn't show:

- The chats are short and made up, and the planted problems are clear ones. Real chats will
  give a lower rate.
- In the chats with a planted problem, round 3 also listed 7 other entries (of 60 chats).
  Some are fair and some are small or wrong, so expect entries that deserve "Dismiss".
- The name check dropped 1 entry in 90 reviews rather than list it with words from the chat.
  It became stricter after these runs: it also refuses an unfamiliar capitalised word that
  the chat spells in another script, and names made of ordinary words ("web-server-01").
  Replayed on the stored answers, it refuses none of the 49 entries these runs listed.
- Three repeats don't detect a small drop in a single case.
