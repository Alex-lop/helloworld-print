"""The replay: the 20 published results sealed and revealed one per lap, through LabLoop.

A lap is one published experiment (a genotype in a whorl) and one plate column: a well per gene
it reads, plus LabLoop's blank and reference. The kernel's score() picks which sealed experiment
to reveal; LabLoop's Campaign records it, its bench plan prints the column, and an Oracle
subclass is the only door to the published values. Each result sharpens the next choice. The
baseline is the same loop with a random pick.

Every result is real (REPLAYED, quoted from an abstract with its PMID); only the order is under
test. The model space is the repaired one, which was built knowing all 20 results.

Run:  .venv/bin/python -B -u replay.py > replay_log.txt      about 5 minutes; reads ../kernel and ../LabLoop/src
Writes replay.json, replay_report.txt, replay_history.csv, replay_bench_plans.txt, cert_replay/ and
flower_campaign.json, all before the network counts, which take ~3 minutes a lap under the cap
and rewrite the two summary files when done.
"""
import json
import pathlib
import random
import re
import statistics
import sys
import time

import numpy as np
import pandas as pd
from z3 import Not, sat

HERE = pathlib.Path(__file__).resolve().parent
K = HERE.parent / "kernel"
sys.path.insert(0, str(K))
sys.path.append(str(HERE.parent.parent / "LabLoop" / "src"))  # read-only checkout next to this repo

import certify  # noqa: E402  only solve() and lean(), as in run.py
import kernel  # noqa: E402
from labloop.benchplan import bench_plan, printable  # noqa: E402
from labloop.campaign import Campaign  # noqa: E402
from labloop.oracle import Oracle  # noqa: E402
from labloop.policies import Suggestion  # noqa: E402
from labloop.space import ConditionSpace  # noqa: E402

SAMPLE = 100  # ponytail: the picker scores on the first 100 fitting networks the solver finds, not a uniform sample
SEEDS = 100
KSEEDS = 6  # the kernel's order again under Z3 seeds 0-5: its sample of networks moves with the solver's state
CERT = HERE / "cert_replay"
OBJECTIVE = "readout on (1) / off (0)"

t0 = time.time()
say = lambda *a: print(*a, f"  [{time.time() - t0:.0f} s]", flush=True)  # noqa: E731
spec = json.load(open(K / "flower_repaired.json"))
exps = {x["name"]: x for x in spec["experiments"]}
s, opt, on, add = kernel.build(spec)
guard = dict(on)  # one switch per published result: a result is "revealed" when its switch is in the list

# The pool: one row per gene a published experiment reads. 45 rows, 20 experiments.
pool = pd.DataFrame([{"genotype": x["name"].rsplit(" ", 1)[0].replace(" 35S::", "+"),  # fits LabLoop's 15-character sheet cell
                      "whorl": x["where"], "readout": g, "experiment": x["name"]}
                     for x in spec["experiments"] for g in x["final"]])
space = ConditionSpace.from_table(pool, ["genotype", "whorl", "readout"])
rows = {n: np.flatnonzero(pool.experiment == n) for n in exps}
# What the picker may see: an experiment's conditions and which genes it reads, never the values.
sealed = {n: {"name": n, "ko": x["ko"], "oe": x["oe"], "where": x["where"], "final": dict.fromkeys(x["final"])}
          for n, x in exps.items()}


def sources(x, gene):
    """The quotes behind one readout: those naming the gene, else the organ-identity ones."""
    return [c for c in x["src"] if c["says"].startswith(gene + "=")] or [c for c in x["src"] if "=" not in c["says"]]


class Published(Oracle):
    """The 45 published readouts with their PMIDs and sentences. Sealed: run() is the only way to
    a value and calls counts wells. A "not both on" result is revealed with its experiment's wells
    and filed as a note; it is not a well."""

    name = "published results (REPLAYED)"

    def __init__(self):
        super().__init__()
        self._y = np.array([exps[r.experiment]["final"][r.readout] for r in pool.itertuples()], dtype=float)
        self.receipts, self.notes = {}, {}

    def _measure(self, idx):
        for i in idx:
            x = exps[pool.experiment[i]]
            self.receipts[i] = sources(x, pool.readout[i])
            if x["final_not_all"]:
                self.notes[x["name"]] = x["final_not_all"]
        return self._y[idx]


def proved(visible):
    return kernel.required_forbidden(s, opt, [guard[n] for n in visible])[0]


seen, top = {}, []  # per lap: networks left per sealed readout (off, on); the best score


def score(x, G, S):
    """What a sealed experiment is expected to rule out, judged from its conditions alone: for
    each gene it reads, the share of sampled networks the worse of the two outcomes removes."""
    total = 0.0
    s.push()
    for r in x["final"]:
        gs = [add({"name": f"?{x['name']}|{r}={v}", "ko": x.get("ko", []), "oe": x.get("oe", []),
                   "where": x["where"], "final": {r: v}}) for v in (0, 1)]
        left = [sum(s.check(G + [g] + w) == sat for w in S) for g in gs]
        seen[x["name"], r] = left  # the one line added since the 3:20 PM run: keeps the counts for the prediction
        total += min(len(S) - left[0], len(S) - left[1]) / len(S)
    s.pop()
    return total


def kernel_pick(visible, hidden):
    G = [guard[n] for n in visible]
    S = kernel.survivors(s, opt, G, cap=SAMPLE)
    seen.clear()
    sc = {n: score(sealed[n], G, S) for n in hidden}
    pick = max(hidden, key=sc.get)
    top.append(sc[pick])
    why = (f"rules out the most of {len(S)} sampled fitting networks whatever it shows "
           f"(score {sc[pick]:.2f}, best of {len(hidden)} sealed)" if sc[pick] else
           f"every sealed experiment scores 0 on the {len(S)} sampled networks: first in list order")
    # predicted = share of the sampled networks that fit ON, of those that fit either outcome
    return pick, why, {r: on_ / (off + on_) if off + on_ else float("nan") for (n, r), (off, on_) in seen.items() if n == pick}


def replay(pick_of, policy, sheets=None):
    """One campaign: reveal one experiment per lap through LabLoop until none is sealed."""
    oracle = Published()
    camp = Campaign(space, oracle, objective=OBJECTIVE, batch_size=1, policy=policy)
    visible, hidden, curve, laps = [], list(exps), [0], []
    while hidden:
        name, why, p = pick_of(visible, hidden)
        idx = rows[name]
        mu = np.full(len(pool), np.nan)
        if p:
            mu[idx] = [p[g] for g in pool.readout.iloc[idx]]
        rnd = camp.observe(Suggestion(idx, mu, np.sqrt(mu * (1 - mu)), reason=why))
        got = {"final": dict(zip(pool.readout.iloc[idx], rnd.measured.astype(int).tolist())),
               "final_not_all": oracle.notes.get(name, [])}
        assert got == {k: exps[name][k] for k in got}, name  # the switch was compiled from the same papers
        visible.append(name)
        hidden.remove(name)
        now = proved(visible)
        curve.append(len(now))
        if sheets is None:
            continue
        lap = len(visible)
        plan = bench_plan(camp, column=(lap - 1) % 12 + 1, plate=(lap - 1) // 12 + 1)
        wells = [{"well": w.well, "index": int(w.condition_index), "readout": w.readout, "predicted_on": None if np.isnan(w.predicted) else round(float(w.predicted), 3),
                  "predicted_sd": None if np.isnan(w.predicted) else round(float(w.predicted_sd), 3), "measured": int(w.measured),
                  "pmids": list(dict.fromkeys(c["pmid"] for c in oracle.receipts[w.condition_index])),
                  "sentences": list(dict.fromkeys(c["sentence"] for c in oracle.receipts[w.condition_index]))}
                 for w in plan[plan.role == "sample"].itertuples()]
        note = " ".join(f"not both {' and '.join(g)} on" for g in got["final_not_all"]) or None
        sheet = printable(plan, objective=OBJECTIVE) + "\nReplayed: " + "   ".join(
            f"{w['well']} {w['readout']} {'ON' if w['measured'] else 'OFF'} (PMID {', '.join(w['pmids'])})" for w in wells) + (
            f"\nNote (not a well): {note}" if note else "")
        sheets.append(sheet)
        print("\n" + sheet + "\n")
        new = [n for n in now if n not in laps[-1]["proved_so_far"]] if laps else now
        laps.append({"lap": lap, "plate": int(plan.plate[0]), "column": (lap - 1) % 12 + 1, "experiment": name,
                     "genotype": pool.genotype[idx[0]], "whorl": exps[name]["where"], "score": round(top[-1], 3), "reason": why,
                     "wells": wells, "controls": plan[plan.role != "sample"][["well", "note"]].to_dict("records"),
                     "note": note, "oracle_calls": oracle.calls, "timestamp": str(rnd.timestamp),
                     "proved_so_far": now, "newly_proved": [{"interaction": n} for n in new]})
        say(f"lap {lap}: {name}, {len(wells)} wells; proved {len(now)}" + (f", new: {', '.join(new)}" if new else ""))
    return camp, oracle, visible, curve, laps


target_set = proved(list(exps))
target = len(target_set)
first = lambda curve: curve.index(target)  # noqa: E731  laps until everything provable is proved
say(f"{len(exps)} published results sealed in {len(pool)} wells; {target} interactions are proved once all are revealed")

sheets = []
camp, oracle, order, curve, laps = replay(kernel_pick, "kernel (discovery)", sheets)
assert oracle.calls == len(pool) and sorted(laps[-1]["proved_so_far"]) == sorted(target_set)
say(f"kernel's order: all {target} proved after {first(curve)} laps")

# The receipt at the lap where each interaction is first proved, from only the results revealed
# so far: CNF -> CaDiCaL's LRAT proof -> Lean's verified checker.
CERT.mkdir(exist_ok=True)
for lap in laps:
    if not lap["newly_proved"]:
        continue
    sk, optk, onk, _ = kernel.build({**spec, "experiments": [exps[n] for n in order[:lap["lap"]]]})
    assert sk.check(list(onk.values())) == sat  # also loads the solver: a QF_FD solver lists no assertions before its first check
    for item in lap["newly_proved"]:
        stem = CERT / re.sub(r"\W+", "_", item["interaction"])
        assert certify.solve(sk, list(onk.values()) + [Not(optk[item["interaction"]])], stem) == 20, item
        item.update(kind="required", lean_checked=certify.lean(stem),
                    files=[f"cert_replay/{stem.name}.cnf", f"cert_replay/{stem.name}.lrat"])
        assert item["lean_checked"], item
        say(f"Lean-checked  lap {lap['lap']:2}  {item['interaction']}   (cert_replay/{stem.name}.cnf, from {lap['lap']} results)")

zero = sum(v == 0 for v in top)
spread, orders = [first(curve)], [order]
for k in range(1, KSEEDS):  # same picker, same loop; only the solver's seed differs
    s, opt, on, add = kernel.build(spec)
    s.set("random_seed", k)
    guard = dict(on)
    _, o, ok, c, _ = replay(kernel_pick, "kernel (discovery)")
    assert o.calls == len(pool) and c[-1] == target
    spread.append(first(c))
    orders.append(ok)
    say(f"kernel's order, solver seed {k}: all {target} proved after {spread[-1]} laps; first pick {ok[0]}")

curves = []
for seed in range(SEEDS):
    rng = random.Random(seed)
    _, o, _, c, _ = replay(lambda visible, hidden: (rng.choice(hidden), f"random pick, seed {seed}", None), "random")
    assert o.calls == len(pool)
    curves.append(c)
rlaps = [first(c) for c in curves]
assert curve[-1] == target and all(c[-1] == target for c in curves)  # same end state whatever the order
mean = [round(sum(c[i] for c in curves) / SEEDS, 2) for i in range(len(curve))]
say(f"random order, {SEEDS} seeds: median {statistics.median(rlaps)} laps, best {min(rlaps)}, worst {max(rlaps)}")
# Control: the spec's list order with no picker, which is where a pick falls when every score is 0.
listed = {k: [len(proved(o[:i])) for i in range(len(o) + 1)] for k, o in (("forward", list(exps)), ("reversed", list(exps)[::-1]))}
say(f"list order alone: all {target} proved after {first(listed['forward'])} laps, {first(listed['reversed'])} reversed")

# The kernel's order in the shape LabLoop's interface reads (CampaignData, frontend/lib/types.ts on GitHub).
fixed, rv, cv = {"readout": "AG"}, "genotype", "whorl"
levels = {v.name: [str(x) for x in v.levels] for v in space.variables}
cell = {(r.genotype, r.whorl): i for i, r in pool.iterrows() if r.readout == fixed["readout"]}
grid = [[cell.get((a, b), -1) for b in levels[cv]] for a in levels[rv]]
done = laps[first(curve) - 1]
ui = {"dataset": "flower_replay", "title": "The replay: 20 published flower experiments in the kernel's order",
      "objective": f"interactions proved (of {target}); each well reads one gene, on (1) or off (0)", "unit": "proved",
      "optimum": target, "poolSize": len(pool), "batchSize": max(len(x["wells"]) for x in laps), "policy": "kernel",
      "variables": [{"name": v.name, "kind": v.kind, "levels": levels[v.name]} for v in space.variables],
      "slice": {"rowVar": rv, "colVar": cv, "fixed": fixed, "rows": levels[rv], "cols": levels[cv], "index": grid,
                "truth": [[None if i < 0 else float(exps[pool.experiment[i]]["final"][pool.readout[i]]) for i in row]
                          for row in grid]},
      "rounds": [{"number": x["lap"], "reason": x["reason"], "timestamp": x["timestamp"], "experimentsUsed": x["oracle_calls"],
                  "bestSoFar": len(x["proved_so_far"]), "surface": None,
                  "picks": [{"index": w["index"], "well": w["well"], "condition": {k: str(v) for k, v in space.describe(w["index"]).items()},
                             "predicted": w["predicted_on"], "predictedSd": w["predicted_sd"], "measured": w["measured"]}
                            for w in x["wells"]]} for x in laps],
      "best": {"condition": {"genotype": done["genotype"], "whorl": done["whorl"]}, "value": target,
               "experiments": done["oracle_calls"]},
      "note": "A round is one lap: one published experiment, one plate column. bestSoFar is interactions proved, "
              "not a readout. Every measured value is REPLAYED from a paper (replay.json has the PMIDs)."}
(HERE / "flower_campaign.json").write_text(json.dumps(ui, indent=1) + "\n")
camp.history().to_csv(HERE / "replay_history.csv", index=False)
(HERE / "replay_bench_plans.txt").write_text("\n\n".join(sheets) + "\n")
CAP = 100_000


def write(left):
    """replay.json and replay_report.txt from the same numbers, so they cannot disagree. left: networks per lap or None."""
    label = left and [f"{n:,}" if n < CAP else f"{CAP:,}+" for n in left]
    D = {
        "what": "The replay: the 20 published results sealed and revealed one per lap through LabLoop's Campaign, "
                "the kernel's score() picking, against a random pick in the same loop.",
        "status": "REPLAYED: every readout is a published result with its PMID. Nothing in the replay is simulated.",
        "results": len(exps), "wells": len(pool), "sample": SAMPLE, "seeds": list(range(SEEDS)),
        "proved_at_end": sorted(target_set),
        "kernel": {"laps_to_all": first(curve), "proved_per_lap": curve, "order": order,
                   "solver_seeds": list(range(KSEEDS)), "laps_to_all_per_solver_seed": spread,
                   "laps_to_all_median_over_seeds": statistics.median(spread), "order_per_solver_seed": orders,
                   "zero_score_laps": zero, "networks_left_per_lap": left, "networks_left_labels": label,
                   "networks_left_cap": CAP, "laps": laps},
        "list_order": {k: {"laps_to_all": first(c), "proved_per_lap": c} for k, c in listed.items()},
        "random": {"laps_to_all_median": statistics.median(rlaps), "best": min(rlaps), "worst": max(rlaps),
                   "matched_or_beat_kernel": sum(n <= first(curve) for n in rlaps),
                   "matched_or_beat_kernel_median": sum(n <= statistics.median(spread) for n in rlaps), "of": SEEDS,
                   "mean_proved_per_lap": mean, "laps_to_all_per_seed": rlaps},
        "caveats": [
            "Only the order is tested: the model space was built knowing all 20 results.",
            f"Early laps: after laps 1-4 the kernel's order has proved {curve[1:5]}, random {mean[1:5]} on average. "
            "In the 3:20 PM run (12 laps) the kernel's order proved nothing in its first four laps, where random "
            "proved 1.3 on average.",
            "One case: 20 experiments on one flower network.",
            f"The picker scores on the first {SAMPLE} fitting networks the solver finds, not a uniform sample.",
            f"The kernel's number moves with which {SAMPLE} networks the solver lists first, and that moves with "
            "incidental process state: the 3:20 PM script gave 12 laps; the same file copied to another folder gives "
            f"10, and 12 again with LabLoop's libraries imported. Under {KSEEDS} solver seeds the kernel's order "
            f"needs {spread} laps (median {statistics.median(spread)}). Quote the spread, not one run.",
        ] + ([f"In {zero} of {len(exps)} laps of the run shown, every sealed experiment scored 0 on the sample "
              f"and the pick fell to the spec's list order. List order alone, with no picker, needs "
              f"{first(listed['forward'])} laps ({first(listed['reversed'])} reversed), against random's median of "
              f"{statistics.median(rlaps)}."] if zero else []),
        "controls": "Blank and reference are LabLoop's default wells; what they mean for a gene readout is not settled.",
        "lap_1": "The LFY knockout (loop/run.py, lap1.json) is SIMULATED and separate: the experiment the loop asks for "
                 "after the replay, which none of these papers ran.",
        "files": ["replay.json", "replay_report.txt", "replay_history.csv", "replay_bench_plans.txt", "cert_replay/",
                  "flower_campaign.json"],
    }
    r = D["random"]
    L = [D["what"], D["status"], "",
         f"Kernel's order (solver seed 0, the run shown lap by lap): all {target} interactions proved after {first(curve)} laps.",
         f"  under {KSEEDS} solver seeds: {spread} laps (median {statistics.median(spread)})",
         f"  proved after each lap: {curve}"]
    L += [f"  networks left after each lap, 0-20 (cap {CAP:,}): {', '.join(label)}"] if left else []
    for lap in laps:
        w = "  ".join(f"{x['readout']} {'ON' if x['measured'] else 'off'} (pred {x['predicted_on']})" for x in lap["wells"])
        new = ", ".join(n["interaction"] for n in lap["newly_proved"])
        L.append(f"  lap {lap['lap']:2}  plate {lap['plate']} col {lap['column']:2}  {lap['experiment']:20} {w}"
                 + (f"  [{lap['note']}]" if lap["note"] else "") + f"  -> proved {len(lap['proved_so_far'])}"
                 + (f", new: {new}" if new else ""))
    L += ["", "Certificates (Lean-checked, each from only the results revealed by its lap):"]
    L += [f"  lap {lap['lap']:2}  {n['interaction']:12}  {n['files'][0]}" for lap in laps for n in lap["newly_proved"]]
    L += ["", f"Random order, {SEEDS} seeds, same loop: all {target} proved after {r['laps_to_all_median']} laps (median), "
          f"best {r['best']}, worst {r['worst']}; as fast as the kernel's run shown or faster in "
          f"{r['matched_or_beat_kernel']} of {SEEDS}, as fast as its median or faster in {r['matched_or_beat_kernel_median']}.",
          f"  mean proved after each lap: {mean}",
          f"List order alone, no picker: all {target} proved after {first(listed['forward'])} laps "
          f"({first(listed['reversed'])} reversed); proved after each lap: {listed['forward']}", "", "Caveats:"] + [f"  - {c}" for c in D["caveats"]]
    L += [f"  - {D['controls']}", f"  - {D['lap_1']}", "", f"Files: {', '.join(D['files'])}"]
    (HERE / "replay.json").write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
    (HERE / "replay_report.txt").write_text("\n".join(L) + "\n")
    say("wrote " + ", ".join(D["files"]) + ("" if left else " (network counts next)"))


write(None)

# Networks left after each lap of the kernel's order: what score() really optimises. Counted
# backwards, since a count only falls as results are added: once one hits the cap, all earlier do.
sc_, optc, onc, _ = kernel.build(spec)
left = []
for k in range(len(order), -1, -1):
    left.insert(0, CAP if left and left[0] == CAP else kernel.count(sc_, optc, [onc[n] for n in order[:k]], cap=CAP))
    say(f"networks left after lap {k}: {left[0]:,}{'+' if left[0] == CAP else ''}")
assert left[-1] == 88_404  # kernel/exact_report.txt
write(left)
