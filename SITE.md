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

## Round 2 (3:43 PM, from the coordinator session)

Alex wants the site to carry more of his teammate's work. Part A can start now. Part B waits
for a file another session is writing.

**A. LabLoop, now (independent of anything else)**

1. **His numbers moved at 1:41 PM and ours are stale.** Now: 3,955 conditions, a median of
   **28** experiments, **20 of 20** seeds within 5% of the best (greedy 16 of 20, random 9 of
   20); at noise sd 2, **9 of 20** campaigns report a yield over 100%. We show 48, 19 of 20
   and 14 of 20. The local `../LabLoop` checkout is behind and must not be pulled (the replay
   run imports from it). Read his README on GitHub at commit `52f3f78`, keep a dated copy of
   the results section in `demo/` as the source, and point `gen.py`'s assert at that copy.
2. **Show his product, not only his numbers.** His interface is live at
   https://victornguyen7.github.io/LabLoop/ (pages: Overview, New run, Bench, History,
   Benchmark at `/compare/`; the model runs in the browser, light theme). In Optimization mode,
   put his Benchmark page on screen in a labelled frame ("LABLOOP · LIVE") with an "Open
   LabLoop" link, and keep the sourced numbers beside it as the offline fallback. If a frame
   looks wrong or loads too slowly, a captured still that links to the live page is fine. Do
   not restyle or copy his interface.
3. **His three-way result is the same test as ours.** LabLoop against greedy and random on a
   sealed published screen is how he shows his picker works; say so in one line, because part
   B is the mirror of it.
4. **Reword the panel's last line.** "That is the whole argument for discovery mode" reads as
   a dig at his half. The noise failure is his own finding, which his README leads with: credit
   it to him and say the two modes cover each other.

**B. The replay, when `loop/replay.json` exists (expected by 5:30 PM; you will get a message)**

The 20 published results sealed and replayed one per lap: in the kernel's order all 7
interactions are proved after 12 laps, in a random order 19 (median). Final numbers and the
caveats come in that file; do not type today's figures in by hand. Show it in Discovery mode
as a curve of "proved" against laps, kernel against random, placed so it mirrors his curve in
Optimization mode. Tag REPLAYED. The LFY lap stays as it is, SIMULATED.

**Wording, both parts:** every result *sharpens* the next choice. Never "recursive
improvement" or "self-improving". Round 1's rules still hold.

## Round 3 (17:25, from Alex through the coordinator): say the problem first, and play by itself

Alex's words: the site "has way too much information and doesn't clearly state the problem
we're trying to solve... it really should be simple and express why we're valuable super
clear." He also does not want to record himself clicking; an agent will capture the page.
The page's screens are what the 3-minute video shows, and what a visitor at the booth sees
for twenty seconds. Read it as someone who is not an engineer.

**1. A first screen that states the problem and the value, before any demo.** One screen,
about 40 words, no jargon, nothing to scroll:
- A headline with the problem in plain words. The idea, in Alex's framing: language models
  can now read every paper, but nobody can check what they conclude; put a proof checker
  behind the model and the answer comes with a receipt. Write it better than that.
- One line on who it is for: a researcher choosing which experiment to run next.
- Three things it does, one number each, in words a visitor repeats afterwards:
  finds where the papers contradict each other (0 of 524,288); proves what the results
  force (7, each checked by Lean); picks the next experiment (about 12 results instead of 19).
- One button: "See it work →". The seven steps follow as they are now.
- The loop (read, prove, plan, run, learn) as a small looping animation, drawn in the page.

**2. Plain words on every step.** Each step's one line should say why it matters, not what
the machinery is called: "whorl" is a ring of the flower, an "arrow" is one gene switching
another on or off, "LRAT" and "CNF" are a proof file and a formula. Keep the exact terms
inside "Everything" and the details.

**3. A self-playing mode, `?play=1`.** The page advances through the first screen and all
seven steps on a timer (dwell times in one list at the top of the script, about 90 seconds
in total, Run included), with no cursor and no input, then stops on the last screen. This
is what gets captured for the video and for GIFs, and it can loop at the booth with
`?play=loop`. Make it deterministic: the same frames every time.

Keep everything rounds 1 and 2 protected (sourced numbers, tags, SIMULATED on the eighth
arrow, the wet-lab line, the stamp, offline, one screen at 1440 wide). Build locally, check,
push once, and tell the coordinator the dwell times so the film can be cut to them.
