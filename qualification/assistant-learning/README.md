# Quality of the assistant's learning

Measures how well a model does the three jobs of REV-82 and REV-83 that code can't check:
finding problems in chats, learning a user's habits and saving what a user explicitly asks
to remember (`spec-assistant.md` 13 to 15). It runs the review service's own calls
and the assistant's own turn on made-up people, systems and chats. It needs no database and
changes nothing in Keep.

| File | Holds |
|---|---|
| `chats.json` | 30 chats: 20 with one planted problem, 10 without; 6 are held out of prompt tuning |
| `users.json` | 15 users: 10 with one planted habit, 5 without; 3 are held out |
| `requests.json` | 41 messages: 21 ask to remember or forget something, 20 must save nothing, such as a request to remember what an alert says |
| `judge.json` | 30 labelled pairs that check the judge |
| `quality.py` | Runs the parts, counts and applies the rule in its first lines |

## Run it

Run it again after a change to the prompts in `keep.assistant.problems`, `habits` or
`prompt`, and before another model serves the assistant, such as the one in the private
network. Set the same `KEEP_ASSISTANT_*` variables as the Product API, put `keep-api`,
`keep-domain` and `keep-contracts` on the Python path (the workspace's environment does),
and run from this folder:

```powershell
python quality.py judge --runs 1 --out $env:TEMP\quality
python quality.py problems habits --runs 3 --held-out --out $env:TEMP\quality
python quality.py requests --runs 5 --out $env:TEMP\quality
```

The requests part also fails when one case is right in less than 80 % of its runs, so that a
kind of request that never works can't hide in the total.

A judge decides whether an entry describes the planted problem. It is the model under test
unless `--judge-model` names another model of the same endpoint. When the `judge` part
doesn't hold, read the entries in `problems.jsonl` yourself instead of its counts.

The address and the key are never printed or written. The exit code is 1 when a part
doesn't hold.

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
