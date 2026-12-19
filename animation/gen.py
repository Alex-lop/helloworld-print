"""Data for the animation, straight from the kernel: for every wiring, which experiment
group rules it out first.

Run:  ../FormalGen/.venv/bin/python gen.py [spec.json]      writes data.js next to this file
"""
import json
import pathlib
import sys
import time

from z3 import Not, sat

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kernel"))
import kernel  # noqa: E402

spec = json.load(open(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / "kernel/abc_seed.json"))
s, opt, on = kernel.build(spec)
E = list(opt.values())
edges = [[a, b, sg] for a, b, sg, kind, *_ in spec["interactions"] if kind != "definite"]
assert len(edges) == len(E)

# One beat per genotype (same knock-outs and forced-on genes), in file order, wild type last.
# The order is a choice for the picture: the survivors are the same in any order, but each
# wiring is shown struck by the first beat that rules it out. Wild type first would take
# 49,152 to 1,360 in one beat and leave three of the mutant beats striking nothing.
groups = {}
for x in spec["experiments"]:
    groups.setdefault((tuple(x.get("ko", [])), tuple(x.get("oe", []))), []).append(x)
if ((), ()) in groups:
    groups[(), ()] = groups.pop(((), ()))


def organ(state):
    """Textbook ABC reading of a final state: A = AP1, B = AP3 and PI, C = AG."""
    abc = (bool(state.get("AP1")), bool(state.get("AP3") and state.get("PI")), bool(state.get("AG")))
    return {(1, 0, 0): "sepal", (1, 1, 0): "petal", (0, 1, 1): "stamen", (0, 0, 1): "carpel"}.get(abc)


whorls = list(spec.get("contexts", {}))


def flower(ko, oe, xs, base):
    organs = list(base)  # whorls with no result for this genotype stay wild type
    for x in xs:
        if x.get("start") in whorls:
            clamp = {**{g: 0 for g in ko}, **{g: 1 for g in oe}}
            organs[whorls.index(x["start"])] = organ({**x["final"], **clamp})
    return organs


wild = flower((), (), groups.get(((), ()), []), [None] * len(whorls))
beats = []
for (ko, oe), xs in groups.items():
    organs = flower(ko, oe, xs, wild)
    beats.append({"ko": list(ko), "oe": list(oe), "organs": organs,
                  "results": len(xs), "guards": [on[x["name"]] for x in xs]})
assert len(beats) <= 9, "fate is one digit per wiring"

# fate[m] = "." not a wiring (one regulator with both signs), k = ruled out at beat k,
#           len(beats) = survives everything.   ~0.3 ms per check, about a minute in all.
t0, fate, upto = time.time(), [], []
for b in beats:
    upto.append((upto[-1] if upto else []) + b["guards"])
for m in range(2 ** len(E)):
    lits = [e if m >> i & 1 else Not(e) for i, e in enumerate(E)]
    if s.check(lits) != sat:
        fate.append(".")
        continue
    k = 0
    while k < len(beats) and s.check(lits + upto[k]) == sat:
        k += 1
    fate.append(str(k))

start = sum(f != "." for f in fate)
for k, b in enumerate(beats):
    b["left"] = sum(f != "." and int(f) > k for f in fate)
    del b["guards"]
alive = [m for m, f in enumerate(fate) if f == str(len(beats))]
required = [i for i in range(len(E)) if all(m >> i & 1 for m in alive)]
forbidden = [i for i in range(len(E)) if not any(m >> i & 1 for m in alive)]

# Check against the kernel's own answers.
G = list(on.values())
assert len(alive) == kernel.count(s, opt, G), "survivor count differs from kernel.count"
name = lambda i: list(opt)[i]
req, forb = kernel.required_forbidden(s, opt, G)
assert ([name(i) for i in required], [name(i) for i in forbidden]) == (req, forb)

data = {"genes": spec["genes"], "edges": edges, "start": start, "wild": wild, "beats": beats,
        "required": required, "forbidden": forbidden, "fate": "".join(fate)}
(HERE / "data.js").write_text("// Written by gen.py from the kernel. Do not edit by hand.\n"
                              "window.DATA = " + json.dumps(data) + ";\n")
print(f"{time.time() - t0:.0f} s. start {start:,}")
for b in beats:
    print(f"  {b['left']:>7,} left after ko={b['ko']} oe={b['oe']} ({b['results']} results) {b['organs']}")
print("required:", req, "\nforbidden:", forb)
