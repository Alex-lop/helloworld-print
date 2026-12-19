"""Data for the demo page, from the kernel's files and the kernel's own solver.

Run:  ../FormalGen/.venv/bin/python gen.py      writes data.js and cert/ next to this file

Reads kernel/ and writes nothing there. The certificates are made again here, in demo/cert/,
for exactly the two specs the page shows, and each one is run through Lean's verified checker.
Every count is exact: the kernel is asked for rules of any size (TERMS below), and the totals
are checked against kernel/exact_report.txt.
The slow part (23 full counts, a few minutes on all cores) is kept in .cache.json and redone
whenever the spec or kernel.py changes.
Steps 6 and 7 come from one lap of the joint loop (../loop, made by loop/run.py) and LabLoop's
own results (labloop_results_*.md here: a dated copy of the Results section of his README, taken
from GitHub, because the checkout next to this repo lags). Both are read and checked, never rerun.
"""
import csv
import datetime
import hashlib
import json
import math
import pathlib
import re
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from z3 import Not, is_true, sat, unsat

HERE = pathlib.Path(__file__).resolve().parent
K = HERE.parent / "kernel"
sys.path.insert(0, str(K))
import certify  # noqa: E402  only solve() and lean(), pointed at demo/cert
import kernel  # noqa: E402
import reader  # noqa: E402  only the gene names

CAP = 100_000  # kernel.count's cap: a count above it is shown as "100,000+"
TERMS = 0  # kernel's exact mode, rules of any size. Its capped mode (4) misses 84 of the 88,404.
ARROW = {"+": "→", "-": "⊣"}
load = lambda name: json.load(open(K / name))
READ, FIXED = load("flower_read.json"), load("flower_repaired.json")


def wirings(s, opt, guards, fixed=(), cap=None):
    """Every wiring that fits `guards`, each as a bitmask over the optional interactions.
    Same set as kernel.survivors, found by walking the choices one interaction at a time,
    so a solver call costs the same at the 80,000th wiring as at the first."""
    names = sorted(opt, key=lambda n: n not in fixed)  # the forced ones first: one branch each
    E, bit = [opt[n] for n in names], [list(opt).index(n) for n in names]
    out = []

    def witness():
        m = s.model()
        return [is_true(m.eval(e, model_completion=True)) for e in E]

    def walk(pre, wit):  # `wit` is a wiring that fits and agrees with the choices in `pre`
        lits = list(pre)
        for d in range(len(pre), len(E)):
            if cap is not None and len(out) > cap:
                return
            flip = Not(E[d]) if wit[d] else E[d]
            if s.check(guards + lits + [flip]) == sat:
                walk(lits + [flip], witness())
            lits.append(E[d] if wit[d] else Not(E[d]))
        if cap is None or len(out) <= cap:
            out.append(sum(1 << bit[d] for d, b in enumerate(wit) if b))

    if s.check(guards) == sat:
        walk([], witness())
    return out


def job(task):
    """One full count in its own process: all experiments, one dropped, or one outcome added."""
    kind, arg = task
    s, opt, on, add = kernel.build(FIXED, terms=TERMS)
    G = list(on.values())
    if kind == "drop":
        G = [g for n, g in on.items() if n != arg]
    elif kind == "outcome":
        G = G + [add(arg)]
    req, forb = kernel.required_forbidden(s, opt, G)
    masks = wirings(s, opt, G, set(req + forb), CAP if kind == "drop" else None)
    assert len(set(masks)) == len(masks)
    return {"req": req, "forb": forb, "n": len(masks), "masks": None if kind == "drop" else masks}


def selfcheck():
    spec = load("abc_read.json")  # four genes, small enough for the kernel's own counter
    s, opt, on, _ = kernel.build(spec, terms=TERMS)
    G = list(on.values())
    mine = wirings(s, opt, G)
    assert len(set(mine)) == len(mine) == kernel.count(s, opt, G), "wirings() disagrees with kernel.count"
    assert len(wirings(s, opt, G, cap=10)) == 11
    return len(mine)


def counts(next_pair):
    """The 23 full counts, from the cache when nothing they depend on has changed."""
    key = hashlib.sha256((K / "flower_repaired.json").read_bytes() + (K / "kernel.py").read_bytes()
                         + json.dumps([CAP, TERMS, next_pair]).encode()).hexdigest()
    cache = HERE / ".cache.json"
    if cache.exists():
        c = json.load(open(cache))
        if c["key"] == key:
            return c["jobs"]
    tasks = ([("all", None)] + [("drop", x["name"]) for x in FIXED["experiments"]]
             + [("outcome", x) for x in next_pair])
    with ProcessPoolExecutor() as pool:
        jobs = list(pool.map(job, tasks))
    json.dump({"key": key, "jobs": jobs}, open(cache, "w"))
    return jobs


def valid(spec):
    """Ways to keep or drop the candidate interactions, never giving one gene both signs on one target."""
    signs = {}
    for a, b, sg, *_ in spec["interactions"]:
        signs.setdefault((a, b), set()).add(sg)
    return math.prod(len(v) + 1 for v in signs.values())


def certificate(s, lits, stem):
    """CNF -> CaDiCaL's LRAT proof -> Lean's verified checker. Returns the two files and sizes."""
    assert certify.solve(s, lits, stem) == 20, f"{stem.name}: not unsatisfiable"
    assert certify.lean(stem), f"{stem.name}: LEAN REJECTED"
    return {ext: [stem.name + "." + ext, stem.with_suffix("." + ext).stat().st_size] for ext in ("cnf", "lrat")}


def stamp_page():
    """Point index.html at this exact data.js.

    GitHub Pages lets a browser keep either file for ten minutes, and the two are fetched
    separately, so after a push a stale browser can pair the new page with the old data and
    get a blank screen. The hash in the query means a new page always asks for its own data.
    """
    digest = hashlib.sha256((HERE / "data.js").read_bytes()).hexdigest()[:12]
    page = HERE / "index.html"
    html, n = re.subn(r'(<script src="data\.js)(?:\?v=[0-9a-f]+)?("></script>)', rf"\1?v={digest}\2", page.read_text())
    assert n == 1, "index.html: expected exactly one data.js script tag"
    page.write_text(html)
    return digest


def label(f):
    """One finding, as the line it becomes."""
    if "regulator" in f:
        return f"{f['regulator']} {ARROW[f['sign']]} {f['target']}"
    plant = " ".join([g.lower() for g in f["ko"]] + ["35S::" + g for g in f["oe"]]) or "wild type"
    says = f"{f['gene']} {'on' if f['value'] else 'off'}" if "gene" in f else f["organ"]
    return f"{plant} · whorl {', '.join(map(str, f['whorls']))} · {says}"


def main():
    t0 = time.time()
    small = selfcheck()
    report, exact = (K / "flower_report.txt").read_text(), (K / "exact_report.txt").read_text()
    names = [f"{a} {'->' if sg == '+' else '-|'} {b}" for a, b, sg, *_ in FIXED["interactions"]]
    exps = [x["name"] for x in FIXED["experiments"]]
    assert READ["experiments"] == FIXED["experiments"] and READ["interactions"] == FIXED["interactions"][:19]

    # ---- the hole: only what the abstracts claim ----
    s0, opt0, on0, _ = kernel.build(READ, terms=TERMS)
    G0 = list(on0.values())
    assert valid(READ) == 2 ** len(opt0) == 524_288 and s0.check(G0) == unsat, "expected 0 of 524,288"
    clash = kernel.conflict(s0, on0)
    assert clash == ["WT w3", "WT w4", "sup w1", "sup w4"], clash
    fixes = kernel.repairs(READ, terms=TERMS)
    assert len(fixes) == 6 and sorted(f[:3] for f in fixes) == sorted(e[:3] for e in FIXED["interactions"][19:])

    # ---- the repair: the six unclaimed interactions allowed as well ----
    s, opt, on, _ = kernel.build(FIXED, terms=TERMS)
    G = list(on.values())
    possible = valid(FIXED)  # 2 ** 25 would also count the wirings the solver rejects
    assert list(opt) == names
    assert possible == 18_874_368 == int(re.search(r"\(([\d,]+) wirings\)", report)[1].replace(",", ""))
    for a, b in {(e[0], e[1]) for e in FIXED["interactions"]}:
        both = [opt[n] for n in (f"{a} -> {b}", f"{a} -| {b}") if n in opt]
        assert len(both) < 2 or s.check(both) == unsat, f"{a}, {b}: both signs should be rejected"
    row = re.search(r"^(knock out|overexpress) (\w+), read (\w+) in whorl (\d), any rule: left if off / if on = \[(\d+), (\d+)\]",
                    exact, re.M)  # the kernel's first choice, counted with rules of any size
    how, gene, readout, ctx = "ko" if row[1] == "knock out" else "oe", row[2], row[3], "w" + row[4]
    pair = [{"name": f"?next={v}", how: [gene], "where": ctx, "final": {readout: v}} for v in (0, 1)]
    jobs = counts(pair)
    base, drops, outs = jobs[0], jobs[1:1 + len(exps)], jobs[-2:]

    alive = base["masks"]
    assert len(alive) == 88_404 == int(re.search(r"survivors with any rule: ([\d,]+)", exact)[1].replace(",", ""))
    req = [i for i in range(len(names)) if all(m >> i & 1 for m in alive)]
    forb = [i for i in range(len(names)) if not any(m >> i & 1 for m in alive)]
    assert ([names[i] for i in req], forb) == (base["req"], []) == kernel.required_forbidden(s, opt, G)[:1] + ([],)
    assert len(req) == 7

    # The fewest experiments that force each one. Several sets of that size can exist, so the page takes
    # the ones the kernel's report names; the certificate below checks each of them again.
    said = {m[1]: [l[4:] for l in m[2].splitlines() if not l.startswith("     ")]
            for m in re.finditer(r"^(.+) is required by these \d+ alone:\n((?:    .*\n)+)", report, re.M)}
    why = {}
    for i in req:
        why[i] = said[names[i]]
        assert len(why[i]) == len(kernel.smallest(s, on, Not(opt[names[i]]))), names[i]

    out = HERE / "cert"
    out.mkdir(exist_ok=True)
    assert certify.solve(s, G, out / "control") == 10, "control: the exported CNF must be satisfiable"
    for ext in ("cnf", "lrat"):
        (out / f"control.{ext}").unlink(missing_ok=True)
    # Each certificate covers only the results the page shows beside it, which is the stronger statement.
    certs = {i: certificate(s, [on[n] for n in why[i]] + [Not(opt[names[i]])], out / re.sub(r"\W+", "_", names[i]))
             for i in req}
    hole_cert = certificate(s0, [on0[n] for n in clash], out / "conflict")

    # ---- what the checker does with a wrong proof ----
    # Two real certificates, deliberately mismatched: one claim's formula with another claim's proof.
    # Nothing is faked; the checker is simply asked a question the proof does not answer, and says false.
    pair = sorted(certs)[:2]
    mis = out / "mismatch"
    shutil.copy(out / certs[pair[0]]["cnf"][0], mis.with_suffix(".cnf"))
    shutil.copy(out / certs[pair[1]]["lrat"][0], mis.with_suffix(".lrat"))
    assert not certify.lean(mis), "the checker accepted a proof of another claim"
    checker = {"claim": names[pair[0]], "other": names[pair[1]],
               "right": [certs[pair[0]]["cnf"][0], certs[pair[0]]["lrat"][0]],
               "wrong": ["mismatch.cnf", "mismatch.lrat"]}

    assert [o["n"] for o in outs] == [int(row[5]), int(row[6])] == [44_202, 44_202]
    share = 100 * (len(alive) - max(o["n"] for o in outs)) / len(alive)  # ruled out by the worse answer
    assert share == 50.0
    assert set(outs[0]["masks"]) | set(outs[1]["masks"]) == set(alive)

    # ---- the ranking the pick comes from (kernel/flower_next.txt, written by next_report.py) ----
    rank = [{"share": float(m[1]), "what": m[2], "exact": bool(m[3]), "off": int(m[4].replace(",", "")), "on": int(m[5].replace(",", ""))}
            for m in re.finditer(r"^ +([\d.]+)%  (.+?) +(\(exact\))? *\(([\d,]+) / ([\d,]+)\)$",
                                 (K / "flower_next.txt").read_text(), re.M)]
    assert len(rank) > 5 and rank == sorted(rank, key=lambda r: -r["share"])
    assert rank[0] == {"share": share, "what": f"{row[1]} {gene} in {ctx}, read {readout}", "exact": True,
                       "off": outs[0]["n"], "on": outs[1]["n"]}, rank[0]  # the page's pick is the top of it

    # ---- which arrows the 2004 published network also has (kernel/published_2004.json, read only) ----
    pub2004 = json.load(open(K / "published_2004.json"))
    P4 = {(a, b, sg) for a, b, sg, *_ in pub2004["interactions"]}
    in2004 = [i for i, n in enumerate(names) if (FIXED["interactions"][i][0], FIXED["interactions"][i][1], FIXED["interactions"][i][2]) in P4]
    assert names.index("AG -> AP3") in in2004, "the repair the 2004 model also has"  # a beat in the film

    def forced(o):  # what an outcome would newly prove
        return {"left": o["n"],
                "required": [names.index(n) for n in o["req"] if names.index(n) not in req],
                "forbidden": [names.index(n) for n in o["forb"]]}

    # ---- one lap with LabLoop: read from loop/, checked against this file's own counts ----
    L = HERE.parent / "loop"
    lap = json.load(open(L / "lap1.json"))
    assert lap["pick"] == f"{row[1]} {gene} in {ctx}, read {readout}", lap["pick"]  # the top of the kernel's ranking
    assert lap["status"] == "SIMULATED" and lap["measured"] in (0, 1)
    assert (lap["left_before"], lap["left_after"]) == (len(alive), outs[lap["measured"]]["n"]) == (88_404, 44_202)
    new = [n for n in lap["proved_after"] if n not in lap["proved_before"]]
    assert sorted(lap["proved_before"]) == sorted(names[i] for i in req) and len(new) == 1 == len(lap["proved_after"]) - 7
    assert list(lap["new_proved"]) == new and not lap["forbidden_after"]
    arrow = names.index(new[0])
    assert forced(outs[lap["measured"]])["required"] == [arrow], "the lap and this count disagree on what the answer proves"
    stem = L / "cert" / re.sub(r"\W+", "_", new[0])
    assert certify.lean(stem), f"{stem}: LEAN REJECTED"
    sheet = (L / "bench_plan_round1.txt").read_text().rstrip("\n")
    assert sheet == lap["sheet"]
    record = list(csv.reader(open(L / "history.csv")))
    assert len(record) == 2 and record[1][0] == "1" and float(record[1][record[0].index("readout on (1) / off (0)")]) == lap["measured"]

    # ---- the replay: the same 20 results, revealed one per lap (loop/replay.json, read not rerun) ----
    rp = json.load(open(L / "replay.json"))
    kr, pool, rnd, lo = rp["kernel"], rp["kernel"]["pooled"], rp["random"], rp["list_order"]
    assert rp["status"].startswith("REPLAYED") and rp["results"] == len(FIXED["experiments"]) == 20
    assert sorted(rp["proved_at_end"]) == sorted(names[i] for i in req), rp["proved_at_end"]  # the page's seven
    assert len(kr["proved_per_lap"]) == len(rnd["mean_proved_per_lap"]) == 21
    assert kr["proved_per_lap"][-1] == max(kr["proved_per_lap"]) == len(req)
    assert kr["proved_per_lap"].index(len(req)) == kr["laps_to_all"] == 14  # the plotted run, one run of the pool
    assert (pool["runs"], pool["median"], pool["best"], pool["worst"]) == (12, 11.5, 9, 17)  # the figure the page quotes
    assert (rnd["laps_to_all_median"], rnd["matched_or_beat_kernel_pooled_median"], rnd["of"]) == (19.0, 2, 100)
    assert (lo["forward"]["laps_to_all"], lo["reversed"]["laps_to_all"]) == (20, 18)  # the no-picker control
    replay = {"curve": kr["proved_per_lap"], "random": rnd["mean_proved_per_lap"], "run": kr["laps_to_all"],
              "median": pool["median"], "randomMedian": rnd["laps_to_all_median"], "runs": pool["runs"],
              "laps": sorted(pool["laps_to_all"]), "best": pool["best"], "worst": pool["worst"],
              "beat": rnd["matched_or_beat_kernel_pooled_median"], "of": rnd["of"],
              "rbest": rnd["best"], "rworst": rnd["worst"], "zero": kr["zero_score_laps"],
              "list": lo["forward"]["laps_to_all"], "listRev": lo["reversed"]["laps_to_all"], "results": rp["results"]}

    # ---- LabLoop's own result, copied from his README, not recomputed ----
    src, = sorted(HERE.glob("labloop_results_*.md"))  # the dated copy; one file, so there is one source
    res = src.read_text().split("## Results", 1)[1]
    yld = res.split("###", 1)[0]  # the yield table, before the assay-quality and noise sections
    def policy(name):  # reached within 5% of optimum, from the yield table; bold moves between rows
        m = re.search(rf"^\| \*{{0,2}}{name}\*{{0,2}} \|[^|]+\| \*{{0,2}}(\d+)/(\d+)\*{{0,2}} \| \*{{0,2}}(\S+?)\*{{0,2}} \|", yld, re.M)
        return int(m[1]), int(m[2]), m[3]
    pool = re.search(r"\*\*Dreher-Doyle Buchwald-Hartwig\*\*, ([\d,]+) conditions", res)
    noisy = re.search(r"^\| (2) \|(?: [\d.]+ \|){3} \*\*(\d+)/(\d+)\*\* \|", res, re.M)
    (reached, runs, median), (greedy, _, _), (rand, _, _) = map(policy, ("labloop", "greedy", "random"))
    labloop = {"conditions": int(pool[1].replace(",", "")), "reached": reached, "runs": runs, "median": int(median),
               "greedy": greedy, "random": rand, "sd": int(noisy[1]), "over100": int(noisy[2]), "noisyRuns": int(noisy[3]),
               "url": "https://github.com/victornguyen7/LabLoop", "live": "https://victornguyen7.github.io/LabLoop/",
               "compare": "https://victornguyen7.github.io/LabLoop/compare/",
               "src": re.search(r"commit (\w+)", src.read_text())[1],
               "asof": datetime.date.fromisoformat(src.stem.split("_")[-1]).strftime("%-d %b %Y")}
    assert [labloop[k] for k in ("conditions", "median", "reached", "runs", "greedy", "random", "sd", "over100", "noisyRuns")] \
        == [3955, 28, 20, 20, 16, 9, 2, 9, 20], labloop  # his figures of 19 Dec, as SITE.md round 2 quotes them

    # ---- the reading ----
    A, F, J = load("abstracts.json"), load("findings.json"), load("rejected.json")
    assert (len(A), len(F), len(J)) == (300, 128, 37) and len(FIXED["experiments"]) == 20
    for f in F + J:
        assert f["sentence"] in A[f["pmid"]]["abstract"] or f["sentence"] in A[f["pmid"]]["title"], f["pmid"]
    used, claim, aside = {}, {}, set()
    for k, x in enumerate(FIXED["experiments"]):
        for q in x["src"]:
            used.setdefault((q["pmid"], q["sentence"], q["says"]), []).append(k)
    for i, e in enumerate(FIXED["interactions"]):
        for q in e[4] if isinstance(e[4], list) else []:
            claim[q["pmid"], q["sentence"], e[0], e[1], e[2]] = i
    for a, b, sg, qs in FIXED["claims_into_inputs"]:
        aside |= {(q["pmid"], q["sentence"], a, b, sg) for q in qs}

    def becomes(f):  # where a kept finding went
        if "regulator" in f:
            k = (f["pmid"], f["sentence"], f["regulator"], f["target"], f["sign"])
            assert k in claim or k in aside
            return {"e": claim[k]} if k in claim else {"note": f"set aside: {f['target']} is an input here, nothing regulates it"}
        k = (f["pmid"], f["sentence"], f"{f['gene']}={f['value']}" if "gene" in f else f["organ"])
        if k in used:
            return {"x": used[k]}
        if "SEP" in f["ko"] + f["oe"]:
            return {"note": "not used: the organ code is not applied to plants with SEP changed"}
        if f.get("gene") in f["ko"] + f["oe"]:
            return {"note": "not used: it reads the gene that was forced"}
        if f.get("gene") in FIXED["inputs"]:
            if not f["ko"] + f["oe"] and all(FIXED["contexts"][f"w{w}"].get(f["gene"]) == f["value"] for w in f["whorls"]):
                return {"note": f"background: {f['gene']} is taken as {'on' if f['value'] else 'off'} in whorl {', '.join(map(str, f['whorls']))}"}
            return {"note": "not used: the abstracts disagree on this input"}
        assert f["stage"] == "early", f
        return {"note": "not used: an early pattern, and the solver reads the final one"}

    papers, seen = [], set()
    for pmid in [f["pmid"] for f in F + J] + list(A):  # papers the agent took something from come first
        if pmid in seen:
            continue
        seen.add(pmid)
        a = A[pmid]
        kept = [{"s": f["sentence"], "line": label(f), "kind": "claim" if "regulator" in f else "result", **becomes(f)}
                for f in F if f["pmid"] == pmid]
        bad = [{"s": f["sentence"], "line": label(f), "why": f["why"]} for f in J if f["pmid"] == pmid]
        papers.append({"pmid": pmid, "year": a["year"], "journal": a["journal"], "title": a["title"],
                       **({"abstract": a["abstract"], "kept": kept, "bad": bad} if kept or bad else {})})

    data = {
        "genes": FIXED["genes"], "inputs": FIXED["inputs"], "full": reader.GENES, "cap": CAP,
        "reader": {"abstracts": len(A), "kept": len(F), "rejected": len(J),
                   "used": sum("x" in f or "e" in f for p in papers for f in p.get("kept", []))},
        "edges": [{"a": e[0], "b": e[1], "sign": e[2], "repair": not isinstance(e[4], list),
                   "src": e[4] if isinstance(e[4], list) else [],
                   "in": sum(m >> i & 1 for m in alive),
                   **({"why": [exps.index(n) for n in why[i]], "cert": certs[i]} if i in req else {})}
                  for i, e in enumerate(FIXED["interactions"])],
        "exps": [{"name": x["name"], "ko": x["ko"], "oe": x["oe"], "whorl": int(x["where"][1]),
                  "final": x["final"], "notAll": x["final_not_all"], "src": x["src"],
                  "off": {"left": d["n"] if d["n"] <= CAP else None,
                          "falls": [i for i in req if names[i] not in d["req"]]}}
                 for x, d in zip(FIXED["experiments"], drops)],
        "hole": {"arrows": len(opt0), "possible": 2 ** len(opt0), "fit": 0,
                 "clash": [exps.index(n) for n in clash], "cert": hole_cert},
        "fixed": {"arrows": len(opt), "possible": possible, "fit": len(alive), "proved": req},
        "rank": rank[:5],
        "pub2004": {"in": in2004, "pmid": re.search(r"PMID (\d+)", pub2004["note"])[1]},
        "next": {how: gene, "whorl": int(ctx[1]), "read": readout, "share": share,
                 "off": forced(outs[0]), "on": forced(outs[1])},
        "papers": papers,
        "lap": {"well": lap["well"], "controls": lap["controls"], "measured": lap["measured"], "status": lap["status"],
                "oracle": lap["oracle"], "before": lap["left_before"], "after": lap["left_after"], "edge": arrow,
                "cert": {ext: ["loop/cert/" + stem.name + "." + ext, stem.with_suffix("." + ext).stat().st_size] for ext in ("cnf", "lrat")},
                "sheet": sheet, "record": record},
        "replay": replay,
        "labloop": labloop,
        "checker": checker,
    }
    for x, d in zip(data["exps"], drops):
        assert d["n"] >= len(alive) and set(d["req"]) <= set(base["req"])
    (HERE / "data.js").write_text("// Written by gen.py from the kernel's files. Do not edit by hand.\n"
                                  "window.DATA = " + json.dumps(data, ensure_ascii=False) + ";\n")
    digest = stamp_page()

    print(f"{time.time() - t0:.0f} s. self-check ok ({small:,} wirings on four genes, same as kernel.count)")
    print(f"hole: 0 of {2 ** len(opt0):,}; clash {clash}; conflict certificate Lean-checked")
    print(f"repaired: {len(alive):,} of {possible:,} valid; {len(req)} proved, all Lean-checked:")
    for i in req:
        print(f"  {names[i]:10} forced by {why[i]}   {certs[i]['lrat'][0]} {certs[i]['lrat'][1]:,} B")
    print(f"next: {how} {gene} in {ctx}, read {readout}: {outs[0]['n']:,} / {outs[1]['n']:,} ({share}%)",
          {k: [names[i] for i in v] for o in outs for k, v in forced(o).items() if k != "left"})
    print(f"lap 1 (SIMULATED): {lap['pick']} -> {readout} {'on' if lap['measured'] else 'off'}; "
          f"{lap['left_before']:,} -> {lap['left_after']:,}; proved 7 -> 8, {new[0]} Lean-checked ({stem.name}.cnf)")
    print(f"replay (REPLAYED): all {len(req)} proved after a median of {replay['median']:g} of {replay['results']} results "
          f"({replay['best']} to {replay['worst']} over {replay['runs']} runs), against {replay['randomMedian']:g} at random; "
          f"{replay['beat']} of {replay['of']} random orders as fast or faster; no picker: {replay['list']} laps, reversed {replay['listRev']}")
    print(f"LabLoop ({src.name}, commit {labloop['src']}): {labloop['conditions']:,} conditions, median "
          f"{labloop['median']} to within 5%, {labloop['reached']}/{labloop['runs']} vs greedy {labloop['greedy']} "
          f"and random {labloop['random']}; sd {labloop['sd']}: {labloop['over100']}/{labloop['noisyRuns']} over 100%")
    print("one experiment off -> networks left, proved claims that fall:")
    for x in data["exps"]:
        left = f"{x['off']['left']:,}" if x["off"]["left"] else f"{CAP:,}+"
        print(f"  {x['name']:22} {left:>9}  {[names[i] for i in x['off']['falls']]}")
    print(f"reading: {len(A)} abstracts, {len(F)} kept ({data['reader']['used']} used by the model), {len(J)} rejected; "
          f"{sum('abstract' in p for p in papers)} papers with a finding; data.js {(HERE / 'data.js').stat().st_size:,} B, "
          f"index.html asks for data.js?v={digest}")


if __name__ == "__main__":
    main()
