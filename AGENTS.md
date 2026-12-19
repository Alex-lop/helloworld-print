# For agents working in this repo

Read `README.md` first for what the project is and what it found.

## Rules

- **One writer per folder** (`kernel/`, `demo/`, `animation/`, `deck/`). Separate sessions own
  each. Do not rename, move or reshape files in a folder you do not own — other agents read
  them by path.
- **Numbers on a slide need a source file.** Every figure in `README.md` names one. If you
  change a number, change it in the file it comes from, then in the README, then tell the deck
  owner. Do not restate a number you have not read from a file in this repo.
- **Do not claim "an AI cannot do this".** It was tested and it is false at this size
  (`kernel/notools_report.txt`). The claim is checkability.
- Blue text in the deck (`class="todo"`) is filler, not fact.
- No Erdős problem numbers in any pitch material.

## Known stale numbers

Older files and the demo may still show the pre-19-Dec-12:55 figures from a capped rule
encoding. The current ones are in `kernel/exact_report.txt`:

| | Stale | Current |
| --- | --- | --- |
| Networks left | 88,320 | **88,404** |
| Per LFY outcome | 44,160 | **44,202** |
| Valid networks | 33,554,432 | **18,874,368** (a gene cannot both activate and repress one target) |

## Run times, so you do not kill a live job

| Command | Time |
| --- | --- |
| `kernel.py` (self-check) | seconds |
| `kernel.py flower_repaired.json` | ~1 min |
| `kernel.py ... --next` | ~5 min |
| `certify.py` | ~2 min |
| `exact_report.py` | ~6 min |
| `demo/gen.py` | ~40 s warm, ~7 min cold |

Never pipe a long run through `tail` or `sed` — you lose all progress output. Use `-u` and
redirect to a file.

## Gotchas

- `certify.py` writes one folder per run. Two specs certified into the same `--out` overwrite
  same-named files. Always pass `--out`.
- `kernel.count` caps at 100,000 survivors; above that it reports a bound, not a count. Any
  count that goes on a slide gets cross-checked against `exact_report.txt`.
- `--steps` matters: "reachable within N steps" is stricter than "reachable". Before trusting a
  new proved/forbidden claim, re-run with `--steps` doubled.

## If you are here to merge with LabLoop

LabLoop (`../LabLoop`, teammate's repo) chooses the next experiment to improve a measured
number, with a GP and expected improvement, and turns the choice into a plate map with
controls and an audit trail. This repo chooses the next experiment to eliminate hypotheses,
and proves what survives.

**The seam is the loop and the bench plan, not the mathematics.** LabLoop's pool is reaction
conditions with a continuous yield; this repo's is Boolean networks with on/off readouts. A GP
over yields says nothing about logical hypotheses and vice versa — do not try to run one's
model on the other's data.

What does connect:

1. `labloop.policies.suggest(X_pool, observed, y_obs, policy=...) -> Suggestion(idx, reason)`
   is a pure function. `kernel.next_experiments()` has the same shape: it ranks experiments by
   how evenly the two outcomes split the surviving networks. It drops in as a new `policy=`
   beside `labloop` / `greedy` / `random`.
2. `labloop.benchplan.bench_plan()` is the execution layer this repo lacks. Our output dies as
   a line of text ("knock out LFY, read AP1 in whorl 1"); theirs becomes wells, controls and a
   printable sheet.
3. Both are built on one sealed boundary: their `Oracle.run()` is the only legal way to learn
   an outcome; our reader keeps a finding only if its sentence is in the abstract verbatim.
4. Their measured failure mode is the argument for ours: at plate noise sd 2, 14 of 20 of
   their campaigns report a physically impossible yield, because the best *measured* well wins.
   A yield can be fooled by luck. A hypothesis eliminated by a certified contradiction cannot.

The smallest build that makes these one project: a `ConditionSpace` over the 20 flower
experiments, run through their `Campaign` with our ranking as the policy, so the LFY knockout
comes out of *their* planner as a plate. One screen, one loop, two objectives.
