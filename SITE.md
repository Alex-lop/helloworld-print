# Site brief: make it a website, not a tool (19 Dec, 5:45 PM; replaces rounds 1–3)

**Start from your local round-3 work** (the first screen, plain step lines, `?play=1`, `?t=` seek): keep what
fits this brief, replace what doesn't. Report to the session named **"Fable 5.2 agent history review"**
(the Opus coordinator now; the Fable session has stopped). No deadlines: go as fast as quality allows.

You own `demo/`, the site at https://alex-lop.github.io/helloworld-print/demo/. Alex's words:
it "just feels weak", it has "way too much information", and it "doesn't clearly state the
problem we're trying to solve". The site has to make a non-engineer understand, in 20 seconds,
what problem we solve and why it's valuable, and it has to look like a real product.
The earlier rounds are in git history (`6e499e7`). This file is the whole brief.

## Why it feels weak now (I clicked through it at 5:30 PM)

1. **There's no front door.** It opens on "Step 1 of 7 · Read" and a list of paper titles in
   small mono type. There is no headline, no problem and no reason to care.
2. **It looks like an internal tool.** Mono labels of about 10 px are everywhere ("PAPERS 300 ·
   AGENT READS 128 KEPT · 37 THROWN OUT"), plus a footer legend of five tags, "or press →",
   "EVERYTHING", and a six-station strip. Every screen has eight things competing and no
   single focal point.
3. **The main visual is a hairball.** Eleven gene nodes and about 25 grey curves. The most
   dramatic number in the project, **0 of 524,288**, is a small figure in the graph's corner.
4. **Big numbers have no meaning attached.** 88,404, 18,874,368 and 44,202 are shown without
   ever saying "possible explanations still standing".
5. **Layout holes.** Steps 5–7 have an empty column about 175 px wide on the left, and the
   content floats small in the middle of a large blank area.
6. **The thing only we have is buried.** That thing is the receipt: a sentence, a proof, and
   Lean saying `true` (and `false` on a wrong proof). It's a text row in a side panel on step 4.

## What good looks like (references, look at them for 2 minutes each)

- **https://harmonic.fun**: one huge claim in under 10 words, one subline, two buttons, a
  full-bleed image behind them. Below that, three cards, each with **one giant number** and
  one sentence. Take the confidence and the hierarchy.
- **https://www.futurehouse.org**: a big statement on the left and **one living generative
  visual** on the right (a particle cloud). Almost no words. Take the "one visual that moves"
  idea.
- **https://ciechanow.ski/bicycle/**: one idea at a time, plain words, and a diagram that
  changes in front of you. Words in the text share colours with the diagram. Take the "show,
  don't label" idea.
- **LabLoop's own site, https://victornguyen7.github.io/LabLoop/**: the palette and type we use.

## The new shape: a landing page in front of the demo

The page becomes two layers in the same `index.html`:

**A. The landing page** (new, vertical scroll, one idea per screen-height section):

1. **Hero.** Eyebrow: `HelloWorld("print") × LabLoop · AI for science`. A headline of 10
   words or fewer. Candidates, so pick one or write a better one:
   *"AI reads the papers. A proof checker signs off."* /
   *"Science answers that come with a receipt."* /
   *"Which experiment next? Answered, with proof."*
   One subline: who it's for (a researcher choosing the next experiment) and what they get.
   Buttons: **See it work →** (opens layer B) and **GitHub ↗**. **Alex loves high-quality
   video playing in the background** (Harmonic and Lila style): make the hero a full-bleed,
   muted, looping background video with a dark forest overlay and cream type on top.
   The film session is rendering these loops in our palette into `../video/loops/`
   (`*.mp4` plus a `*.jpg` poster each; you'll get a message). Until they land, use a poster
   or a canvas field of dots that goes dark as results land. Use `<video autoplay muted loop
   playsinline poster>`, never autoplay sound, and show the poster under
   `prefers-reduced-motion`. Other sections can use a loop too (the receipt, the loop ring)
   if it looks better than a still.
2. **The problem.** Three huge numbers in a row, each with three to six words:
   **300** papers → **19** claims → **0** explanations that fit them all. One line under them:
   the papers contradict each other, a summary won't tell you where, and each experiment
   can take weeks of growing plants.
3. **How it works.** Three cards in Harmonic's style, one big number each:
   **Read**: 128 facts, each with its exact sentence and paper ID.
   **Prove**: 7 links forced by the results, each checked by Lean.
   **Choose**: the next experiment. Replaying the 20 published results, our order proved all
   7 in about 12; random took 19; going down the list took all 20.
4. **The receipt.** Make it look like a literal receipt or ticket, the most memorable object
   on the page: the quoted sentence with its PMID, then the proof file, then
   `check = true`. Beside it, the same checker given a wrong proof prints `check = false`.
   Caption: "Don't trust the model. Check the receipt."
5. **One loop, two tools.** The loop Question → Read → Prove → Plan → Run → Learn as an
   animated ring, with our stations in one colour and LabLoop's in the other. LabLoop's card:
   **3,955** reactions → best within 5% in a median of **28** experiments, plus
   **Open LabLoop ↗**. Add one line saying that a lap has run (tagged SIMULATED).
6. **Honest limits and team.** Three short lines: the seven are textbook biology; the eighth
   rests on a simulated result; no wet lab ran. Then names, repo link, and the video link
   when it exists.

**B. The demo** (the seven steps that exist now): keep the steps, the order, the moments the
film's script points at (the AG → AP3 chip, Send to LabLoop, Run) and the Discovery /
Optimization switch. Restyle it to match the landing page:
- **One plain-English headline per step** that says what just happened, for example: "The
  papers contradict each other." / "Six fixes would make them agree." / "Seven links hold in
  every case: proved." / "This experiment settles the most." / "LabLoop plans it on a plate."
  / "The result comes back. Half the possibilities vanish."
- **One focal number per step at 96–160 px**, with its meaning right under it ("explanations
  still standing").
- **De-hairball the graph:** draw only the arrows the step is about at full strength, fade
  the rest to about 8% or hide them, use bigger nodes and thicker strokes, and animate the
  changes in place.
- **Remove the chrome:** the footer tag legend, "or press →", and mono microcopy as
  decoration. Tags stay only where they carry a claim (LEAN-CHECKED, SIMULATED, REPLAYED).
  Jargon (whorl, LRAT, CNF) moves behind "Details".
- **Fix the empty left column on steps 5–7.** Every step fills the screen at 1440×900.
- **Keep one obvious next button,** top right, named for what it does, with → doing the same.
- Add a "← Back to overview" link to layer A.

## Design rules

- **Palette (LabLoop's):** canvas `#efeee6`, paper `#fafaf5`, ink `#141811`, muted `#7b8071`,
  forest `#2c3b1e`, sage `#dce5c4`, line `#c7c8b8`, flag `#b4541f`. Use forest for LabLoop
  and flag for us, or say which you chose. That's two accents, used only on the important
  things.
- **Type:** Inter (bundle the woff2 in `demo/` so it works offline, or fall back to
  system-ui). Headlines 48–80 px with tight leading, body 18 px or larger, and nothing under
  13 px. Mono only for code, PMIDs and the receipt.
- **Words:** the landing page has at most 40 words per section, excluding numbers. If a
  sentence explains a picture, delete the sentence.
- **Motion:** ease `cubic-bezier(0.22, 1, 0.36, 1)`, 400–800 ms, counts that run, sections
  that rise in on scroll. Respect `prefers-reduced-motion`. Make it deterministic: the same
  frames every time.
- **Responsive:** 1440×900 and 1920×1080 first. At 390 px wide the landing page stacks
  cleanly; the demo may say "best on a larger screen".

## How to work

1. Serve `demo/` locally, open it in Chrome, and screenshot every section and step at
   1440×900.
2. Check every screen against three tests. **Squint:** blur your eyes and confirm there is
   one obvious focal point. **Parent:** read the headline aloud and ask whether someone who
   isn't a scientist would get it. **Count:** words per section under the limit. Fix what
   fails, screenshot again, and do at least three rounds.
3. Build the landing page first, then restyle the demo, then do self-play. Push as soon as a
   complete version passes, so the film session can start capturing, then keep polishing and push again.

## Self-play (for the video, which an agent will record)

`?play=1` starts at the hero, scrolls through the landing page sections, enters the demo and
plays all seven steps, Run included, with no cursor and no input, then stops. Aim for about
2 minutes in total. `?play=loop` repeats this for the booth. Keep the dwell times in one list at
the top of the script. **Keep the `&t=<seconds>` seek** from round 3: the film session renders
the page frame by frame from it at 30 fps, so every animation must be driven by t or be at its end
state when seeked. Report the dwell times when you push, because the film is cut to them.

## Rules you must keep (unchanged from earlier rounds)

- **Every number comes from `data.js`, which `gen.py` writes and asserts.** The landing page's
  numbers too: if one is missing (300, 19, 0, 128, 7, 11.5 / 19 / 20, 3,955, 28), add it to
  `gen.py` with an assert against its source file. Nothing is typed in by hand.
- **The eighth arrow (LFY → AP1) never appears without SIMULATED.** The headline stays "7
  proved from the papers". The bottom line is kept: "Nothing here was run in a wet lab. Every
  result is quoted from a paper or simulated, and says which."
- **Banned words:** "recursive improvement", "self-improving", "knowledge graph", "an AI cannot
  do this", "discovery" for AG → AP3, and any Erdős number. Say "every result sharpens the
  next choice".
- Read only: `kernel/`, `loop/`, `../LabLoop`. You are the only writer of `demo/`.
- It works offline, except for the LabLoop link or frame. Keep the version-stamped `data.js`
  (Pages caches for 10 minutes).
- Commit only `demo/` paths (the background loops live in `video/loops/`, owned by the film
  session; reference them, don't copy or edit them). Code freeze is 11:59 PM.

## Done means

The landing page and all seven steps pass the three tests at 1440×900, `?play=1` runs start to
finish, `gen.py` passes, the live page shows it, and you've reported in six lines: what changed,
the live URL, the dwell times, and anything you couldn't do.
