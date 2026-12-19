"""Writes the next-experiment ranking for the flower model (the text kept in flower_next.txt).

Run:  ../FormalGen/.venv/bin/python -u next_report.py > flower_next.txt      about 10 min
"""
import json
import pathlib

from kernel import next_experiments

n, m, rows, decided = next_experiments(json.load(open(pathlib.Path(__file__).parent / "flower_repaired.json")), cap=300_000)
print(f"survivors {n:,}; sample {m}")
print("next experiment: share removed in the worse outcome (survivors if off / if on); "
      f"estimated from {m} survivors unless marked exact:")
for share, label, off, onn in rows[:12]:
    print(f"  {share:6.1%}  {label}   ({off:,} / {onn:,})")
kinds = {k: sum(d.endswith(k) for d in decided) for k in ("always on", "always off", "no steady state")}
print(f"outcome already proved for {len(decided)} unobserved experiments: {kinds}")
print(*decided, sep="\n  ")
