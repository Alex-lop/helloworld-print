# Site brief: ONE clean page (19 Dec, 6:35 PM; replaces every earlier round)

You own `demo/` in `~/Desktop/lighthouse` (repo `Alex-lop/helloworld-print`, served by GitHub
Pages at https://alex-lop.github.io/helloworld-print/demo/). Report to the Claude session named
**"Fable 5.2 agent history review"** (the coordinator). Earlier briefs are in git history.

## What Alex said, in his words

"If I was from another team and I saw this, I wouldn't even read it." What he liked is **the
first screen you see when you open it**: the dark hero with the video playing behind
"AI reads the papers. A proof checker signs off." He wants **everything on that first page**,
and the **READ → PROVE → PLAN… step strip at the top removed** ("it jumps and it doesn't fit
right"). He asked to **minimise science jargon**, because most judges are not biologists. Be
aggressive: cut, don't add.

## The page

One full-screen page in the current hero's style. At 1440×900 and 1920×1080 everything fits
with no scrolling. Dark forest/ink ground, cream type, the background video playing
(`../video/loops/papers.mp4` or `field.mp4`, muted, looping, under a veil). Top to bottom:

1. **Small eyebrow:** `HelloWorld("print") × LabLoop`.
2. **Headline (keep it):** "AI reads the papers. A proof checker signs off."
3. **One line, the problem in plain words.** Something like: "Scientific papers often disagree,
   and testing the wrong idea costs weeks. Nobody can see where the papers break." Improve it,
   but no jargon.
4. **Three tiles in a row**, each with a **small looping video** on top (Alex loves the
   videos), one big number and five to eight plain words:
   - **Read** · `300` papers read; it keeps only what they say word for word. (tile: `papers.mp4`)
   - **Check** · `0` explanations fit all the claims, so it finds the contradictions, then proves
     `7` facts with a math proof checker. (tile: `arrows.mp4`)
   - **Choose** · about `12` experiments to settle it, not `19`; it picks the most useful test
     next. (tile: `field.mp4`)
5. **The receipt, tiny and visual:** two chips, `✓ real proof → true` and `✗ wrong proof → false`,
   captioned "Don't trust the model. Check the receipt." (or use `receipt.mp4` as a fourth small
   tile).
6. **Partner line:** "LabLoop, our other half, plans the experiment on a lab plate: near the best
   of 3,955 chemistry recipes in 28 tries." Link: LabLoop ↗ (`https://victornguyen7.github.io/LabLoop/`).
7. **Buttons:** GitHub ↗, and a small text link "Technical walk-through", which goes to the old
   seven-step demo (see below).
8. **Footer line:** "No lab experiments were run. Results come from published papers, and one is
   simulated." Plus the team names (Alex Lopez · LabLoop's author; keep it as the README has it).

That is all. No step strip, no loop ring, no scroll sections, and no Discovery/Optimization switch
on this page.

## Jargon: banned on the page

Don't use: wiring(s), network(s), whorl, LFY / AP1 / AP3 / AG or any gene name, PMID, abstract,
Lean, LRAT, CNF, solver, SAT, Z3, kernel, oracle, steady state, knockout, Arabidopsis, hypothesis,
Bayesian, surrogate, median.

Use instead: papers, claims, facts, explanations, contradiction, proof checker, experiment, test,
"about 12". Gene names and "Lean" may appear only in the technical walk-through. Read every word
as a judge who isn't a scientist: if they'd stumble, cut it.

## Keep the old demo, out of the way

Move the current page to `demo/walkthrough.html`, unchanged apart from fixing relative paths if
needed, so the seven steps, `?play` and `&t=` still work there. The film was captured from commit
`6bfac96` and is pinned to it, so nothing you do here can break the video. The new `index.html`
is the one page above.

## Rules you must keep

- **Numbers come from `demo/data.js`, written by `demo/gen.py`.** Never type a figure by hand.
  The keys exist already:
  - `reader.abstracts` = 300
  - `hole.fit` = 0
  - the proved count (7, the same source the walk-through uses)
  - `replay.median` = 11.5, shown as "about 12", rounded up
  - `replay.randomMedian` = 19
  - `labloop.conditions` = 3,955
  - `labloop.median` = 28

  If one is missing, add it to `gen.py` with an assert. Run gen.py only if you change it:
  `../FormalGen/.venv/bin/python gen.py` in `demo/`, which takes minutes.
- **Keep:** the "one result is simulated" honesty line; "every result sharpens the next choice"
  wording if you use any.
- **Never say:** "self-improving", "recursive", "knowledge graph", "an AI cannot do this".
- **Works offline,** except the LabLoop link. Videos are referenced from `../video/loops/`; don't
  copy or edit them, because the film session owns `video/`.
- **Commit only `demo/` paths.** Other sessions commit in this same folder: never `git add -A`.
  Push when it's done; Pages updates in about a minute.

## How to work

1. Read `demo/index.html`, but only to reuse its hero CSS and the data.js loading.
2. Build, serve locally (`python3 -m http.server` from the repo root), and screenshot at
   1440×900, 1920×1080 and 390 wide.
3. Check every screenshot against three tests:
   - **Squint:** one obvious focal point.
   - **Stranger:** a non-scientist gets it in 10 seconds.
   - **Words:** under about 90 words on the whole page, excluding buttons and footer.

   Fix what fails and repeat until it passes. Then push, and message the coordinator with the
   commit and a screenshot path.
