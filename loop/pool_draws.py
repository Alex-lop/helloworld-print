"""Pool the kernel's two solver-seed draws into replay.json and replay_report.txt.

The rule was set by the coordinator session at 4:42 PM, 19 Dec, before the second draw finished:
keep both draws, headline = median and range over all 12 kernel runs, random stays its 100 orders.
Draw 1 is replay.json at commit 758f327. Draw 2 is the replay.json that replay.py just wrote. They
differ only by incidental solver state: replay.py gained the list-order control in between, and any
edit to it re-draws which 100 networks the solver lists first.

Run after replay.py (once; it refuses a pooled file):  .venv/bin/python -B pool_draws.py
"""
import json
import pathlib
import statistics
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
DRAW1 = "758f327"

old = json.loads(subprocess.run(["git", "show", f"{DRAW1}:loop/replay.json"], cwd=HERE,
                                capture_output=True, text=True, check=True).stdout)
d = json.loads((HERE / "replay.json").read_text())
k, r = d["kernel"], d["random"]
assert "pooled" not in k, "replay.json is already pooled: run replay.py first"
draws = [{"draw": 1, "source": f"commit {DRAW1}", "laps_to_all_per_solver_seed": old["kernel"]["laps_to_all_per_solver_seed"]},
         {"draw": 2, "source": f"replay.py run of {k['laps'][0]['timestamp'][:16]}",
          "laps_to_all_per_solver_seed": k["laps_to_all_per_solver_seed"]}]
runs = [n for x in draws for n in x["laps_to_all_per_solver_seed"]]
med = statistics.median(runs)
k["draws"] = draws
k["pooled"] = {"runs": len(runs), "laps_to_all": runs, "median": med, "best": min(runs), "worst": max(runs)}
r["matched_or_beat_kernel_pooled_median"] = sum(n <= med for n in r["laps_to_all_per_seed"])
d["headline"] = (f"All 7 interactions proved after a median of {med:g} laps in the kernel's order ({min(runs)} to "
                 f"{max(runs)} over {len(runs)} runs), against {r['laps_to_all_median']:g} for a random order "
                 f"({r['of']} orders).")
pool_caveat = (f"Two draws of 6 solver seeds are pooled ({draws[0]['source']}; {draws[1]['source']}). They differ only "
               "by incidental solver state, which moves the 100 networks the picker scores on.")
d["caveats"].append(pool_caveat)
d["not_done"] = ["Ties broken at random instead of by list position.",
                 "Networks left after each lap: the counts take ~3 minutes a lap and were stopped for time."]
d["files"].append("pool_draws.py")
(HERE / "replay.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")

L = (HERE / "replay_report.txt").read_text().splitlines()
at = next(i for i, x in enumerate(L) if x.startswith("  under ")) + 1
L[at:at] = [f"  pooled over two draws, {len(runs)} runs: {runs} laps (median {med:g}, {min(runs)} to {max(runs)}); "
            f"random as fast as that median or faster in {r['matched_or_beat_kernel_pooled_median']} of {r['of']}",
            f"  headline: {d['headline']}"]
at = L.index("Caveats:") + 1
L[at:at] = [f"  - {pool_caveat}"]
L[-1:] = ["Not done:"] + [f"  - {x}" for x in d["not_done"]] + ["", f"Files: {', '.join(d['files'])}"]
(HERE / "replay_report.txt").write_text("\n".join(L) + "\n")
print(d["headline"])
