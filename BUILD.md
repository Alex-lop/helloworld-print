# Build brief, Sat 19 Dec (written 8:57 AM by Fable; direction is Alex's call, confirm with him first)

Freeze is 11:59 PM tonight. Solo. Read this, then `frontier/MORNING.md` for last night's results.

## The idea: Lean for biology, by formalizing what the literature allows

Don't formalize the organism. Formalize the hypothesis space.

1. **Read:** an agent pulls each experiment out of papers as a constraint ("knock out X, Y turns off"), with the quote it came from.
2. **Reason:** a solver (Z3) holds every on/off network consistent with all of them at once.
3. **Outputs no reader can produce at scale:**
   - interactions present in every surviving network (proved predictions);
   - the smallest set of published results that cannot all be true (unsat core);
   - the one experiment whose outcome kills the most surviving networks.
4. **Certify:** each "true in every network" claim is an UNSAT result, so it ships with a certificate checked by Lean. Same pipeline as Alex's Erdős work (SAT, LRAT, Lean).

Demo system: Arabidopsis flower development (the ABC model). It is textbook, harmless, and has a published hand-built Boolean network to score against. Prior art to name, not hide: RE:IN (Microsoft Research, Science 2014) did the solver part by hand-encoding. Two quick searches on 19 Dec (summaries only) found the pieces separately, not combined: solver synthesis tools (RE:IN, Griffin), ABLE (ICML 2026, picks experiments on simulated networks), and LLMs guessing networks directly.

## First two hours, then a kill rule

1. Kernel in z3py: genes, candidate interactions, mutant experiments as constraints. Count surviving networks; list required and forbidden interactions.
2. Check: the published ABC network must be one of the survivors, and removing one observation must grow the count.
3. One Lean-checked certificate for one prediction.

**Kill rule at 11 AM:** if step 2 fails or nothing non-obvious comes out, fall back to the lab checker in `frontier/` (speed limit plus certificate demo). It is about 40% built.

Then: paper-reading agent, the network view (edges fade as papers are added), reviewer test, pitch.

## Facts to save time

- Z3 5.1.0 is in `FormalGen/.venv`; base python has none. CaDiCaL: `~/.elan/toolchains/leanprover--lean4---v4.35.0/bin/cadical`. Lean 4.35 and 4.36 are installed.
- `frontier/reviewer_test.py` is a working harness for "can a model answer this by reading?". Reuse it on the kernel's questions before claiming reviewers can't. Last night Opus and Sonnet matched the checker on every toy question.
- FormalGen is not the build: its authors already ship a fault benchmark (44 variants; 206 law perturbations, all caught) and document the unit-scale gap in `docs/verification.md`.
- Keep to plant or yeast systems. Two of Opus's replies were stopped by a safety filter on 18 Dec, cause unknown.
- Alex does every outward step himself (submission, posts). Usage: ask before subagents; cheap models for routine work.

## What the pitch deck needs from the build (added 9:31 AM)

Deck: https://claude.ai/artifact/F4pYHADaQyCzKhquQficZJ (8 slides, every bracket is one of these).

1. Inputs: experiments read, papers, genes.
2. Networks possible at the start, and networks left after all experiments.
3. Interactions proved (count), plus one example simple enough to say aloud.
4. One contradiction: the smallest set of results that cannot all be true, with quotes. If it is planted, say so on the slide.
5. The next experiment, and the share of remaining networks it removes in the worse of its two outcomes.
6. Score against the published network: recovered, known, wrong.
7. Same questions to a model with no tools (`frontier/reviewer_test.py`): right out of asked. Report it whichever way it goes.
8. Does the Lean certificate step run? Yes or no; slide 4 changes if no.

Deck convention: bright blue text in brackets is filler. Replace it with the real value and drop the `todo` class. Seed numbers stay in the speaker notes until the input is read from papers.
