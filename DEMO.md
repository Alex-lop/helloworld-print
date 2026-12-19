# Demo site brief: HelloWorld("print") (written 12:00 PM, 19 Dec, by the deck session)

One page a judge can click through at the booth, and that reads clearly in a 2-minute screen recording. It must make the workflow visible. Freeze is 11:59 PM tonight.

## The workflow the page shows, left to right

**PAPERS → AGENT READS → SOLVER → LEAN.** There is no TLA+ in this project.

1. **Papers:** 300 PubMed abstracts.
2. **Agent reads:** each finding is one sentence, kept only if it is in the abstract word for word and a second model agrees (128 kept, 37 rejected, reasons shown). Findings become 20 experiments and 19 claimed interactions.
3. **Solver:** holds every on/off gene network that fits all the experiments, and counts them.
4. **Lean:** each "true in every network" claim, and the contradiction, has a certificate that Lean's verified checker confirmed (`kernel/cert/`).

## The story, as five steps (a "Next" button walks them; each also works by clicking)

1. **Read.** Pick a paper; its sentence lights up and becomes one line of an experiment. Rejected findings are shown struck through with the reason.
2. **The hole.** With only the 19 claimed interactions: 524,288 networks, 0 fit. The four clashing results light up with their sentences (wild type whorls 3 and 4, superman whorls 1 and 4).
3. **The repair.** Six unclaimed interactions appear as dashed arrows. Allow them: 33,554,432 possible, 88,320 left.
4. **Proved.** Seven arrows turn red. Click one (start with LUG ⊣ AG): the fewest sentences that force it light up in the papers column, with a "Lean-checked" tag and the certificate file's name and size.
5. **Next experiment.** "Knock out LFY, read AP1 in whorl 1." Two buttons, one per outcome: the count halves to 44,160 either way.

Also: switch any one experiment off and show which proved claims fall. That is the point a reader cannot make by eye.

## Layout and look

- One screen, no scrolling: papers and sentences on the left, the 11-gene network in the middle with the big count above it, proved claims and the next experiment on the right. Must hold at 1440×900 and 1920×1080.
- Same look as the deck and the animation: ground `#0d1117`, hairlines `#2a323c`, ink `#ecebe6`, soft `#a9b1ba`, one red `#f0503c` (proved, contradiction), JetBrains Mono labels, Space Grotesk headings. Reuse the animation's network drawing.
- Status tag on everything: QUOTED (read by the agent, not proved), CLAIMED (an abstract asserts it), REPAIR (proposed by the solver, no abstract claims it), LEAN-CHECKED.
- One fixed line at the bottom: "The reading is not proved, so every line shows its sentence. Everything after it is checked."

## Rules

- **Every number comes from the kernel's files.** Write `demo/gen.py` that imports `kernel/kernel.py` read-only, writes `demo/data.js`, and asserts 0 of 524,288, 88,320 of 33,554,432, 7 proved, 6 repairs and the 50.0% LFY result. This is how `animation/gen.py` already works.
- **Static page:** plain HTML, JS and SVG or canvas in `~/Desktop/lighthouse/demo/`. No server, no build step, no dependencies. It has to work offline on stage.
- **Don't edit** `kernel/`, the deck, or `animation/`. Inputs: `flower_repaired.json`, `flower_read.json`, `findings.json`, `rejected.json`, `abstracts.json`, `flower_report.txt`, `flower_next.txt`, `cert/`.
- A count over the kernel's cap is shown as "100,000+", never guessed.
- Sentences are shown with their PMID and a link to PubMed.
- Run `kernel.py` and `certify.py` with `../FormalGen/.venv/bin/python`.

## Done means

The five steps play start to finish from a cold open, every number matches `gen.py`'s asserts, and a screen recording of it fits in 2 minutes. Then publish it as a private artifact and report the link. Stretch, only after that: a local "live" mode that calls the kernel for any combination of switched-off experiments.
