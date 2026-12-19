"""The headline numbers with no cap on rule size (the kernel's default since 19 Dec 12:55), next to
the old default of at most 4 AND-clauses per rule.

Run:  ../FormalGen/.venv/bin/python -u exact_report.py > exact_report.txt      about 6 min; changes no other file
"""
import json
import pathlib
import time

from z3 import Or, Not, sat

import kernel

HERE = pathlib.Path(__file__).resolve().parent
read, rep = (json.load(open(HERE / f)) for f in ("flower_read.json", "flower_repaired.json"))
t0 = time.time()
say = lambda *a: print(*a, f"  [{time.time() - t0:.0f} s]", flush=True)

s, opt, on, _ = kernel.build(read, terms=0)
say("claimed interactions only, any rule: smallest clash =", kernel.conflict(s, on))
s, opt, on, add = kernel.build(rep, terms=0)
G = list(on.values())
say("with the six repairs, any rule: required, forbidden =", kernel.required_forbidden(s, opt, G))

# Every wiring that fits with a capped rule also fits with any rule, so count those first (fast),
# then let the exact solver find only the ones the cap missed.
s4, opt4, on4, _ = kernel.build(rep, terms=4)
W = kernel.survivors(s4, opt4, list(on4.values()), 10 ** 6)
say(f"survivors with rules of at most 4 groups: {len(W):,}")
s.push()
for w in W:
    s.add(Or([Not(l) for l in w]))
more = kernel.survivors(s, opt, G, 10 ** 6)
s.pop()
say(f"survivors the cap missed: {len(more):,}; survivors with any rule: {len(W) + len(more):,} of {kernel.wirings(rep):,}")
gs = [add({"name": f"?lfy={v}", "ko": ["LFY"], "where": "w1", "final": {"AP1": v}}) for v in (0, 1)]
left = [sum(s.check(G + [g] + w) == sat for w in W + more) for g in gs]
say(f"knock out LFY, read AP1 in whorl 1, any rule: left if off / if on = {left}")
say("single unclaimed interactions that repair the claimed set, any rule:",
    [f"{a} {'->' if sg == '+' else '-|'} {b}" for a, b, sg, *_ in kernel.repairs(read, terms=0)])
