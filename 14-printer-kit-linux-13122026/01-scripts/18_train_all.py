#!/usr/bin/env python3
"""Step 7, the full run: every model in doc 04's plan ("How many models"), one after another.
Models already trained are skipped, so it can be stopped (ctrl-C) and started again any time.
Run in Terminal on the Mac:   python3 01-scripts/18_train_all.py          (everything, about 320 models)
                              python3 01-scripts/18_train_all.py --plan   (just list what's left)
                              python3 01-scripts/18_train_all.py --only bootstrap"""
import subprocess, sys, time, argparse
from pathlib import Path
HERE = Path(__file__).parent; OUT = HERE.parent / "11-models"
ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--only", default=None)
A = ap.parse_args()
# (setting, algorithm, how many seeds), from doc 04: 50 bootstrap models of each; 10 fixed and 10 shuffled for the
# three that learn as they read; 2 fixed and 2 shuffled for the two that count first.
PLAN = [("bootstrap", a, 50) for a in ("ppmi", "lsa", "sgns", "glove", "fasttext")] + \
       [(s, a, 10) for s in ("fixed", "shuffled") for a in ("sgns", "glove", "fasttext")] + \
       [(s, a, 2) for s in ("fixed", "shuffled") for a in ("ppmi", "lsa")]
SECS = {"sgns": 25, "fasttext": 52, "glove": 62, "ppmi": 4, "lsa": 9}   # measured 3 Dec 2026 (4 cores)
todo = [(s, a, k) for s, a, n in PLAN for k in range(1, n + 1)
        if (not A.only or s == A.only) and not (OUT / s / a / f"{k:03d}" / "run.json").exists()]
est = sum(SECS[a] for _, a, _ in todo)
print(f"{len(todo)} models to train, about {est / 3600:.1f} hours at the speed measured on 3 Dec (4 cores)")
if A.plan: sys.exit()
t0 = time.time()
for n, (s, a, k) in enumerate(todo, 1):
    subprocess.run([sys.executable, str(HERE / "17_train.py"), "--algo", a, "--setting", s, "--seed", str(k)], check=True)
    el = time.time() - t0; left = el / n * (len(todo) - n)
    print(f"   [{n}/{len(todo)}] {el / 60:.0f} min so far, about {left / 60:.0f} min left", flush=True)
