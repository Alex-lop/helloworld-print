"""Data for the film, from the kernel's files and the one lap the joint loop really ran.

Run:  python3 gen.py        writes data.js next to this file

Reads ../kernel, ../loop, ../demo/data.js and ../../LabLoop/README.md (all read-only) and
asserts every number against the file it comes from, so a stale figure stops the build
instead of reaching a frame. Nothing here solves or re-plans: `loop/run.py` did that.
"""
import json
import pathlib
import re
import statistics

HERE = pathlib.Path(__file__).resolve().parent
K = HERE.parent / "kernel"
LOOP = HERE.parent / "loop"
LL = HERE.parent.parent / "LabLoop"

ARROW = {"+": "→", "-": "⊣"}
load = lambda p: json.loads(pathlib.Path(p).read_text())
text = lambda p: pathlib.Path(p).read_text()


def demo_data():
    s = text(HERE.parent / "demo" / "data.js")
    return json.loads(s[s.index("{"):].rstrip().rstrip(";"))


def want(cond, msg):
    if not cond:
        raise SystemExit(f"gen.py: {msg}")


# ---------------------------------------------------------------- the kernel's numbers
D = demo_data()
EXACT, CERT, SCORE, NEXT = (text(K / f) for f in
                            ("exact_report.txt", "cert_report.txt", "score_report.txt", "flower_next.txt"))
findings, rejected, abstracts = (load(K / f) for f in ("findings.json", "rejected.json", "abstracts.json"))
spec = load(K / "flower_repaired.json")
claimed = load(K / "flower_read.json")

name = lambda e: f"{e['a']} {ARROW[e['sign']]} {e['b']}"
edges = [{**e, "name": name(e), "n_src": len(e["src"])} for e in D["edges"]]

# Every count on screen, checked against the report that produced it.
want(f"{D['fixed']['fit']:,} of {D['fixed']['possible']:,}" in EXACT.replace("survivors with any rule: ", ""),
     f"survivor count {D['fixed']['fit']} not in exact_report.txt")
want(str(D["next"]["off"]["left"]) in EXACT and str(D["next"]["on"]["left"]) in EXACT, "LFY split not in exact_report.txt")
want(len(D["hole"]["clash"]) == 4 and "smallest clash" in EXACT, "clash not in exact_report.txt")
want(CERT.count("Lean-checked  required") == len(D["fixed"]["proved"]) == 7, "proved count != cert_report.txt")
want("18 open interactions are satisfiable both ways" in CERT, "open-interaction control line changed")
want(len(abstracts) == D["reader"]["abstracts"] == 300, "abstract count")
want(len(findings) == D["reader"]["kept"] == 128, "kept findings")
want(len(rejected) == D["reader"]["rejected"] == 37, "rejected findings")
want(len(findings) + len(rejected) == 165, "165 findings read")
want(sum(e["repair"] for e in edges) == 6, "six repairs")
want(len([e for e in edges if not e["repair"]]) == D["hole"]["arrows"] == 19, "19 claimed arrows")
want(len(edges) == D["fixed"]["arrows"] == 25, "25 arrows after the repairs")

ascii_name = lambda e: f"{e['a']} {'->' if e['sign'] == '+' else '-|'} {e['b']}"
proved = [edges[i]["name"] for i in D["fixed"]["proved"]]
for i in D["fixed"]["proved"]:
    want(f"Lean-checked  required   {ascii_name(edges[i])}" in CERT,
         f"{edges[i]['name']} has no Lean-checked certificate")
clash = [D["exps"][i]["name"] for i in D["hole"]["clash"]]
want(all(c in EXACT for c in clash), "clashing experiments not in exact_report.txt")

# The published 2004 network, for the "6 of 7, 0 wrong" line.
m = re.search(r"proved \(in every surviving network\): 7\s+\{'in published': (\d+), 'cannot score': (\d+)\}", SCORE)
want(m and m.group(1) == "6", "score_report.txt no longer says 6 of 7 proved are in the published network")
want("AG -> AP3    in published" in SCORE, "AG -> AP3 is no longer scored as in the published network")

# --------------------------------------------------------------- the next-experiment ranking
rank = []
for line in NEXT.splitlines():
    m = re.match(r"\s+([\d.]+)%\s+(.+?)\s+(\(exact\))?\s*\((\d[\d,]*) / (\d[\d,]*)\)\s*$", line)
    if m:
        rank.append({"share": float(m.group(1)), "label": m.group(2).strip(),
                     "exact": bool(m.group(3)), "off": int(m.group(4).replace(",", "")),
                     "on": int(m.group(5).replace(",", ""))})
want(len(rank) == 12, f"expected 12 ranked experiments, parsed {len(rank)}")
top = rank[0]
want(top["label"] == "knock out LFY in w1, read AP1" and top["off"] == top["on"] == 44202,
     "the top experiment is no longer the LFY knockout with an even split")
want(top["share"] == D["next"]["share"] == 50.0, "top share")

decided = {}
for line in NEXT.splitlines():
    m = re.match(r"\s*((?:knock out|overexpress) \w+ in w\d, read \w+): (always on|always off|no steady state)$", line)
    if m:
        decided[m.group(1)] = m.group(2)
want(len(decided) == 249, f"expected 249 already-decided experiments, parsed {len(decided)}")

# --------------------------------------------------------- the pool, exactly as the kernel builds it
READ = [g for g in spec["genes"] if g not in spec["inputs"]]
done = {(tuple(x.get("ko", [])), tuple(x.get("oe", [])), x.get("where"), g)
        for x in spec["experiments"] if isinstance(x.get("where"), str) for g in x.get("final", {})}
pool = []
for kind in ("ko", "oe"):
    for g in spec["genes"]:
        for ctx in spec["contexts"]:
            for r in READ:
                key = ((g,), (), ctx, r) if kind == "ko" else ((), (g,), ctx, r)
                if r != g and key not in done:
                    pool.append({"perturbation": f"{g} {'knockout' if kind == 'ko' else 'overexpression'}",
                                 "whorl": ctx, "readout": r,
                                 "label": f"{'knock out' if kind == 'ko' else 'overexpress'} {g} in {ctx}, read {r}"})
labels = {p["label"] for p in pool}
# flower_next.txt prints every decided experiment but only the twelve best of the rest.
want(decided.keys() <= labels and {r["label"] for r in rank} <= labels,
     "flower_next.txt names experiments that are not in the candidate pool")
want(len(pool) > len(decided) + len(rank), f"pool is {len(pool)}, smaller than the ranking it should contain")

# --------------------------------------------- the handoff: the lap the joint loop really ran
# loop/run.py did this: the kernel's pick, planned and recorded by LabLoop, answered by a
# sealed hidden network, counted again by the solver. Nothing here re-runs it.
lap = load(LOOP / "lap1.json")
REPORT, SHEETFILE = text(LOOP / "loop_report.txt"), text(LOOP / "bench_plan_round1.txt")
want(lap["pick"] == top["label"], f"the lap ran {lap['pick']!r}, the ranking's best is {top['label']!r}")
want(lap["left_before"] == D["fixed"]["fit"] == 88404, "the lap started from a different survivor count")
want(lap["left_after"] == D["next"]["off"]["left"] == 44202, "the lap's result does not match the kernel's split")
want(lap["measured"] == 0 and lap["status"] == "SIMULATED", "the readout or its status changed")
want(lap["sheet"].strip() == SHEETFILE.strip(), "lap1.json and bench_plan_round1.txt disagree")
want(lap["proved_before"] == [ascii_name(edges[i]) for i in D["fixed"]["proved"]], "proved-before list changed")
want(len(lap["proved_after"]) == 8 and lap["proved_after"][:7] == lap["proved_before"], "the lap no longer proves one more")
gained = lap["proved_after"][7]
want(gained == "LFY -> AP1" and lap["new_proved"][gained]["lean_checked"],
     f"the arrow the lap proved is {gained}, Lean-checked = {lap['new_proved'][gained].get('lean_checked')}")
for f in lap["new_proved"][gained]["files"]:
    want((LOOP / "cert" / f).exists(), f"loop/cert/{f} is missing")
want(f"Lean-checked  required   {gained}" in REPORT, "loop_report.txt does not record the Lean check")
m = re.search(r"pool: (\d+) open experiments", REPORT)
want(m, "loop_report.txt no longer says how big the pool was")
poolsize = int(m.group(1))
# Several laps against the random picker were not run, so the film says nothing about them.
want("round 2" not in REPORT.lower(), "loop_report.txt now has more laps — scene 6 can gain the random-picker line")

sheet = lap["sheet"]
plate = ([{"well": lap["well"], "role": "sample", "perturbation": "LFY knockout", "whorl": "w1",
           "readout": "AP1", "predicted": lap["predicted_on"], "measured": lap["measured"]}]
         + [{"well": c["well"], "role": "neg" if "blank" in c["note"] else "pos", "note": c["note"]}
            for c in lap["controls"]])
want([r["role"] for r in plate] == ["sample", "neg", "pos"], "the plate no longer has one sample and two controls")

# ------------------------------------------------------- LabLoop's own numbers and own curves
# Scene 7 is the teammate's work: his exported runs, not recomputed here. These exported JSONs
# are an OLDER run than his published table below (he changed the model at 1:41 PM): the film
# keeps the run its curves were drawn from, the pitch cards quote the published table. The two
# medians differ on purpose; `pub` is the current one.
UI = LL / "frontend" / "public" / "data"
bench, camp, noise = (load(UI / f) for f in ("benchmark.json", "campaign.json", "noise.json"))
series = {s["policy"]: s for s in bench["series"]}
want(bench["poolSize"] == 3955, "LabLoop's pool is no longer 3,955 conditions")
want(series["labloop"]["medianToTarget"] == 48 and series["labloop"]["reached"] == 19,
     "LabLoop's headline run no longer reaches the target in a median of 48 over 19 of 20 seeds")
want(series["random"]["reached"] == 9, "the random baseline changed")
sd2 = next(l for l in noise["levels"] if l["noiseSd"] == 2.0)
want(sd2["policies"]["labloop"]["impossible"] == 14, "the noise study's sd-2 row changed")
labloop = {
    "conditions": bench["poolSize"], "median": series["labloop"]["medianToTarget"],
    "hit": f'{series["labloop"]["reached"]}/{bench["seeds"]}',
    "random_hit": f'{series["random"]["reached"]}/{bench["seeds"]}',
    "best": series["labloop"]["final"], "target": bench["target"], "n": bench["nExperiments"],
    "batch": bench["batchSize"],
    "curves": {k: {"mean": v["mean"], "sd": v["sd"]} for k, v in series.items() if k != "greedy"},
    "slice": camp["slice"], "rounds": [{"n": r["number"], "used": r["experimentsUsed"],
                                        "best": r["bestSoFar"],
                                        "wells": [p["well"] for p in r["picks"]],
                                        "idx": [p["index"] for p in r["picks"]]} for r in camp["rounds"]],
    "noise": {"sd": 2, "reported": sd2["policies"]["labloop"]["reported"],
              "actual": sd2["policies"]["labloop"]["actual"],
              "impossible": sd2["policies"]["labloop"]["impossible"], "seeds": noise["seeds"]},
}

# LabLoop's published table, from the dated copy in demo/ (his live README moved at 1:41 PM and
# the local checkout is behind it on purpose: the replay run imports from that checkout).
PUB = text(HERE.parent / "demo" / "labloop_results_2026-12-19.md")
for s in ("3,955 conditions",
          "| **labloop** | **99.3 +/- 1.4** | **20/20** | 28 |",
          "| greedy | 97.9 +/- 3.4 | 16/20 | **26** |",
          "| random | 92.9 +/- 5.4 | 9/20 | >80 |"):
    want(s in PUB, f"the dated LabLoop copy no longer says: {s}")
pub = {"conditions": 3955, "median": 28, "hit": "20/20", "best": "99.3 +/- 1.4",
       "greedy_hit": "16/20", "greedy_median": 26, "random_hit": "9/20",
       "asof": "19 Dec 2026", "src": "demo/labloop_results_2026-12-19.md"}

# ------------------------------------------- the replay: the 20 published results, one at a time
# The kernel's lap count moves with which networks the solver happens to list first: across
# the twelve runs in the file it ranges 9 to 17. replay.json's own caveats say to quote the
# spread, not one run, so the headline is the median POOLED over every run, and the single
# run the curve draws is only ever labelled as one run.
rp = load(LOOP / "replay.json")
RPT = text(LOOP / "replay_report.txt")
k, r, pool = rp["kernel"], rp["random"], rp["kernel"]["pooled"]
want(len(rp["proved_at_end"]) == 7 and rp["results"] == 20,
     "the replay no longer proves 7 interactions from 20 results")
want(pool["median"] == statistics.median(pool["laps_to_all"]),
     "replay.json's pooled median does not match the runs it was pooled from")
want(len(pool["laps_to_all"]) == pool["runs"] and pool["runs"] >= 12,
     "the pooled headline is no longer over all the runs that exist")
want(k["laps_to_all"] in pool["laps_to_all"],
     "the run drawn lap by lap is not one of the pooled runs")
want(k["proved_per_lap"].index(7) == k["laps_to_all"],
     "the curve shown does not reach all 7 at the lap its own figure claims")
want(len(k["proved_per_lap"]) == len(r["mean_proved_per_lap"]) == 21,
     "the replay curves are no longer 21 points (lap 0 to 20)")
want(k["proved_per_lap"][-1] == 7 and r["mean_proved_per_lap"][-1] == 7.0,
     "the replay curves no longer both end at 7")
replay = {
    "results": rp["results"], "proved": len(rp["proved_at_end"]),
    "median": pool["median"],                              # the figure to say out loud
    "runs": pool["runs"], "lo": pool["best"], "hi": pool["worst"],
    "shown": k["laps_to_all"],                             # the one run the curve draws
    "kernel_curve": k["proved_per_lap"],
    "random_median": r["laps_to_all_median"], "random_of": r["of"],
    "random_curve": r["mean_proved_per_lap"],
    "random_beat": r["matched_or_beat_kernel_pooled_median"],
    "list_order": rp["list_order"]["forward"]["laps_to_all"],   # the no-picker control
    "zero_score_laps": k["zero_score_laps"],
    "src": "loop/replay.json",
}
want(replay["median"] < replay["random_median"],
     "the kernel's pooled median no longer beats random's — the 1:58 line's claim is gone")
want("Quote the spread, not one run" in RPT,
     "replay_report.txt dropped its own instruction to quote the spread — re-read the caveats "
     "before the cards keep quoting a median")

# ------------------------------------------------------------------ scene 3: one real abstract
by_pmid = abstracts  # abstracts.json is keyed by PMID
lug = edges[0]
show = next(q for q in lug["src"] if q["pmid"] == "11058164")
want(show["sentence"] in by_pmid[show["pmid"]]["abstract"], "the quoted sentence is not in its abstract")
drop = next(r for r in rejected if r["pmid"] in by_pmid and r["sentence"] in by_pmid[r["pmid"]]["abstract"])

# LFY -> AP1: claimed, left open, and already answered in print.
lfy = edges[18]
want(lfy["name"] == "LFY → AP1" and lfy["n_src"] == 5, "edge 18 is no longer LFY -> AP1 with five sentences")
want(len({q["pmid"] for q in lfy["src"]}) == 4, "LFY -> AP1 no longer comes from four abstracts")
published = next((q for q in lfy["src"] if q["pmid"] == "10368173" and "delayed" in q["sentence"]), None)
want(published and "delayed" in published["sentence"], "PMID 10368173's 'delayed' sentence is gone")

FILM = {
    "genes": D["genes"], "inputs": D["inputs"], "full": D["full"], "edges": edges, "exps": D["exps"],
    "reader": D["reader"], "hole": {**D["hole"], "clash": clash},
    "fixed": {**D["fixed"], "proved": proved},
    "next": {**D["next"], "label": top["label"], "rank": rank, "decided": len(decided),
             "pool": poolsize, "reason": lap["reason"]},
    "lfy": {"name": lfy["name"], "src": lfy["src"], "published": published},
    "read": {"abstract": by_pmid[show["pmid"]], "quote": show, "drop": drop},
    "plate": {"rows": plate, "sheet": sheet, "readout": lap["measured"]},
    "lap": {**lap, "gained": gained, "cert": lap["new_proved"][gained]["files"][1]},
    "labloop": labloop,
    "pub": pub,
    "replay": replay,
    "score": {"proved_in": 6, "proved_of": 7, "wrong": 0},
    "end": {"proved": len(lap["proved_after"]), "open": len(edges) - len(lap["proved_after"]),
            "repo": "github.com/Alex-lop/helloworld-print"},
    "papers": [{"year": p["year"], "title": p["title"]} for p in D["papers"]],
    "cert": {"ok": "cert/LUG_AG.cnf cert/LUG_AG.lrat", "bad": "cert/LUG_AG.cnf cert/AP2_AG.lrat"},
}
out = HERE / "data.js"
out.write_text("// Written by gen.py from the kernel's files and LabLoop's bench planner. Do not edit by hand.\n"
               "window.FILM = " + json.dumps(FILM) + ";\n")
print(f"wrote {out} ({out.stat().st_size:,} bytes)")
print(f"pool {len(pool)} candidates, {len(decided)} already decided, {len(rank)} ranked")
print(sheet)
