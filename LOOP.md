# Loop brief: one flower experiment through LabLoop (written 1:50 PM, 19 Dec, by the second-opinion session)

This builds the two dashed arrows in the README diagram and the main shot of `VIDEO.md`:
the kernel picks an experiment, LabLoop plans and records it, the result comes back, the
kernel recounts.

**Status, 2:00 PM: lap 1 is built and has run** (`loop/run.py`, about 2 minutes). Pick: LFY
knockout, AP1 in whorl 1. LabLoop's sheet and record are in `loop/`. The hidden network said
"off"; 44,202 of 88,404 networks are left; LFY → AP1 is newly proved and Lean-checked
(`loop/cert/`). Not built: several laps against random, and `flower_campaign.json` for
LabLoop's interface. The second-opinion session is the writer of `loop/`.

**Replay test, 3:20 PM** (`loop/replay.py`, 2.5 minutes, `loop/replay_report.txt`): the 20
published results sealed and revealed one per lap. In the kernel's order all 7 interactions
are proved after 12 laps; in a random order the median is 19 (20 seeds, best 10, worst 20;
random matched or beat the kernel in 2 of 20). The kernel's order proves nothing in its first
four laps, where random averages about one. Only the order is tested: every result is real,
and the model space was built knowing all 20. Not yet wired through LabLoop's planner.

## What already works (tested 1:45 PM, both repos untouched)

LabLoop takes a kernel pick with no change to its code. `Campaign.observe()` accepts a
`Suggestion` built outside its own picker, and its bench plan and history do the rest:

```python
space = ConditionSpace.from_table(table, ["perturbation", "gene", "whorl", "readout"])
camp = Campaign(space, oracle, objective="readout on (1) / off (0)", batch_size=1, policy="discovery")
camp.observe(Suggestion(idx, p_on, np.sqrt(p_on * (1 - p_on)), reason="splits the 88,404 networks left most evenly"))
print(printable(bench_plan(camp), objective=camp.objective))
```

```
ROUND 1 — Plate 1, Column 1            Generated 13:45, Dec 19
Well  perturbation    gene            whorl           readout              Predicted
A1    knock out       LFY             w1              AP1              0.50 +/- 0.50
Controls: G1 = negative control (blank)   H1 = positive control (reference)
```

`camp.history()` then holds the round, the timestamp, predicted, measured, and the reason.
"Predicted" is the share of fitting networks that say ON.

## Three pieces to write (about 100 lines)

1. **The pool.** The kernel's unobserved experiments (the candidates inside
   `kernel.next_experiments`) as a LabLoop `ConditionSpace`, one row each: perturbation,
   gene, whorl, readout.
2. **The oracle.** A subclass of `labloop.oracle.Oracle`, so `run()` stays the only way to
   learn an outcome and `calls` stays the budget counter. Two kinds:
   - *Replay:* published results by PMID. Not used for lap 1: the published result for this
     experiment is "the onset of AP1 expression is delayed" (PMID 10368173), and an on/off
     steady state cannot hold "delayed". Coding it as off would overstate it.
   - *Hidden network:* one full model of the survivors (its `table|…` and `in|…` values from
     `s.model()`), pinned as assumptions. A readout is ON if the ON guard is satisfiable, OFF
     if the OFF guard is, and "no stable readout" if neither. A wiring alone is not enough:
     one wiring can fit both outcomes under different rules.
3. **The lap.** Rank with the kernel, hand the top pick to `Campaign.observe()`, add the
   readout to the spec as a new experiment, recount. Baseline: the same loop with LabLoop's
   own `policy="random"`, so only the picker differs.

## Files it writes (others read these by path)

- `loop/bench_plan_round1.txt` and `.csv`: LabLoop's sheet for lap 1.
- `loop/history.csv`: `Campaign.history()`.
- `loop/loop_report.txt`: networks left after each lap, kernel picks against random.
- `loop/flower_campaign.json`: the campaign in the shape LabLoop's interface reads
  (`CampaignData` in `../LabLoop/frontend/lib/types.ts`), so its bench page can show it.

## Order, and what it costs

1. One lap on the 11 genes: 88,404 → 44,202. The ranking already exists in
   `kernel/flower_next.txt`; the recount is minutes.
2. Several laps against random on the 4-gene warm-up, where a lap takes seconds.
3. Several laps on the 11 genes only if there is time: a full ranking is about 5 minutes at
   88,404 and gets faster as the count falls.

## Rules

- A venv of its own with both `z3-solver` and LabLoop installed from its GitHub repo.
  Neither existing venv has both. Never install into `../LabLoop/.venv`.
- Read-only: `kernel/`, `../LabLoop`. Import, do not copy or edit.
- Every result carries a tag: REPLAYED with its PMID, or SIMULATED.
- A lap is one experiment for now. A full column (six experiments, blank, reference) prints
  fine, but the six top picks overlap (LFY in whorl 1 and in whorl 2 ask nearly the same
  thing), so a batch needs a picker that accounts for that.
- Ask the teammate what the blank and the reference well mean for a gene readout before the
  sheet goes on screen.
