"""One lap of the joint loop on the flower genes: the kernel picks an experiment, LabLoop plans
and records it, a sealed hidden network answers, the kernel recounts.

Run:  .venv/bin/python -B -u run.py > loop_report.txt      about 2 minutes; reads ../kernel, writes only here
Needs z3-solver and LabLoop:  pip install z3-solver git+https://github.com/victornguyen7/LabLoop
(or a LabLoop checkout next to this repo, which is what the fallback path below finds).
"""
import json
import pathlib
import re
import sys
import time

import numpy as np
import pandas as pd
from z3 import Not, is_true, sat

HERE = pathlib.Path(__file__).resolve().parent
K = HERE.parent / "kernel"
sys.path.insert(0, str(K))
sys.path.append(str(HERE.parent.parent / "LabLoop" / "src"))  # only reached if LabLoop is not installed

import certify  # noqa: E402  only solve() and lean(), pointed at loop/cert
import kernel  # noqa: E402
from labloop.benchplan import bench_plan, printable  # noqa: E402
from labloop.campaign import Campaign  # noqa: E402
from labloop.oracle import Oracle  # noqa: E402
from labloop.policies import Suggestion  # noqa: E402
from labloop.space import ConditionSpace  # noqa: E402

t0 = time.time()
say = lambda *a: print(*a, f"  [{time.time() - t0:.0f} s]", flush=True)  # noqa: E731
spec = json.load(open(K / "flower_repaired.json"))

# The pool: the kernel's open experiments, best first.
# ponytail: read from the kernel's own ranking file (its top 12) instead of re-ranking, which
# takes 10 minutes. If the spec changes, regenerate kernel/flower_next.txt first; the count
# assert at the end catches a stale one.
ROW = re.compile(r"\s*[\d.]+%\s+(knock out|overexpress) (\w+) in (w\d), read (\w+).*\(([\d,]+) / ([\d,]+)\)")
text = (K / "flower_next.txt").read_text()
total = int(re.match(r"survivors ([\d,]+)", text)[1].replace(",", ""))
pool = pd.DataFrame([{"perturbation": m[1], "gene": m[2], "whorl": m[3], "readout": m[4],
                      "left_if_off": int(m[5].replace(",", "")), "left_if_on": int(m[6].replace(",", ""))}
                     for m in map(ROW.match, text.splitlines()) if m])
space = ConditionSpace.from_table(pool, ["perturbation", "gene", "whorl", "readout"])


def experiment(i, value, name):
    """Row i of the pool with one readout value, in the kernel's experiment format."""
    r = pool.iloc[i]
    return {"name": name, "ko" if r.perturbation == "knock out" else "oe": [r.gene],
            "where": r.whorl, "final": {r.readout: value}}


class HiddenNetwork(Oracle):
    """One full network, wiring and rules, that fits every published result. Sealed: run() is
    the only way to a readout, and nothing else in this file looks inside."""

    name = "hidden network"

    def __init__(self):
        super().__init__()
        self.s, _, on, self.add = kernel.build(spec)
        self.G = list(on.values())
        assert self.s.check(self.G) == sat
        m = self.s.model()
        # The rules are pinned, not just the wiring: one wiring can fit both outcomes of an
        # experiment under different rules.
        self.truth = [d() if is_true(m[d]) else Not(d()) for d in m.decls()
                      if d.name().startswith(("table|", "in|"))]

    def _measure(self, idx):
        out = []
        for i in idx:
            self.s.push()
            off, on = (self.s.check(self.G + self.truth + [self.add(experiment(i, v, f"?{i}={v}"))]) == sat
                       for v in (0, 1))
            self.s.pop()
            out.append(float(on) if on != off else np.nan)  # nan: no single stable readout here
        return np.array(out)


# PLAN and RUN, both LabLoop's: its campaign, its oracle door, its bench plan, its record.
oracle = HiddenNetwork()
camp = Campaign(space, oracle, objective="readout on (1) / off (0)", batch_size=1, policy="discovery")
p_on = (pool.left_if_on / (pool.left_if_off + pool.left_if_on)).to_numpy()  # share of fitting networks that say ON
pick = 0  # the kernel's ranking is best first
label = "{perturbation} {gene} in {whorl}, read {readout}".format(**pool.iloc[pick])
why = f"splits the {total:,} networks left into {pool.left_if_off[pick]:,} / {pool.left_if_on[pick]:,}"
say(f"pool: {len(pool)} open experiments from the kernel's ranking; {total:,} networks fit before the lap")
say(f"kernel picks: {label}  ({why})")

rnd = camp.observe(Suggestion(np.array([pick]), p_on, np.sqrt(p_on * (1 - p_on)), reason=why))
value = rnd.measured[0]
assert not np.isnan(value), "the hidden network has no single stable readout for this experiment"
plan = bench_plan(camp)
sheet = printable(plan, objective=camp.objective)
print("\n" + sheet + "\n")
say(f"oracle ({oracle.name}, SIMULATED) returns: {pool.readout[pick]} {'ON' if value else 'OFF'};  oracle calls so far: {oracle.calls}")

# LEARN, the kernel's: the readout becomes a new experiment with its source, then a recount.
s0, opt0, on0, _ = kernel.build(spec)
req0, forb0 = kernel.required_forbidden(s0, opt0, list(on0.values()))
new = {**experiment(pick, int(value), f"loop lap 1: {label}"),
       "src": [{"loop": "lap 1", "plate": 1, "well": plan.well[0], "timestamp": str(rnd.timestamp),
                "oracle": oracle.name, "status": "SIMULATED"}]}
after = {**spec, "experiments": spec["experiments"] + [new]}
s, opt, on, _ = kernel.build(after)
G = list(on.values())
left = kernel.count(s, opt, G, cap=10 ** 6)
req, forb = kernel.required_forbidden(s, opt, G)
assert left == (pool.left_if_on if value else pool.left_if_off)[pick], "recount disagrees with the kernel's ranking"
assert set(req0) <= set(req) and set(forb0) <= set(forb)
say(f"networks left after the lap: {left:,} of {total:,}")
say(f"proved before the lap: {len(req0) + len(forb0)}; after: {len(req) + len(forb)}")

# The receipt for anything newly proved: CNF -> CaDiCaL's LRAT proof -> Lean's verified checker.
(HERE / "cert").mkdir(exist_ok=True)
checked = {}
for name, kind, lit in ([(n, "required", Not(opt[n])) for n in req if n not in req0]
                        + [(n, "forbidden", opt[n]) for n in forb if n not in forb0]):
    stem = HERE / "cert" / re.sub(r"\W+", "_", name)
    assert certify.solve(s, G + [lit], stem) == 20, name  # no fitting network goes against it
    checked[name] = {"kind": kind, "lean_checked": certify.lean(stem), "files": [stem.name + ".cnf", stem.name + ".lrat"]}
    say(f"{'Lean-checked' if checked[name]['lean_checked'] else 'LEAN REJECTED'}  {kind:9}  {name}   (cert/{stem.name}.cnf)")

(HERE / "bench_plan_round1.txt").write_text(sheet + "\n")
plan.to_csv(HERE / "bench_plan_round1.csv", index=False)
camp.history().to_csv(HERE / "history.csv", index=False)
(HERE / "flower_after_lap1.json").write_text(json.dumps(after, indent=1))
(HERE / "lap1.json").write_text(json.dumps({  # one file for the demo and the film to read
    "pick": label, "reason": why, "pool": len(pool), "well": plan.well[0],
    "controls": plan[plan.role != "sample"][["well", "note"]].to_dict("records"),
    "predicted_on": round(float(p_on[pick]), 4), "measured": int(value), "status": "SIMULATED",
    "oracle": oracle.name, "oracle_calls": oracle.calls, "timestamp": str(rnd.timestamp),
    "left_before": total, "left_after": left, "proved_before": req0, "proved_after": req,
    "forbidden_after": forb, "new_proved": checked, "sheet": sheet}, indent=1))
