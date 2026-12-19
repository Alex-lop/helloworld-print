# Video brief: one loop, two tools (written 1:30 PM, 19 Dec, by the second-opinion session)

For the agent that makes the film. It replaces the earlier 2-minute outline, which covered
HelloWorld("print") alone. Freeze is 11:59 PM tonight. Aim for a full rough cut by 7 PM so
there is time for one round of notes.

## The one idea

Two tools make one loop: **read → prove → plan → run → learn.** HelloWorld("print") reads
the papers and proves what they already settle. LabLoop plans the next experiment and keeps
the record. A viewer should be able to say afterwards: "it reads the papers, proves what is
known, plans the experiment for what is not, and every step leaves a receipt."

The loop is the diagram in `README.md` ("One loop with LabLoop"). Red is HelloWorld("print"),
blue is LabLoop, in the film as in the diagram.

## Three things that never leave the frame

1. **The ring.** The loop drawn as five stations: READ, PROVE (red), PLAN, RUN (blue), LEARN
   (where blue hands back to red). A marker shows where we are. One lap = one experiment.
2. **The field.** Centre stage, a grid of dots. Each dot is something still possible: a gene
   network in discovery mode, a reaction condition in optimization mode. The real count sits
   above it. Dots are drawn to scale and the scale is printed ("1 dot = 3,600 networks").
3. **The tray.** A strip along the bottom. Each station drops one receipt into it: a quoted
   sentence with its PMID, a certificate with `check = true`, a bench plan, a result record.
   In the last scene the tray becomes the report.

## The shot that matters most

Scenes 5 and 6, one continuous move with no cut: the line "knock out LFY, read AP1 in whorl 1"
lifts out of the solver's ranking, crosses from the red side to the blue side, lands in a
well of LabLoop's plate map, controls appear beside it, the result comes back around the
ring, and half the field goes dark. That is the whole product in fifteen seconds. Build it
first and spend the polish here.

## Scenes (2:34)

**1. The zero · 0:00–0:13.** Black. A flower drawn as four rings (sepals, petals, stamens,
carpels: whorls 1 to 4, labelled, because the film says "whorl" later). Paper titles fall
into it. The count of networks that fit runs 524,288 → **0**, in red, full height.
> Three hundred papers on how a flower is built. Put their claims together and they fit zero
> possible gene networks. This is how we caught that, proved it, and planned the next experiment.

**2. The loop · 0:13–0:26.** The zero shrinks to the centre. The README diagram folds into
the ring, station by station. Title: `HelloWorld("print") × LabLoop`.
> Two tools, one loop. HelloWorld print reads the papers and proves what they already settle.
> LabLoop plans the next experiment and keeps the record. Every step leaves something you can check.

**3. Read · 0:26–0:41.** Marker at READ. A real abstract (PMID 11058164, LEUNIG); one sentence
lights up and becomes a fact card (*lug* mutant, whorl 2, AG on). A rejected finding is struck
through with its reason. Counter 300 → 165 → 128. Receipt 1: the sentence and its PMID.
> An agent reads each abstract and keeps a fact only if its sentence is there word for word
> and a second model agrees. Three hundred abstracts. One hundred twenty-eight facts kept,
> thirty-seven thrown out, each with its reason.

**4. Prove · 0:41–1:17.** Marker at PROVE. The field holds 524,288 dots and every one goes
dark; four results flash (wild type whorls 3 and 4, *superman* whorls 1 and 4). Six dashed
arrows appear on the gene network, AG → AP3 outlined. The field refills to 18,874,368 and
drains to 88,404. Seven arrows turn red. Cut to the real terminal: `./leancheck
cert/LUG_AG.cnf cert/LUG_AG.lrat` prints `check = true`; with `cert/AP2_AG.lrat` it prints
`check = false`. Receipt 2: the certificate.
> Every dot is one possible wiring of eleven genes. Keep only the arrows the papers claim, and
> nothing fits: four results clash. The solver finds the six single arrows that would each
> repair it. One of them, AG switching on AP3, is in the published 2004 model, though no
> abstract we read says so. Allow the six, and eighty-eight thousand four hundred and four
> networks are left out of nineteen million. Seven arrows are in every one of them. Each comes
> with a proof that Lean's checker replays. Hand it the wrong proof and it says false.

**5. Plan: the handoff · 1:17–1:42.** Marker crosses from red to blue. On the network,
LFY → AP1 is tagged CLAIMED, grey, not red. The ranking appears with its split bars (50.0%,
43.8%, 6.3%). The top line lifts out and lands in a well of LabLoop's plate map; the blank
and the reference well appear on their own; the sheet prints. Receipt 3: the bench plan.
> Which experiment next? The papers say LFY switches on AP1, but to the solver that is a
> claim, not yet a result. So it asks for the experiment: knock out LFY, read AP1 in whorl
> one. Half the networks say on, half say off. LabLoop turns that line into a bench plan:
> the sample, a blank, a reference, and a record waiting for the result.

**6. Run and learn · 1:42–1:58.** Marker through RUN and LEARN, back to READ. The oracle is
a sealed door, tagged SIMULATED. The readout drops into the well; the record stamps predicted
against measured. The result travels the ring as a new fact card carrying its source (plate,
well, time). The field goes 88,404 → 44,202. Receipt 4: the record. If the multi-round run
exists (see "The join"), fast-forward more laps: the count falls each lap, with a thin grey
line for the random picker.
> The result comes back through one sealed door and becomes a new fact, with its well and its
> time. Forty-four thousand two hundred and two networks go dark. Then around again.

*Better, if the builder confirms it:* replay the published result instead of simulating one.
An abstract the reader already read says "In lfy mutants, the onset of AP1 expression is
delayed" (PMID 10368173, 1999). The reader filed that as a claim, because "delayed" is not
on or off. If the builder agrees it is fair to code it as AP1 off at the early stage, tag
the result REPLAYED with its PMID and open the scene with "That experiment was published
in 1999." Then the loop closes on a real result. If not, it stays SIMULATED.

**7. Same loop, other question · 1:58–2:20.** The ring stays. The objective switch from the
diagram flips from discovery to optimization. The dots become LabLoop's 3,955 reaction
conditions (its heatmap). Eight wells light per lap; the best-yield curve climbs past the
random baseline. One card for the noise study.
> Change the question from which explanation is true to which conditions are best, and the
> same loop runs LabLoop's other mode. Three thousand nine hundred fifty-five possible
> reactions. A median of forty-eight experiments to get within five percent of the best, in
> nineteen of twenty runs. It also shows where it fails: with noisy plates, the best measured
> well overstates.

**8. The receipts · 2:20–2:34.** Split screen: "networks left" falling on the left, "best
yield" rising on the right, the ring between them. The tray slides up into one page: PROVED
(7, Lean-checked), OPEN (18 arrows), NEXT, RECORD. End card: repo URL and names.
> Nothing here has been run in a wet lab yet, and the seven proved arrows are textbook. What
> is new is the loop: read, prove, plan, run, learn, with a receipt at every step.

## Numbers, and the file each one comes from

| On screen | Value | Source |
| --- | --- | --- |
| Abstracts, facts kept, rejected | 300, 128, 37 (of 165) | `kernel/abstracts.json`, `findings.json`, `rejected.json` |
| Claimed arrows only | 0 of 524,288 fit; 4 results clash | `kernel/exact_report.txt`, `cert_report.txt` |
| Repairs | 6; the published model has AG → AP3 and fails without it | `kernel/exact_report.txt`, `score_report.txt` |
| Left | 88,404 of 18,874,368 | `kernel/exact_report.txt` |
| Proved, open | 7 Lean-checked, 18 open | `kernel/cert_report.txt` |
| Next experiment | LFY knockout, AP1 in whorl 1: 44,202 / 44,202; then 43.8%, 6.3% | `kernel/flower_next.txt` |
| LFY → AP1 | claimed in 5 sentences from 4 abstracts, left open; none of the 20 experiments perturbs LFY | `kernel/flower_repaired.json`, `score_report.txt` |
| LabLoop | 3,955 conditions; median 48 experiments; 19 of 20 runs; 14 of 20 runs over 100% at noise sd 2 | `../LabLoop/README.md`, "Results" |

`demo/data.js` already carries the kernel's numbers; reuse it. The LabLoop numbers are the
teammate's: copy them from his README, do not recompute them, and have him confirm scene 7.

## The join (scenes 5 and 6 need it; not built as of 1:30 PM)

`LOOP.md` is the full brief, with what was tested. In short, in a new folder `loop/` whose builder
is its only writer (LabLoop's repo is read-only: import it from `../LabLoop/src`):

- **Pool:** the kernel's unobserved experiments (the candidates of `kernel.next_experiments`)
  as a LabLoop `ConditionSpace`.
- **Oracle:** a LabLoop `Oracle` subclass that hides one of the 88,404 surviving networks.
  `run()` is the only way to learn a readout.
- **Picker:** the top of the kernel's ranking, handed to `Campaign.observe()` as a
  `Suggestion(idx, reason=...)`. Baseline: LabLoop's `random` policy.
- **Learn:** each readout goes back into the solver as a new experiment; count what is left.
- **Output:** `loop/loop_report.txt` (networks left per round for both pickers, several seeds
  for random) and round 1 as a bench plan from `labloop.benchplan.bench_plan` and `printable`.
  Ask the teammate what the blank and the reference well should be called for a gene readout.

If `loop/` does not exist when you reach scene 5, show the real ranking and LabLoop's real
plate side by side with the handoff tagged DESIGN. Do not draw output that no program
produced. With `loop/loop_report.txt` in hand, scene 6 gains one line: "After N experiments
one network is left. Picking at random takes M." N and M come from that file or the line is cut.

## Rules

- **Every number comes from a file.** Work as `demo/gen.py` does: `video/gen.py` reads the
  files above and asserts; nothing is typed in by hand.
- **A status tag on every claim:** QUOTED, CLAIMED, REPAIR, LEAN-CHECKED, REPLAYED, SIMULATED,
  DESIGN. Scene 6's result is SIMULATED unless it is replayed from a published result, in
  which case it shows the PMID.
- **It must work with the sound off.** Captions burned in, one line at a time, in the
  narration's words. Booths are loud.
- **Never say or show:** that a model cannot do this (tested, false: `kernel/notools_report.txt`);
  "knowledge graph" (there is none); "discovery" for AG → AP3 (it is a rediscovery); anything
  that implies a wet lab ran; TLA+; Erdős problem numbers. No footage or generated imagery
  of a lab, a robot or a bench.
- The 4-gene animation (49,152 → 360) may appear only if it is labelled as four genes.
- **Look:** the demo's palette (ground `#0d1117`, ink `#ecebe6`, red `#f0503c`, JetBrains
  Mono labels, Space Grotesk headings) plus one blue, `#4c8dff`, for LabLoop's stations.
- **You write only in `video/`.** Everything else is read-only, `../LabLoop` included. Run its
  interface locally (`frontend/`: setup, replay, bench, compare) to capture the plate map,
  the heatmap and the curves.

## Deliverables

- `video/film.html`: the whole film at 1920×1080. `?t=83.5` draws that instant, so it renders
  frame by frame and one scene can be fixed without touching the others.
- `video/film.mp4`: 30 fps, silent, captions in. `ffmpeg` is at `/opt/homebrew/bin/ffmpeg`.
- `video/narration.md`: the lines above with final timecodes, for Alex to record.
- `video/stills/`: one frame per scene.
- **Shorter cuts:** for 2:00, drop the wrong-proof beat in scene 4 and keep only the curve in
  scene 7. For 1:30, also fold scene 3 into scene 2 as a counter.

## Done means

It plays cold from 0:00 to the end card, `video/gen.py` passes, every scene carries its tag,
and scenes 5 and 6 are one unbroken move. Report the file paths. Alex does the upload.
