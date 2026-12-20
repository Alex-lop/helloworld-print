# HelloWorld("print") × LabLoop

**AI reads the papers. A proof checker signs off.**

Christmas Final Hack 2026 · Theme: AI for Science · Alex Lopez and Victor Nguyen

### Watch the pitch (4:43)

https://github.com/user-attachments/assets/d377b8fd-fa2f-4baa-a526-69491bf2f8ab

### Slides (11)

**[Open the slides (PDF, views in the browser)](pitch/slides.pdf)** · [Download PowerPoint (.pptx)](pitch/slides.pptx)

**Judges, start here:** the video pitch is `docs/pitch.mp4` and the slides are
`docs/slides.pptx`. Live site: [alex-lop.github.io/helloworld-print/demo](https://alex-lop.github.io/helloworld-print/demo/).

| In plain words | |
| --- | --- |
| **The problem** | One experiment can cost a lab thousands of dollars and months. Published papers contradict each other, and nobody gets warned before building on them. |
| **What we built** | An AI reads 300 paper abstracts and keeps only facts it can quote word for word (128). A solver accounts for all 18.9 million possible gene wirings, finds that the papers contradict each other, finds the 6 fixes, and proves 7 facts true in every wiring that's left. Lean, a proof checker, double-checks every proof. LabLoop picks the next experiment. |
| **Does it work** | Replaying 20 published experiments (same sealed results for every method; only the order differs), our order proved all 7 facts after about 12 (median 11.5, 9 to 17 over 12 runs); random order took 19. LabLoop got within 5% of the best of 3,955 chemistry recipes in a median of 28 tries. |
| **Limits** | The 7 facts were already known, no lab experiment was run, and one result in the demo is simulated. |

## How it works

An agent reads PubMed abstracts and keeps the sentence behind every fact it extracts. A
solver holds the whole space of Boolean gene networks consistent with those facts. A claim
is "proved" only when no consistent network lacks it, and that claim ships as a CNF file
plus an LRAT proof that Lean's verified LRAT checker replays. Test case: the Arabidopsis
flower ABC genes.

```
PubMed abstracts
     │  reader.py — a model extracts, a second model verifies,
     │              a finding is dropped unless its sentence is
     ▼              in the abstract word for word
findings.json   128 kept of 165, each with its PMID and sentence
     │
     ▼
kernel.py       every Boolean network that fits all 20 results
     │          (Z3 over the space, not enumeration)
     ▼
certify.py      claim -> CNF -> CaDiCaL -> LRAT proof
     │
     ▼
leancheck       Lean's verified checker replays the proof
```

## What it found

| | | Source |
| --- | --- | --- |
| Read | 300 abstracts, 128 of 165 findings kept, 11 genes, 20 experiments | `kernel/findings.json`, `rejected.json` |
| **The papers contradict themselves** | the 19 interactions the abstracts claim fit **0** networks; 4 results clash | `kernel/exact_report.txt`, `cert_report.txt` |
| The repair | exactly 6 single added interactions each fix it | `kernel/exact_report.txt` |
| Left | 88,404 networks of 18,874,368 valid; **7 interactions proved**, all Lean-checked | `kernel/exact_report.txt`, `cert_report.txt` |
| Best next experiment | knock out LFY, read AP1 in whorl 1 — splits the space exactly in half (44,202 / 44,202) | `kernel/exact_report.txt` |
| Against the published 2004 model | 6 of the 7 proved are in it, **0 wrong**; it contains one of the six repairs (AG → AP3) and stops fitting without it | `kernel/score_report.txt` |

The headline: **no abstract we read claims AG activates AP3.** The solver proposed it as a
repair from the *superman* mutant results alone, and the published model has it as a solid
arrow backed by data. The solver found a published result it was never given, which is the validation.

## One loop with LabLoop

This project has two halves, built by the two of us. HelloWorld("print") reads and proves.
[LabLoop](https://github.com/victornguyen7/LabLoop) is the planning-and-running half: it
picks the next batch of experiments, prints a bench plan with controls, and keeps the record.

```mermaid
flowchart TD
    Q["Research question"] --> O{"Research objective"}

    O -->|"Discovery mode: which explanation is true?"| P["Scientific papers"]
    P --> X["Evidence extraction<br/>each fact keeps its sentence and PMID"]
    X --> H["Competing hypotheses<br/>every gene network the evidence allows"]
    H --> S["Settled<br/>true in every network, Lean-checked"]
    H --> D["Reduce hypothesis uncertainty<br/>the experiment that splits the networks most evenly"]

    O -->|"Optimization mode: which conditions are best?"| V["Variables and ranges"]
    V --> M["Maximize performance<br/>the batch with the best expected improvement"]

    D -.-> B["Bench plan<br/>plate map, controls, record"]
    M --> B
    B --> R["Dataset replay or simulator<br/>stands in for the bench"]
    R --> N["Observed results"]
    N -.->|"new fact, with its source"| H
    N -->|"refit"| M
    S --> Z["Scientific research report"]
    N --> Z

    classDef hello stroke:#f0503c,stroke-width:2px
    classDef labloop stroke:#4c8dff,stroke-width:2px
    class P,X,H,S,D hello
    class V,M,B,R,N labloop
```

Red boxes are this repo, blue boxes are LabLoop. **The dashed arrows have run for one lap**
(`loop/run.py`, output in `loop/loop_report.txt`): the kernel picked "knock out LFY, read AP1
in whorl 1", LabLoop planned and recorded it, a hidden network answered "off", and the count
went from 88,404 to 44,202, with LFY → AP1 newly proved and Lean-checked. That result is
simulated, not measured. Optimization mode runs on LabLoop's own test case, reaction yields.
There is no wet lab in either half: every result is replayed from a dataset or simulated.

What the two halves share is that each step leaves something a person can check:

| Step | What you can check afterwards | Where |
| --- | --- | --- |
| Evidence extraction | the sentence and PMID behind every fact | `kernel/findings.json` |
| Settled claims | a proof that Lean's checker replays | `kernel/cert/` |
| Bench plan | the plate map, the controls, predicted against measured | LabLoop `benchplan.py` |
| Observed results | one sealed door: only the oracle can reveal an outcome | LabLoop `oracle.py` |

## See it

- **The video pitch and the slides** are in `docs/` of the submitted zip (`pitch.mp4`, `slides.pptx`).
- **Demo:** [alex-lop.github.io/helloworld-print/demo](https://alex-lop.github.io/helloworld-print/demo/), or open `demo/index.html` in a browser: the whole idea on one screen. The seven-step technical walk-through is [`demo/walkthrough.html`](https://alex-lop.github.io/helloworld-print/demo/walkthrough.html). No server, works offline.
- **The replay:** `loop/replay_report.txt`. The 20 published results, sealed and revealed one at a time: the loop's order proves all 7 interactions after a median of 11.5 results (9 to 17 over 12 runs), a random order after 19, and the list as written after all 20.

## Honest limits

- The 7 proved interactions are textbook. AG → AP3 is a rediscovery, not a discovery.
- Reader recall is low: 128 findings from 300 abstracts, and 5 of the published model's 22
  scorable interactions were never candidates. Adding them changes nothing — the same 7 are
  proved.
- **Lean certifies one thing only:** that a given CNF file has no solution. The encoding of
  biology into logic, Z3's conversion to CNF, and the reader are all trusted, not proved.
- Models given the same problem, already formalised, with no tools, did well: Opus 30/30,
  Haiku 29/30, Sonnet 27/30 (`kernel/notools_report.txt`). So the claim is **not** "AI can't
  do this". The claim is that every answer here arrives with a certificate you can check, and
  the two smaller models called an unproved arrow proved in 4 of their 6 answers, with nothing
  in the answer to warn you.

## Run it

Needs Python 3.12+, `z3-solver`, and CaDiCaL for certification (`brew install cadical`, or
any Lean 4 toolchain ships one). `kernel/leancheck` is a native build of `LeanCheck.lean`
for macOS arm64; rebuild it from source for other platforms.

```bash
cd kernel
python3 -m venv .venv && .venv/bin/pip install z3-solver

.venv/bin/python kernel.py                        # self-check: the 2-gene toy, seconds
.venv/bin/python kernel.py flower_repaired.json    # the 11-gene result, ~4 min
.venv/bin/python kernel.py flower_read.json        # the contradiction: claims only
.venv/bin/python kernel.py flower_repaired.json --why --next   # 10+ min
.venv/bin/python certify.py flower_repaired.json --out cert   # ~2 min, writes CNF + LRAT
./leancheck cert/LUG_AG.cnf cert/LUG_AG.lrat       # check = true
./leancheck cert/LUG_AG.cnf cert/AP2_AG.lrat       # check = false, wrong proof
```

`kernel.py` with no arguments runs the two-gene demo: X and Y, three possible wirings, two
experiments, one wiring left. The flower case is the same thing at 25 candidate arrows.

## Team

Two people, one project, Track T02 AI for Science. We started Saturday morning building separately,
each on our own half, and teamed up in the early afternoon to join the two into one loop (`loop/`).

- Alex Lopez: HelloWorld("print"), the reading and proving half (this repository).
- Victor Nguyen, author of [LabLoop](https://github.com/victornguyen7/LabLoop): the planning and running half.

## Built before the event

Nothing in this repository. Its first file was created at 9:24 AM on Saturday 19 December,
after building opened at 9:00 AM, and the commit history covers that day. LabLoop's first
commit is the same morning. What existed before is the open-source software and the
published data listed under Credits.

## AI tools used

- **Claude Code** (Anthropic's coding agent) wrote most of the code and the briefs in this
  repository, under our direction; the `*.md` briefs are what we gave it.
- **Inside the product,** the paper reader calls Claude models through the `claude` command
  line: one model extracts each finding from an abstract and a second checks it against the
  abstract's own sentence (`kernel/reader.py`). The no-tools comparison in
  `kernel/notools_test.py` asks Claude Opus, Sonnet and Haiku the formalised problem directly.
- **No model decides what is proved.** That is Z3, CaDiCaL and Lean. LabLoop uses no language
  model: its picker is a Gaussian process.

## Credits and licences

- [Z3](https://github.com/Z3Prover/z3) (Microsoft Research, MIT licence): the solver.
- [CaDiCaL](https://github.com/arminbiere/cadical) (Armin Biere, MIT licence): produces the LRAT proofs.
- [Lean 4](https://github.com/leanprover/lean4) (Apache 2.0) and its verified LRAT checker,
  `Std.Tactic.BVDecide.LRAT`: checks every certificate.
- Abstracts are from [PubMed](https://pubmed.ncbi.nlm.nih.gov/) (U.S. National Library of
  Medicine). Each fact keeps its PMID; copyright in an abstract stays with its publisher.
- The published network we score against: Espinosa-Soto, Padilla-Longoria and
  Alvarez-Buylla, *Plant Cell* 2004, PMID 15486106 (`kernel/published_2004.json`).
- [LabLoop](https://github.com/victornguyen7/LabLoop) and the reaction datasets it replays
  are credited in its own README.
- Python libraries: see `requirements.txt` (LabLoop brings its own: `numpy`, `pandas`, `scikit-learn`, `scipy`).

## Layout

| Folder | What it is | Owner |
| --- | --- | --- |
| `kernel/` | The engine, the specs, the reports, the certificates | builder agent |
| `demo/` | One-page site (`index.html`) and the seven-step walk-through (`walkthrough.html`), both fed by `gen.py` → `data.js` | demo agent |
| `animation/` | The 4-gene warm-up animation for the deck (49,152 → 360) | demo agent |
| `deck/` | Pitch deck source + `preview.py` layout check | deck agent |
| `loop/` | One lap of the joint loop: `run.py`, LabLoop's bench plan and record, the new certificate | second-opinion session |
| `BUILD.md`, `DEMO.md`, `SITE.md`, `VIDEO.md`, `LOOP.md`, `REPLAY.md` | The briefs these were built from, or will be | — |

One writer per folder. See `AGENTS.md` before pointing an agent at this.
