#!/usr/bin/env python3
"""Can a model with no tools answer what the kernel answers? It gets the kernel's own input as
text (genes, candidate interactions, the 20 results, the rules) and the kernel's answers are the truth.

  ../FormalGen/.venv/bin/python notools_test.py truth     -> notools_truth.json (needs z3, ~1 min)
  python3 notools_test.py haiku:3 sonnet:3 opus:3         -> a table, and notools_answers.json
  python3 notools_test.py                                 -> the table again from notools_answers.json
"""
import json, pathlib, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

HERE = pathlib.Path(__file__).resolve().parent
READ, REPAIRED = (json.load(open(HERE / f)) for f in ("flower_read.json", "flower_repaired.json"))
# Unobserved experiments asked about: the top three of the kernel's next-experiment ranking, and
# three whose outcome the kernel had already proved (the ones that matched values typed from memory).
PREDICT = [("ko", "LFY", "w1", "AP1"), ("oe", "AP3", "w1", "PI"), ("ko", "SUP", "w1", "AP3"),
           ("ko", "AG", "w4", "AP1"), ("oe", "AG", "w2", "AP1"), ("oe", "AP3", "w1", "AG")]
name = lambda a, b, sg, *_: f"{a} {'->' if sg == '+' else '-|'} {b}"
plant = lambda ko, oe: " and ".join(filter(None, [ko and " and ".join(ko) + " knocked out",
                                                oe and " and ".join(oe) + " overexpressed"])) or "wild type"


def rules(spec):
    core = [g for g in spec["genes"] if g not in spec["inputs"]]
    whorls = []
    for w, known in spec["contexts"].items():
        on, off = ([g for g in spec["inputs"] if known.get(g) == v] for v in (1, 0))
        free = [g for g in spec["inputs"] if g not in known]
        whorls.append(f"- Whorl {w[1]}: on: {', '.join(on) or 'none'}. off: {', '.join(off) or 'none'}. "
                      f"not given (the network chooses): {', '.join(free) or 'none'}.")
    results = []
    for i, x in enumerate(spec["experiments"], 1):
        seen = [f"{g} {'on' if v else 'off'}" for g, v in x["final"].items()]
        seen += [" and ".join(grp) + " not both on" for grp in x.get("final_not_all", [])]
        results.append(f"R{i}. {plant(x.get('ko'), x.get('oe'))}, whorl {x['where'][1]}: {', '.join(seen)}.")
    return f"""This is a logic puzzle about gene networks. Use only the rules and data given here, not outside knowledge of the biology: the right answers are defined by these rules.

GENES
Regulated genes: {', '.join(core)}. Input genes: {', '.join(spec['inputs'])}. Every gene is on or off.

NETWORKS
A network is three choices:
1. A subset of the candidate interactions listed further down. "X -> Y" means X activates Y; "X -| Y" means X represses Y. A network may not use the same regulator as both activator and repressor of one gene.
2. For each regulated gene, a rule that gives its value from the values of its chosen regulators. The rule must respect the signs (switching an activator on never switches the gene off; switching a repressor on never switches it on) and must really depend on every chosen regulator. It must be writable as an OR of at most four AND-groups, each group requiring some of the activators to be on and some of the repressors to be off. A gene with no chosen regulator is always on or always off.
3. For each input gene in each whorl of the flower, one value, the same in every plant. Some are given; the network chooses the others.
{chr(10).join(whorls)}

RESULTS
Each result is one kind of plant in one whorl. A knocked-out gene is held off and an overexpressed gene is held on, whatever its rule or its input value says. A steady state is an on/off value for every regulated gene that is not held, such that each one equals what its rule gives. A network FITS a result if, in that plant and whorl, at least one steady state exists and every steady state shows what the result says.
{chr(10).join(results)}
"""


def prompt(part):
    spec = READ if part == "A" else REPAIRED
    cands = "\n".join(f"- {name(*x)}" for x in spec["interactions"])
    if part == "A":
        return rules(spec) + f"""
CANDIDATE INTERACTIONS ({len(spec['interactions'])})
{cands}

QUESTIONS
Q1. Is there a network that fits all {len(spec['experiments'])} results?
Q2. If not, give a smallest set of results that no single network fits together.
Q3. Consider adding ONE more candidate interaction that is not in the list: any of the {len(spec['genes'])} genes as regulator, one of the regulated genes as target, either sign. List every such interaction whose addition would let some network fit all {len(spec['experiments'])} results.

Reason carefully, then end with exactly these three lines:
FIT=YES or NO
CLASH=the result numbers, such as R1,R2 (NONE if FIT=YES)
REPAIRS=the interactions, such as X -> Y, X -| Y (NONE if there is none)"""
    asks = "\n".join(f"P{i}. {plant([g] if k == 'ko' else [], [g] if k == 'oe' else [])}, whorl {w[1]}: is {r} on or off?"
                     for i, (k, g, w, r) in enumerate(PREDICT, 1))
    return rules(spec) + f"""
CANDIDATE INTERACTIONS ({len(spec['interactions'])})
{cands}

At least one network fits all {len(spec['experiments'])} results.

QUESTIONS
Q1. Which candidate interactions are used by EVERY network that fits all {len(spec['experiments'])} results?
Q2. Six experiments that nobody has done. Treat the two possible outcomes of each as two new results, "on" and "off". Answer ON if some network that fits all {len(spec['experiments'])} results also fits "on" and none also fits "off". Answer OFF for the reverse. Answer OPEN if some network that fits all {len(spec['experiments'])} also fits "on" and some network (maybe a different one) also fits "off".
{asks}

Reason carefully, then end with exactly these two lines:
PROVED=the interactions, such as X -> Y, X -| Y (NONE if there is none)
PREDICT=P1=ON or OFF or OPEN, P2=..., P3=..., P4=..., P5=..., P6=..."""


TERMS = 4  # the puzzle as it was put to the models: "an OR of at most four AND-groups".
#            With TERMS = 0 (rules of any size) every answer below comes out the same.


def truth():
    sys.path.insert(0, str(HERE))
    import kernel
    from z3 import unsat
    s, opt, on, _ = kernel.build(READ, terms=TERMS)
    ids = {n: f"R{i}" for i, n in enumerate(on, 1)}
    assert kernel.conflict(s, on)
    clash = []
    for k in range(1, len(on) + 1):  # every smallest set of results that cannot all hold
        clash = [sorted(ids[n] for n in c) for c in combinations(on, k) if s.check([on[n] for n in c]) == unsat]
        if clash:
            break
    repairs = [name(*x) for x in kernel.repairs(READ, terms=TERMS)]
    s, opt, on, add = kernel.build(REPAIRED, terms=TERMS)
    G = list(on.values())
    proved, forbidden = kernel.required_forbidden(s, opt, G)
    assert repairs == [name(*x) for x in REPAIRED["interactions"] if isinstance(x[4], str)] and not forbidden
    predict = {}
    for i, (k, g, w, r) in enumerate(PREDICT, 1):
        s.push()
        dead = [s.check(G + [add({"name": f"?{i}={v}", k: [g], "where": w, "final": {r: v}})]) == unsat for v in (0, 1)]
        s.pop()
        assert not all(dead)
        predict[f"P{i}"] = "ON" if dead[0] else "OFF" if dead[1] else "OPEN"
    t = dict(FIT="NO", CLASH=clash, REPAIRS=sorted(repairs), PROVED=sorted(proved), **predict)
    json.dump(t, open(HERE / "notools_truth.json", "w"), indent=1)
    print(json.dumps(t, indent=1))


def ask(job):
    model, part, _ = job
    # flags only, nothing saved: no tools, no MCP, no user hooks or plugins, no transcript (as frontier/reviewer_test.py)
    cmd = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "project",
           "--no-session-persistence", "--disable-slash-commands",
           "--system-prompt", "You solve logic puzzles about gene networks. Reason carefully, then give the answer lines.",
           prompt(part)]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=1200, cwd=tempfile.gettempdir()).stdout
    except subprocess.TimeoutExpired:
        out = "TIMEOUT"
    return dict(model=model, part=part, answer=out)


def grade(r, T):
    """item -> right or wrong, for one answer. An item the answer never gives counts as wrong."""
    last = lambda key: (re.findall(key + r"\s*=\s*(.*)", r["answer"]) or [""])[-1]
    edges = lambda line: sorted({f"{a} {sg} {b}" for a, sg, b in re.findall(r"(\w+)\s*(->|-\|)\s*(\w+)", line)})
    if r["part"] == "A":
        fit, clash, rep = last("FIT").strip(" *`.").upper()[:3].strip(), sorted(set(re.findall(r"R\d+", last("CLASH")))), edges(last("REPAIRS"))
        r["got"] = dict(FIT=fit, CLASH=clash, REPAIRS=rep)
        return dict(FIT=fit == T["FIT"], CLASH=clash in T["CLASH"], REPAIRS=rep == T["REPAIRS"])
    proved, pred = edges(last("PROVED")), dict(re.findall(r"(P\d)\s*=\s*\**\s*(ON|OFF|OPEN)", r["answer"].upper()))  # the last mention of each wins
    r["got"] = dict(PROVED=proved, **pred)
    return dict(PROVED=proved == T["PROVED"], **{k: pred.get(k) == T[k] for k in T if re.fullmatch(r"P\d", k)})


def table(res):
    T = json.load(open(HERE / "notools_truth.json"))
    print("truth:", json.dumps({k: v for k, v in T.items() if k != "CLASH"}), "| smallest clashes:", T["CLASH"])
    for m in dict.fromkeys(r["model"] for r in res):
        rs = [r for r in res if r["model"] == m]
        marks = [grade(r, T) for r in rs]
        items = {k: f"{sum(g[k] for g in marks if k in g)}/{sum(k in g for g in marks)}" for g in marks for k in g}
        right, asked = sum(sum(g.values()) for g in marks), sum(len(g) for g in marks)
        print(f"\n{m}: {right} right of {asked} asked ({len(rs)} answers, {sum('TIMEOUT' == r['answer'] or not r['answer'].strip() for r in rs)} empty or timed out)")
        print("  per item:", items)
        for key in ("REPAIRS", "PROVED"):  # partial credit, for the record
            got = [r["got"][key] for r in rs if key in r["got"]]
            print(f"  {key}: named right / named wrong per answer:", [(len(set(g) & set(T[key])), len(set(g) - set(T[key]))) for g in got])
        print("  CLASH answers:", [r["got"]["CLASH"] for r in rs if r["part"] == "A"])
    json.dump(res, open(HERE / "notools_answers.json", "w"), indent=1)  # now with what was parsed


if __name__ == "__main__":
    if sys.argv[1:] == ["truth"]:
        truth()
    elif sys.argv[1:] == ["prompts"]:
        print(prompt("A"), "\n" + "=" * 80 + "\n", prompt("B"))
    elif sys.argv[1:]:
        jobs = [(m, part, i) for spec in sys.argv[1:] for m, n in [spec.split(":")] for i in range(int(n)) for part in "AB"]
        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(ask, jobs))
        json.dump(res, open(HERE / "notools_answers.json", "w"), indent=1)
        table(res)
    else:
        table(json.load(open(HERE / "notools_answers.json")))
