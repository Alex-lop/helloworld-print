# Packaging brief: the zip the judges score (written 3:55 PM, 19 Dec, by the coordinator session)

Read `JUDGING.md` first (the rules, digested). The upload is due 11:59 PM tonight; without a
video in `docs/` the project is disqualified, and each other missing item costs 3 points.
Your job is a zip that passes the organisers' format check, built by a script that can be run
again in one command when the final video and slides arrive.

**Two runs.** A baseline zip by **6:00 PM**, from what exists now, so that a valid upload is
possible early. Then stop and wait; Alex or the coordinator will say "final" tonight.

## Rules

- You are the only writer of `package/`. **Every other folder of `~/Desktop/lighthouse` is
  read-only**: four other sessions are working in them right now. No subagents.
- Never restructure the working repo. Build in a fresh clone:
  `~/Desktop/lighthouse-submit/helloworld-print/`. The layout change is a commit in the clone
  only, never pushed. The zip goes beside it: `~/Desktop/lighthouse-submit/helloworld-print.zip`.
- Never upload anything. Alex uploads.
- Report to Alex in six lines: zip path and size, the six items as pass or fail, what is still
  a placeholder.

## `package/build.py` does, in order

1. Fresh clone of the working repo (delete only the clone it made last time).
2. In the clone, `git mv` every code folder under `src/` (`kernel`, `loop`, `demo`, `video`,
   `deck`, `animation`, `package`), keeping them siblings so their relative paths survive.
   Move the briefs (`BUILD.md`, `DEMO.md`, `SITE.md`, `VIDEO.md`, `LOOP.md`, `REPLAY.md`,
   `PACKAGE.md`) to `docs/briefs/`. Fix what the move breaks: links in `README.md`, the
   root `index.html` redirect.
3. `docs/pitch.mp4`: `video/pitch.mp4` if it exists, otherwise `video/film.mp4` (2:34, the
   baseline). **Copy it from the working folder, not from the clone,** and add it in the clone:
   the final video may not be committed, and should not have to be. Same for the slides.
   Assert it is an MP4 of 3:00 or less and print its length.
   **Print in capitals which file was used.** If it was the `film.mp4` fallback, the last
   line of the run and of your report must say so: the fallback is a silent animation, it
   passes the format check, and it would score badly, so nothing else would catch it.
4. `docs/slides.pptx`: `pitch/slides.pptx` if it exists (copied from the working folder; it is
   not in git), else `deck/slides.pptx`. Print which. Otherwise the baseline: one slide per
   page of the current deck (`deck/project/slides/*.html`, rendered to an image with headless
   Chrome), each with its title as real text. Baseline numbers for LabLoop are stale; say so
   in your report, do not fix the deck.
5. `docs/write-up.md`: the loop diagram and the "what you can check" table from the README.
6. Top level: `requirements.txt` (what the code imports, versions from `loop/.venv`),
   `.env.example` (the setting names the code reads from the environment; names only).
7. Checks, each printed as pass or fail:
   - the six required items of `JUDGING.md`, and no code outside `src/`;
   - README has: what it does, theme, team, how to run on a laptop, "Built before the event",
     AI tools used, credits and licences. The coordinator writes the README; you report what
     is missing, you do not write it;
   - no secrets, no `.env`, no virtual environment, no path containing a home directory
     (one is known: the last line of `kernel/notools_report.txt`; drop that line in the clone);
   - it runs from the zip's layout: a fresh venv from `requirements.txt`, then
     `src/kernel/leancheck` accepts `cert/LUG_AG` and rejects it with the wrong proof, and
     `src/loop/replay.py` starts and prints its first line. `src/demo/index.html` opens with
     no console error.
8. Zip the clone with its `.git`, unzip it somewhere temporary, and list the tree to confirm.

## Known open points (report them, do not decide them)

- `loop/run.py` imports LabLoop from `../LabLoop`, which is outside the repo, so that script
  cannot run from the zip. Whether LabLoop's code is copied into `src/labloop/` is the two
  teammates' decision. Until they say, leave it out and name it under "what is a placeholder".
- Do not run any `gen.py` inside the clone: they read `../LabLoop`, which is not there. The
  film and site still play, because their pages read only their own `data.js`.
- The zip's size limit is unknown. `.git` is 56 MB. Report the size; do not rewrite history.
