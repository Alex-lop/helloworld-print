"""Certify every required/forbidden claim: CNF -> CaDiCaL (LRAT proof) -> Lean's verified checker.

What Lean certifies: the CNF file is unsatisfiable (Std.Tactic.BVDecide.LRAT.check, run natively).
Trusted, not certified: kernel.py's encoding of the experiments, Z3's conversion to CNF,
LeanCheck.lean's DIMACS parser, the Lean compiler.

Run:  python certify.py spec.json [--terms M] [--steps N] [--out DIR]
      Rules of any size by default (the kernel's default); --terms M certifies the capped claim.
      ponytail: one folder per run. A second spec certified into the same folder overwrites
      same-named files (this lost AP3_PI and the contradiction once): give it its own --out.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
from z3 import Goal, Not, Tactic
from kernel import build, required_forbidden

HERE = pathlib.Path(__file__).parent
_ELAN_CADICAL = pathlib.Path.home() / ".elan/toolchains/leanprover--lean4---v4.35.0/bin/cadical"
# A Lean toolchain ships cadical; on a machine without one, take it from PATH (brew install cadical).
CADICAL = _ELAN_CADICAL if _ELAN_CADICAL.exists() else (shutil.which("cadical") or _ELAN_CADICAL)
LEANCHECK = HERE / "leancheck"  # native build of LeanCheck.lean


def solve(s, lits, stem):
    """Write CNF for (all constraints + lits), run CaDiCaL. Returns its exit code: 10 sat, 20 unsat."""
    g = Goal()
    g.add(s.assertions())
    g.add(lits)
    stem.with_suffix(".cnf").write_text(Tactic("tseitin-cnf")(g)[0].dimacs(False))
    return subprocess.run([CADICAL, "-q", "--lrat", stem.with_suffix(".cnf"),
                           stem.with_suffix(".lrat")], capture_output=True).returncode


def lean(stem):
    r = subprocess.run([LEANCHECK, stem.with_suffix(".cnf"), stem.with_suffix(".lrat")],
                       capture_output=True, text=True)
    return r.returncode == 0 and "check = true" in r.stdout


def main(path, steps, terms, out):
    s, opt, on, _ = build(json.load(open(path)), steps, terms)
    G = list(on.values())
    out.mkdir(exist_ok=True)
    probe = out / "_probe"  # not "conflict": a consistent spec must not overwrite a real contradiction
    if solve(s, G, probe) == 20:  # the experiments contradict the candidate wiring
        for ext in (".cnf", ".lrat"):
            probe.with_suffix(ext).replace((out / "conflict").with_suffix(ext))
        print("Lean-checked" if lean(out / "conflict") else "LEAN REJECTED",
              " no network built from the candidate interactions fits all experiments   (conflict.cnf)")
        return
    for ext in (".cnf", ".lrat"):
        probe.with_suffix(ext).unlink(missing_ok=True)
    req, forb = required_forbidden(s, opt, G)
    for name, e in opt.items():
        stem = out / re.sub(r"\W+", "_", name)
        if name in req or name in forb:
            kind, lit = ("required", Not(e)) if name in req else ("forbidden", e)
            assert solve(s, G + [lit], stem) == 20, name
            ok = lean(stem)
            print(f"{'Lean-checked' if ok else 'LEAN REJECTED'}  {kind:9}  {name}   ({stem.name}.cnf)")
            assert ok
        else:  # control: an open interaction must be satisfiable both ways in the exported CNF
            assert solve(s, G + [e], stem) == 10 and solve(s, G + [Not(e)], stem) == 10, name
            stem.with_suffix(".cnf").unlink()
            stem.with_suffix(".lrat").unlink(missing_ok=True)
    print(f"controls ok: {len(opt) - len(req) - len(forb)} open interactions are satisfiable both ways")


if __name__ == "__main__":
    a = sys.argv[1:]
    arg = lambda f, d: int(a[a.index(f) + 1]) if f in a else d
    main(a[0], arg("--steps", None), arg("--terms", 0),
         pathlib.Path(a[a.index("--out") + 1]) if "--out" in a else HERE / "cert")
