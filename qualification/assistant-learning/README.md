# Quality of the assistant's learning

Measures how well a model does the three jobs of REV-82 that code can't check: finding
problems in chats, learning a user's habits and saving what a user explicitly asks to
remember (`spec-assistant.md` 13 to 15, plan A15). It runs the review service's own calls
and the assistant's own turn on made-up people, systems and chats. It needs no database and
changes nothing in Keep.

| File | Holds |
|---|---|
| `chats.json` | 30 chats: 20 with one planted problem, 10 without; 6 are held out of prompt tuning |
| `users.json` | 15 users: 10 with one planted habit, 5 without; 3 are held out |
| `requests.json` | 20 messages: 10 ask to remember, 10 only look like it |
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
python quality.py problems habits requests --runs 3 --held-out --out $env:TEMP\quality
```

A judge decides whether an entry describes the planted problem. It is the model under test
unless `--judge-model` names another model of the same endpoint. When the `judge` part
doesn't hold, read the entries in `problems.jsonl` yourself instead of its counts.

The address and the key are never printed or written. The exit code is 1 when a part
doesn't hold.

## Results of 15 December 2026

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
