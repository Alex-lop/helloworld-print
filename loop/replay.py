"""Replay test: the 20 published results are sealed and revealed one per lap. Does the kernel's
pick of what to reveal next reach the 7 proved interactions sooner than a random order?

Every result here is real (quoted from an abstract); only the order is under test. The model
space is the repaired one, which was built knowing all 20 results, so this tests the picker,
not the model.

Run:  .venv/bin/python -B -u replay.py > replay_report.txt      a few minutes; reads ../kernel only
"""
import json
import pathlib
import random
import sys
import time

from z3 import sat

HERE = pathlib.Path(__file__).resolve().parent
K = HERE.parent / "kernel"
sys.path.insert(0, str(K))
import kernel  # noqa: E402

SAMPLE = 100  # ponytail: the picker scores on the first 100 fitting networks the solver finds, not a uniform sample
SEEDS = 20

t0 = time.time()
say = lambda *a: print(*a, f"  [{time.time() - t0:.0f} s]", flush=True)  # noqa: E731
spec = json.load(open(K / "flower_repaired.json"))
exps = {x["name"]: x for x in spec["experiments"]}
s, opt, on, add = kernel.build(spec)
guard = dict(on)  # one switch per published result: a result is "revealed" when its switch is in the list


def proved(visible):
    return kernel.required_forbidden(s, opt, [guard[n] for n in visible])[0]


def score(x, G, S):
    """What a sealed experiment is expected to rule out, judged from its conditions alone: for
    each gene it reads, the share of sampled networks the worse of the two outcomes removes."""
    total = 0.0
    s.push()
    for r in x["final"]:
        gs = [add({"name": f"?{x['name']}|{r}={v}", "ko": x.get("ko", []), "oe": x.get("oe", []),
                   "where": x["where"], "final": {r: v}}) for v in (0, 1)]
        left = [sum(s.check(G + [g] + w) == sat for w in S) for g in gs]
        total += min(len(S) - left[0], len(S) - left[1]) / len(S)
    s.pop()
    return total


def run(order_of):
    """Reveal one result per lap; returns the order and how many interactions are proved after each lap."""
    visible, hidden, curve = [], list(exps), [0]
    while hidden:
        pick = order_of(visible, hidden)
        visible.append(pick)
        hidden.remove(pick)
        curve.append(len(proved(visible)))
    return visible, curve


def kernel_pick(visible, hidden):
    G = [guard[n] for n in visible]
    S = kernel.survivors(s, opt, G, cap=SAMPLE)
    return max(hidden, key=lambda n: score(exps[n], G, S))


target = len(proved(list(exps)))
first = lambda curve: curve.index(target)  # noqa: E731  laps until everything provable is proved
say(f"{len(exps)} published results sealed; {target} interactions are proved once all are revealed")

order, curve = run(kernel_pick)
say(f"kernel picks: all {target} proved after {first(curve)} laps")
print("  order:", " > ".join(order))
print("  proved after each lap:", curve)

laps, curves = [], []
for seed in range(SEEDS):
    rng = random.Random(seed)
    _, c = run(lambda visible, hidden: rng.choice(hidden))
    laps.append(first(c))
    curves.append(c)
mean = [sum(c[i] for c in curves) / SEEDS for i in range(len(curve))]
say(f"random order, {SEEDS} seeds: all {target} proved after {sorted(laps)[SEEDS // 2]} laps (median), "
    f"best {min(laps)}, worst {max(laps)}")
print("  proved after each lap, mean:", [round(m, 1) for m in mean])
print(f"  seeds where random was as fast as the kernel or faster: {sum(n <= first(curve) for n in laps)} of {SEEDS}")
assert curve[-1] == target and all(c[-1] == target for c in curves)  # same end state whatever the order
