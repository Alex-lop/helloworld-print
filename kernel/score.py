"""Score the 11-gene result against the published network (published_2004.json).

Run:  ../FormalGen/.venv/bin/python score.py          reads flower_repaired.json, changes nothing
"""
import json
import pathlib

from z3 import Not, sat

import kernel

HERE = pathlib.Path(__file__).resolve().parent
spec = json.load(open(HERE / "flower_repaired.json"))
pub = json.load(open(HERE / "published_2004.json"))
name = lambda a, b, sg: f"{a} {'->' if sg == '+' else '-|'} {b}"
P = {(a, b): sg for a, b, sg, _ in pub["interactions"]}
assert len(P) == len(pub["interactions"]), "a pair is listed twice"
core = [g for g in spec["genes"] if g not in spec["inputs"]]
shared = [g for g in spec["genes"] if g in pub["genes"]]
# what the kernel could have found: published interactions among shared genes, into a gene it models
target = {(a, b): sg for (a, b), sg in P.items() if b in core and a in shared}


def verdict(a, b, sg):
    if a not in pub["genes"] or b not in pub["genes"]:
        return f"cannot score ({a if a not in pub['genes'] else b} is not in the published network)"
    return "in published" if P.get((a, b)) == sg else "opposite sign in published" if (a, b) in P else "not in published"


s, opt, on, _ = kernel.build(spec, terms=0)  # rules of any size, so a 'does not fit' below is exact
G = list(on.values())
req, forb = kernel.required_forbidden(s, opt, G)
kind = {name(a, b, sg): "repair" if isinstance(src, str) else "claimed" for a, b, sg, _, src in spec["interactions"]}
rows = {name(a, b, sg): verdict(a, b, sg) for a, b, sg, *_ in spec["interactions"]}

print(f"published network: {len(pub['genes'])} genes, {len(P)} interactions; shared genes: {len(shared)}; "
      f"published interactions the kernel could have found: {len(target)}")
for title, names in [("proved (in every surviving network)", req),
                     ("repairs proposed by the kernel", [n for n in rows if kind[n] == "repair"]),
                     ("claimed in abstracts, left open", [n for n in rows if kind[n] == "claimed" and n not in req])]:
    tally = {}
    for n in names:
        tally[rows[n].split(" (")[0]] = tally.get(rows[n].split(" (")[0], 0) + 1
    print(f"\n{title}: {len(names)}  {tally}")
    for n in names:
        print(f"  {n:12} {rows[n]}")
missed = [(a, b, sg) for (a, b), sg in target.items() if [a, b, sg] not in [x[:3] for x in spec["interactions"]]]
found = [n for n in rows if rows[n] == "in published"]
print(f"\npublished interactions among the kernel's candidates: {len(found)} of {len(target)} "
      f"({sum(kind[n] == 'claimed' for n in found)} read from abstracts, {sum(kind[n] == 'repair' for n in found)} added as repairs)")
print("published but never a candidate:", ", ".join(name(*m) for m in missed))

# Does anything change once the missed published interactions are candidates too?
wide = {**spec, "interactions": spec["interactions"] + [[a, b, sg, "optional", "published 2004, not read from abstracts"] for a, b, sg in missed]}
s2, opt2, on2, _ = kernel.build(wide, terms=0)
G2 = list(on2.values())
req2, forb2 = kernel.required_forbidden(s2, opt2, G2)
print(f"\nwith those {len(missed)} added as candidates ({len(opt2)} optional): proved = {req2}")
print("no longer proved:", [n for n in req if n not in req2] or "none", "| newly proved:", [n for n in req2 if n not in req] or "none")
# The published wiring itself: every published interaction on, every other candidate off, SUP's left free.
want = {n: rows.get(n) == "in published" or n not in rows for n in opt2 if not n.startswith("SUP ")}
pin = lambda drop=(): [opt2[n] if yes and n not in drop else Not(opt2[n]) for n, yes in want.items()]
fits = s2.check(G2 + pin()) == sat
print(f"the published wiring (plus SUPERMAN's interactions, which it lacks) fits all {len(on2)} experiments: {fits}")
for drop in (["AG -> AP3"], ["AG -> PI"], ["AG -> AP3", "AG -> PI"], ["SUP -| AP3"]):
    ok = s2.check(G2 + pin(drop) + [Not(opt2[n]) for n in drop if n.startswith("SUP ")]) == sat
    clash = "" if ok else f"; clash: {[n for n in on2 if any(on2[n].eq(g) for g in s2.unsat_core())]}"
    print(f"  the same without {' and '.join(drop)}: {ok}{clash}")
