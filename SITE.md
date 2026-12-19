# Site brief, round 2: one loop with LabLoop (written 2:05 PM, 19 Dec, by the second-opinion session)

For the session that owns `demo/` (the website, not the film). The demo page becomes the site
for the combined project. Keep everything
it does now and put the loop around it. Live at https://alex-lop.github.io/helloworld-print/demo/.

## What changes

1. **Loop strip** across the top, replacing PAPERS → AGENT READS → SOLVER → LEAN. Six stations:
   `QUESTION · READ · PROVE · PLAN · RUN · LEARN`. READ, PROVE and LEARN are red
   (HelloWorld("print")); PLAN and RUN are blue `#4c8dff` (LabLoop). The current step's
   station is lit and a click on a station jumps to its first step. This is the README
   diagram used as navigation. Title: `HelloWorld("print") × LabLoop`.
2. **Step 5** keeps the ranking (LFY knockout on top, 44,202 / 44,202) and gains one button,
   "Send to LabLoop". On the network, LFY → AP1 is grey and tagged CLAIMED: five sentences
   say it, no result tests it.
3. **New step 6, Plan (LabLoop).** The picked line moves into a plate column of eight wells:
   A1 the sample, G1 the blank, H1 the reference. Beside it, LabLoop's own sheet, word for
   word from `loop/bench_plan_round1.txt`. Tag: PLANNED BY LABLOOP.
4. **New step 7, Run and learn.** A sealed door with one button, "Run". The readout is AP1
   off, tagged SIMULATED (one hidden network that fits all 20 results). Then the record row
   from `loop/history.csv`, the count 88,404 → 44,202, and LFY → AP1 turning red as an eighth
   arrow with its certificate `loop/cert/LFY_AP1.cnf`. The strip's marker returns to READ.
5. **Mode switch** at PLAN: `Discovery | Optimization`. Optimization shows one fixed panel,
   LabLoop on reaction yields: 3,955 conditions, a median of 48 experiments to get within 5%
   of the best, 19 of 20 runs; at noise sd 2, 14 of 20 runs report a yield over 100%. Tag:
   LABLOOP'S RESULT, with a link to github.com/victornguyen7/LabLoop. Source:
   `../LabLoop/README.md`, "Results". Copy the numbers, do not recompute them.
6. **Bottom line** becomes: "Nothing here was run in a wet lab. Every result is quoted from a
   paper or simulated, and says which."

## Rules

- `demo/gen.py` reads `loop/lap1.json` and asserts what the page shows: the pick is the top of
  the kernel's ranking, 88,404 → 44,202, proved 7 → 8, and `certify.lean` passes on
  `loop/cert/LFY_AP1`. Nothing typed in by hand.
- **The eighth arrow rests on a simulated result.** It never appears without its SIMULATED
  tag, and the headline stays "7 proved from the papers".
- Read-only: `loop/`, `kernel/`, `../LabLoop`. If the lap needs to change, ask for
  `loop/run.py` to be rerun.
- Still one screen at 1440×900 and 1920×1080, still works offline.
- Pages serves `main`. When `gen.py` passes: update the artifact, then commit only `demo/`
  paths and push.

## Done means

Steps 1 to 7 play from a cold open, the strip follows them, the mode switch works, `gen.py`
passes, and the live page shows it.
