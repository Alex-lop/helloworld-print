"""Hypothesis-space kernel: every Boolean network consistent with a set of experiments.

Network    = which candidate interactions exist + one rule per gene.
Rule       = any Boolean function that respects the signs (an activator never turns its
             target off, a repressor never on) and really depends on every interaction it
             includes, so a wiring is exactly the set of interactions that matter. Held as
             its whole truth table over the candidate regulators: exact, no cap on its size.
             --terms M = the first encoding instead: an OR of at most M AND-clauses, none
             containing another. It was the default with M=4 until 19 Dec 12:55 and misses
             wirings whose only fitting rules are larger (84 of 88,404 on the flower model).
Experiment = clamp genes (ko -> 0, oe -> 1), start from a partial state, and within `steps`
             steps (each gene may update or wait) reach a steady state matching `final`.
             No `start` means only "this pattern is a steady state".
             With `where` instead of `start`: every steady state of this genotype in that
             context matches `final`, and one exists. No dynamics assumed. Input genes keep
             one unknown value per context, the same in every genotype.

Run:  python kernel.py spec.json [--loo] [--why] [--next] [--repair] [--cap N] [--steps N] [--terms M]
      no arguments = self-check
"""
import json
import random
import sys
from itertools import combinations, product
from z3 import And, Bool, BoolVal, Implies, Not, Or, SolverFor, is_false, is_true, sat, unsat


def build(spec, steps=None, terms=0):
    genes, inputs = spec["genes"], set(spec.get("inputs", []))
    # ponytail: "reachable within `steps`" is stricter than "reachable". Before trusting a
    # required/forbidden claim, re-run with --steps doubled and see that it holds.
    steps = steps or len(genes)
    s, E, opt = SolverFor("QF_FD"), {}, {}  # Z3's SAT core: about 4x faster here
    for src, dst, sign, kind, *_ in spec["interactions"]:
        name = f"{src} {'->' if sign == '+' else '-|'} {dst}"
        E[src, dst, sign] = e = Bool(name)
        if kind == "definite":
            s.add(e)
        else:
            opt[name] = e
    for (a, b, sg), e in E.items():  # one regulator is not both signs at once
        if sg == "+" and (a, b, "-") in E:
            s.add(Not(And(e, E[a, b, "-"])))

    # With terms > 0: rule of g = OR of up to `terms` clauses; M[g][t][j] = "clause t contains
    # regulator j". That caps the rule's size: exact only once terms >= C(k, k//2) for k
    # candidate regulators (6 for k=4, 70 for k=8). terms = 0 (default) uses truth tables below.
    regs = {g: [(a, sg, e) for (a, b, sg), e in E.items() if b == g]
            for g in genes if g not in inputs}
    U = {g: [Bool(f"rule|{g}|{t}") for t in range(terms)] for g in regs}
    M = {g: [[Bool(f"rule|{g}|{t}|{a}{sg}") for a, sg, _ in regs[g]] for t in range(terms)]
         for g in regs}
    for g, rg in regs.items() if terms else ():
        for j, (_, _, e) in enumerate(rg):  # an interaction exists iff some clause uses it
            s.add(e == Or([M[g][t][j] for t in range(terms)]))
        for t in range(terms):
            s.add([Implies(m, U[g][t]) for m in M[g][t]])
            if t:
                s.add(Implies(U[g][t], U[g][t - 1]))
            for u in range(terms):  # no clause contains another: every member matters
                if u != t:
                    s.add(Implies(And(U[g][t], U[g][u]),
                                  Or([And(a, Not(b)) for a, b in zip(M[g][t], M[g][u])])))

    def nxt(g, st):
        lit = [st[a] if sg == "+" else Not(st[a]) for a, sg, _ in regs[g]]
        return Or([And(U[g][t], *[Implies(m, x) for m, x in zip(M[g][t], lit)])
                   for t in range(terms)])

    # ponytail: 2^k rows for k candidate regulators of one gene. Fine to k ~ 10; past that,
    # cap the regulators per gene or go back to --terms.
    if not terms:  # exact: one Bool per row of the truth table over the candidate regulators
        who = {g: sorted({a for a, _, _ in regs[g]}) for g in regs}
        F = {g: [Bool(f"table|{g}|{i}") for i in range(2 ** len(who[g]))] for g in regs}
        for g in regs:
            for j, a in enumerate(who[g]):  # an interaction exists iff switching a on moves g that way somewhere
                pairs = [(F[g][i], F[g][i | 1 << j]) for i in range(len(F[g])) if not i >> j & 1]
                for sg, moves in (("+", [And(Not(lo), hi) for lo, hi in pairs]), ("-", [And(lo, Not(hi)) for lo, hi in pairs])):
                    s.add(E.get((a, g, sg), BoolVal(False)) == Or(moves))

        def nxt(g, st):
            rows = []
            for i, f in enumerate(F[g]):
                want = [(st[a], bool(i >> j & 1)) for j, a in enumerate(who[g])]
                if not any(is_false(x) if on else is_true(x) for x, on in want):  # rows a known value rules out
                    rows.append(And(f, *[x if on else Not(x) for x, on in want if not (is_true(x) or is_false(x))]))
            return Or(rows)

    on, shared = {}, {}

    def always(x, clamp):
        ctx, final = x["where"], x.get("final", {})
        for g in inputs:
            if (ctx, g) not in shared:
                shared[ctx, g] = Bool(f"in|{ctx}|{g}")
                if g in spec.get("contexts", {}).get(ctx, {}):
                    s.add(shared[ctx, g] == bool(spec["contexts"][ctx][g]))
        fixed = {g: BoolVal(clamp[g]) if g in clamp else shared[ctx, g]
                 for g in genes if g in clamp or g in inputs}
        free = [g for g in regs if g not in clamp]
        wit = {**fixed, **{g: Bool(f"{x['name']}|{g}") for g in free}}
        c = [wit[g] == nxt(g, wit) for g in free]
        c += [fixed[g] == bool(v) for g, v in final.items() if g in fixed]
        for bits in product((False, True), repeat=len(free)):
            val = {**clamp, **dict(zip(free, bits))}
            if (any(val[g] != bool(v) for g, v in final.items() if g in val)
                    or any(all(val.get(g) for g in grp) for grp in x.get("final_not_all", []))):
                st = {**fixed, **{g: BoolVal(b) for g, b in zip(free, bits)}}
                c.append(Not(And([nxt(g, st) == st[g] for g in free])))
        return c

    def add(x):
        name = x["name"]
        clamp = {**{g: False for g in x.get("ko", [])}, **{g: True for g in x.get("oe", [])}}
        if "where" in x:
            on[name] = Bool("exp|" + name)
            s.add(Implies(on[name], And(always(x, clamp))))
            return on[name]
        start = x.get("start") or {}
        if isinstance(start, str):
            start = spec["contexts"][start]
        K = steps if start else 0
        S = [{g: BoolVal(clamp[g]) if g in clamp else Bool(f"{name}|{g}|{t}") for g in genes}
             for t in range(K + 1)]
        c = [S[0][g] == bool(v) for g, v in start.items() if g not in clamp]
        for t in range(K):
            for g in genes:
                if g in clamp:
                    continue
                stay = S[t + 1][g] == S[t][g]
                c.append(stay if g in inputs else Or(stay, S[t + 1][g] == nxt(g, S[t])))
        c += [S[K][g] == nxt(g, S[K]) for g in regs if g not in clamp]
        c += [S[K][g] == bool(v) for g, v in x.get("final", {}).items()]
        c += [Not(And([S[K][g] for g in grp])) for grp in x.get("final_not_all", [])]
        on[name] = Bool("exp|" + name)  # guard: lets us drop an experiment or name a conflict
        s.add(Implies(on[name], And(c)))
        return on[name]

    for x in spec["experiments"]:
        add(x)
    return s, opt, on, add


def wirings(spec):
    """How many wirings exist before any experiment: every subset of the optional interactions,
    except those that use one regulator as both activator and repressor of the same gene."""
    kinds, n = {}, 1
    for a, b, sg, kind, *_ in spec["interactions"]:
        kinds.setdefault((a, b), {})[sg] = [True] if kind == "definite" else [False, True]
    for k in kinds.values():
        n *= sum(not (p and m) for p in k.get("+", [False]) for m in k.get("-", [False]))
    return n


def survivors(s, opt, guards, cap=100_000):
    """Every surviving wiring, each as a list of literals over the optional interactions."""
    # ponytail: one solver call per survivor. Past the cap, swap in a projected model counter.
    s.push()
    out = []
    while len(out) < cap and s.check(guards) == sat:
        m = s.model()
        out.append([e if m.eval(e, model_completion=True) else Not(e) for e in opt.values()])
        s.add(Or([Not(l) for l in out[-1]]))
    s.pop()
    return out


def count(s, opt, guards, cap=100_000):
    return len(survivors(s, opt, guards, cap))


def required_forbidden(s, opt, guards):
    req = [n for n, e in opt.items() if s.check(guards + [Not(e)]) == unsat]
    forb = [n for n, e in opt.items() if s.check(guards + [e]) == unsat]
    return req, forb


def conflict(s, on):
    """Experiments that cannot all be true, none of which can be dropped. None if consistent."""
    # ponytail: irreducible, not guaranteed the smallest such set.
    if s.check(list(on.values())) == sat:
        return None
    c = list(s.unsat_core())
    for g in list(c):
        rest = [h for h in c if not h.eq(g)]
        if s.check(rest) == unsat:
            c = rest
    return [n for n in on if any(on[n].eq(g) for g in c)]  # in the order given


def smallest(s, on, lit):
    """Fewest experiments that on their own already rule out `lit`. Several sets of that size
    can exist: this is the first in the order the experiments are listed, whatever the solver does."""
    # ponytail: every subset up to the size of the first irreducible set found is tried. Fine for
    # sets of ~4 among ~40 experiments; past that, use a hitting-set loop.
    assert s.check(list(on.values()) + [lit]) == unsat
    core = [n for n in on if any(on[n].eq(g) for g in s.unsat_core())]
    for n in list(core):
        rest = [m for m in core if m != n]
        if s.check([on[m] for m in rest] + [lit]) == unsat:
            core = rest
    for k in range(len(core) + 1):
        for names in combinations(on, k):
            if s.check([on[n] for n in names] + [lit]) == unsat:
                return list(names)


def next_experiments(spec, steps=None, terms=0, sample=400, cap=100_000):
    """Every unobserved (knock out or overexpress one gene) x context x readout gene, with the
    share of surviving wirings it removes in the worse of its two outcomes. Best first."""
    mode = "where" if any("where" in x for x in spec["experiments"]) else "start"
    read = [g for g in spec["genes"] if g not in spec.get("inputs", [])]
    done = {(tuple(x.get("ko", [])), tuple(x.get("oe", [])), x.get(mode), g)
            for x in spec["experiments"] if isinstance(x.get(mode), str) for g in x.get("final", {})}
    cands = []
    for kind in ("ko", "oe"):
        for g in (spec["genes"] if mode == "where" else read):
            for ctx in spec["contexts"]:
                for r in read:
                    key = ((g,), (), ctx, r) if kind == "ko" else ((), (g,), ctx, r)
                    if r != g and key not in done:
                        label = f"{'knock out' if kind == 'ko' else 'overexpress'} {g} in {ctx}, read {r}"
                        cands.append((label, [{"name": f"?{label}={v}", kind: [g], mode: ctx,
                                               "final": {r: v}} for v in (0, 1)]))
    s, opt, on, add = build(spec, steps, terms)
    G = list(on.values())
    W = survivors(s, opt, G, cap)  # ponytail: if the cap is hit, shares are relative to the first `cap` found
    S = random.Random(0).sample(W, min(len(W), sample))  # exact when sample >= survivors

    def outcome(pair, S):  # survivors left if the readout is off / on, or a proved outcome
        s.push()
        gs = [add(x) for x in pair]
        dead = [s.check(G + [g]) == unsat for g in gs]
        if all(dead):
            out = "no steady state"
        elif any(dead):
            out = "always on" if dead[0] else "always off"
        else:
            out = [sum(s.check(G + [g] + w) == sat for w in S) * len(W) // len(S) for g in gs]
        s.pop()
        return out

    rows, decided = [], []
    for label, pair in cands:
        r = outcome(pair, S)
        if isinstance(r, str):
            decided.append(f"{label}: {r}")
        else:
            rows.append([min(len(W) - r[0], len(W) - r[1]) / len(W), label, *r, pair])
    rows.sort(key=lambda r: -r[0])
    # recount the leaders on every survivor; ponytail: past 20,000 only the first, the rest stay estimates
    for row in rows[:3 if len(W) <= 20_000 else 1] if len(S) < len(W) else []:
        r = outcome(row[4], W)
        row[:4] = [min(len(W) - r[0], len(W) - r[1]) / len(W), row[1] + "  (exact)", *r]
    rows.sort(key=lambda r: -r[0])
    return len(W), len(S), [r[:4] for r in rows], decided


def repairs(spec, steps=None, terms=0):
    """Single interactions nobody claimed that would make an inconsistent set of experiments consistent."""
    have = {(a, b, sg) for a, b, sg, *_ in spec["interactions"]}
    out = []
    for b in [g for g in spec["genes"] if g not in spec.get("inputs", [])]:
        for a in spec["genes"]:
            for sg in "+-":
                if (a, b, sg) not in have:
                    s, _, on, _ = build({**spec, "interactions": spec["interactions"] + [[a, b, sg, "optional"]]},
                                        steps, terms)
                    if s.check(list(on.values())) == sat:
                        out.append([a, b, sg, "optional", "unclaimed: proposed by the kernel as a repair"])
    return out


def quotes(x):
    src = x.get("src", "")
    return [f"[{src}]"] if isinstance(src, str) else [f"PMID {q['pmid']} ({q['says']}): {q['sentence']}" for q in src]


def report(spec, steps=None, loo=False, terms=0, why=False, nxt=False, repair=False, cap=100_000):
    s, opt, on, _ = build(spec, steps, terms)
    G = list(on.values())
    print(f"{len(spec['genes'])} genes, {len(opt)} optional interactions "
          f"({wirings(spec):,} wirings), {len(on)} experiments")
    bad = conflict(s, on)
    if bad is not None:
        print("INCONSISTENT. No network built from the candidate interactions fits all of these:")
        for x in spec["experiments"]:
            if x["name"] in bad:
                print(f"  {x['name']}", *quotes(x), sep="\n      ")
        fixes = repairs(spec, steps, terms) if repair else []
        if not fixes:
            return
        print("each of these unclaimed interactions, added alone, makes them consistent:",
              *[f"{a} {'->' if sg == '+' else '-|'} {b}" for a, b, sg, *_ in fixes], sep="\n  ")
        spec = {**spec, "interactions": spec["interactions"] + fixes}
        s, opt, on, _ = build(spec, steps, terms)
        G = list(on.values())
        print(f"continuing with them added as candidates: {len(opt)} optional interactions")
    n = count(s, opt, G, cap)
    req, forb = required_forbidden(s, opt, G)
    print(f"surviving wirings: {'at least ' if n == cap else ''}{n:,}")
    print("required (in every survivor):", *req, sep="\n  ")
    print("forbidden (in no survivor):", *forb, sep="\n  ")
    print("open:", *[e for e in opt if e not in req + forb], sep="\n  ")
    if why:
        src = {x["name"]: x.get("src", "") for x in spec["experiments"]}
        for name in req + forb:
            names = smallest(s, on, Not(opt[name]) if name in req else opt[name])
            print(f"{name} is {'required' if name in req else 'forbidden'} by these {len(names)} alone:")
            for x in spec["experiments"]:
                if x["name"] in names:
                    print(f"    {x['name']}", *quotes(x), sep="\n        ")
    if nxt:
        n, m, rows, decided = next_experiments(spec, steps, terms, cap=cap)
        print(f"outcome already proved for {len(decided)} unobserved experiments:", *decided, sep="\n  ")
        print("next experiment: share of survivors removed in the worse outcome (survivors if off / if on)"
              + ("" if m == n else f", estimated from {m} of {n:,} survivors") + ":")
        for share, label, off, onn in rows[:10]:
            print(f"  {share:6.1%}  {label}   ({off:,} / {onn:,})")
    if loo:
        print("survivors if one experiment is dropped:")
        for name, g in on.items():
            print(f"  {count(s, opt, [h for h in G if not h.eq(g)]):>8,}  without {name}")


def demo():
    spec = {"genes": ["X", "Y"], "inputs": ["X"],
            "interactions": [["X", "Y", "+", "optional"], ["X", "Y", "-", "optional"]],
            "experiments": [
                {"name": "x on", "start": {"X": 1, "Y": 0}, "final": {"Y": 1}},
                {"name": "x off", "start": {"X": 0, "Y": 1}, "final": {"Y": 0}}]}
    s, opt, on, _ = build(spec)
    G = list(on.values())
    assert count(s, opt, G) == 1
    assert required_forbidden(s, opt, G) == (["X -> Y"], ["X -| Y"])
    # without "x off": Y always on, or X -> Y. An X -| Y that never bites is not a wiring.
    assert count(s, opt, [on["x on"]]) == 2
    assert conflict(s, on) is None
    spec["experiments"].append({"name": "x on, y off", "start": {"X": 1}, "final": {"Y": 0}})
    spec["experiments"].append({"name": "bystander", "final": {"X": 1}})
    s, opt, on, _ = build(spec)
    assert conflict(s, on) == ["x on", "x on, y off"]
    # the truth-table rules give the same answers as the capped ones where the cap cannot bite
    for mode in ({"start": {"X": 1, "Y": 0}}, {"where": "c"}):
        spec = {"genes": ["X", "Y", "Z"], "inputs": ["X"], "contexts": {"c": {"X": 1}},
                "interactions": [[a, b, sg, "optional"] for a in "XYZ" for b in "YZ" for sg in "+-"],
                "experiments": [{"name": "a", **mode, "final": {"Y": 1}},
                                {"name": "b", "ko": ["Y"], **mode, "final": {"Z": 0}}]}
        both = []
        for t in (4, 0):
            s, opt, on, _ = build(spec, terms=t)
            both.append((sorted(str(w) for w in survivors(s, opt, list(on.values()))), required_forbidden(s, opt, list(on.values()))))
        assert both[0] == both[1] and both[0][0], mode
    assert wirings(spec) == 3 ** 6 == count(s, opt, [])  # no experiment switched on: every wiring
    # steady mode: Y is always on where input X is on, and always off once X is knocked out
    spec = {"genes": ["X", "Y"], "inputs": ["X"], "contexts": {"c": {"X": 1}},
            "interactions": [["X", "Y", "+", "optional"], ["X", "Y", "-", "optional"], ["Y", "Y", "+", "optional"]],
            "experiments": [{"name": "wt", "where": "c", "final": {"Y": 1}},
                            {"name": "x ko", "ko": ["X"], "where": "c", "final": {"Y": 0}}]}
    s, opt, on, _ = build(spec)
    G = list(on.values())
    # a self-loop would leave a second steady state in one of the two plants
    assert required_forbidden(s, opt, G) == (["X -> Y"], ["X -| Y", "Y -> Y"]) and count(s, opt, G) == 1
    assert smallest(s, on, opt["Y -> Y"]) == ["wt", "x ko"]
    spec["contexts"]["d"] = {"X": 0}
    _, _, rows, decided = next_experiments(spec)
    assert not rows and "overexpress X in d, read Y: always on" in decided \
        and "knock out X in d, read Y: always off" in decided, decided
    print("self-check ok")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        demo()
    else:
        opt = lambda f, d: int(args[args.index(f) + 1]) if f in args else d
        report(json.load(open(args[0])), opt("--steps", None), "--loo" in args, opt("--terms", 0),
               "--why" in args, "--next" in args, "--repair" in args, opt("--cap", 100_000))
