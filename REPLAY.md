# Replay brief: the 20 published results through the whole loop (written 3:30 PM, 19 Dec, by the coordinator session)

You are taking over `loop/` as its only writer. Freeze is 11:59 PM tonight; **stop at 5:30 PM**
whatever state you are in and report. No subagents, no workflows. Alex is tired: your final
report to him is six lines at most.

## What exists (read these first, do not redo them)

- `loop/replay.py` and `loop/replay_report.txt`: the test this brief extends. The 20 published
  results are sealed and revealed one per lap. In the kernel's order all 7 interactions are
  proved after **12** laps; a random order takes **19** (median of 20 seeds, best 10, worst 20).
  It talks to the kernel only. 2.5 minutes.
- `loop/run.py`: one lap through LabLoop's `Campaign`, its bench plan and record, then a Lean
  certificate for what is newly proved. Copy its LabLoop and `certify` wiring. Keep it working.
- `LOOP.md` (how the pieces fit), `AGENTS.md` (rules, run times), `README.md`.

## The job

Make the replay run through LabLoop, lap by lap, and write one data file the site, the film
and the deck can read.

1. **A lap is one published experiment** (a genotype in a whorl) **and one plate column:** one
   well per gene that experiment reads (1 to 4), plus LabLoop's blank and reference. 45 wells
   over 20 laps. The pool is a `ConditionSpace` of those 45 rows (genotype, whorl, readout).
2. **The oracle** is a subclass of `labloop.oracle.Oracle` holding the published readouts with
   their PMIDs and sentences. `run()` is the only way to a value; `calls` counts wells. The
   picker may see an experiment's conditions and which genes it reads, never the values. Five
   experiments also carry a "not both on" result (`final_not_all`): reveal it with the lap and
   record it as a note, it is not a well.
3. **The picker** is `score()` in `replay.py`, unchanged. Each lap: score the sealed
   experiments, hand the best one's rows to `Campaign.observe()` as a `Suggestion` (predicted
   = share of sampled networks that say ON), print the bench plan, switch that result on in
   the solver, list what is proved.
4. **A certificate at the lap where each interaction is first proved,** from only the results
   revealed so far (`certify.solve`, `certify.lean`, as in `run.py`), into `loop/cert_replay/`.
5. **The baseline** is the same loop with a random pick. Use 100 seeds, it is cheap.

## Files to write (others read these by path)

- `loop/replay.json`: the single source for the site, film and deck. Kernel order, lap by lap
  (experiment, wells with predicted and measured, PMIDs, proved so far, newly proved with its
  certificate files); the random curve (mean per lap, median, best, worst, how often random
  matched or beat the kernel); seeds; sample size; and the caveats below as text.
- `loop/replay_report.txt`: the same in plain lines. `loop/replay_history.csv`: LabLoop's
  `Campaign.history()`. `loop/replay_bench_plans.txt`: every lap's sheet.

## Rules

- **Do not tune the picker against this test.** If you must change `score()`, say why and
  report the old and the new number. One honest run beats a better-looking one.
- **These caveats go in the report and in `replay.json`:** only the order is tested, since the
  model space was built knowing all 20 results; the kernel's order proves nothing in its first
  laps, where random does a little; one case of 20 experiments; the picker scores on the first
  100 fitting networks the solver finds, not a uniform sample.
- Every result in the replay is REPLAYED with its PMID. Nothing is simulated here. The LFY
  knockout lap in `run.py` stays SIMULATED and separate: in the story it is the experiment the
  loop asks for after the replay, the one nobody in these papers ran.
- Keep the names the site, film and deck use: the papers are "lap 0", the LFY run is "lap 1".
  Call this "the replay", not laps of that story.
- Wording: every result *sharpens* the next choice. Never "recursive improvement".
- Read-only: `kernel/`, `demo/`, `deck/`, `video/` and `../LabLoop` (do not pull or edit it;
  import from `../LabLoop/src`). Use `loop/.venv`; install nowhere else.
- Long runs: `-u`, output to a file, never piped through `tail`. Check no other job is
  running before you start one that takes minutes.
- Commit only `loop/` paths. Push if your session allows it; if not, say so.

## Only if the above is done before 5:00 PM

- Networks left after each lap in the kernel's order (`kernel.count` with its cap; show
  "100,000+" above it). This is what the picker really optimises and explains its slow start.
- `loop/flower_campaign.json` in the shape LabLoop's interface reads. Its code moved today:
  read `frontend/lib/types.ts` on github.com/victornguyen7/LabLoop, not the local checkout.

## Done means

`replay.py` runs end to end from `loop/.venv`, asserts that every order ends at the same 7,
the four files exist, each newly proved interaction has a Lean-checked certificate, and the
numbers in `replay.json` and `replay_report.txt` agree. Then send one message to the session
named "Lighthouse HANDOFF.md figures" with the headline numbers and the file list, so it can
brief the site, film and deck sessions.
