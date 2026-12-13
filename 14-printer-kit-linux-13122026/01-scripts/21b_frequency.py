#!/usr/bin/env python3
"""Frequency correction for the three measures (3 Dec 2026). Each word is compared only with words of similar
frequency: the vocabulary is cut into 20 bands of equal size by number of uses, and inside its band each word gets a
rank from 0 (nearest sound of the words that common) to 1. Adds *_freq columns to 03-lexicon/measures.tsv."""
import csv, json
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr
LEX = Path(__file__).resolve().parent.parent / "03-lexicon"
R = list(csv.DictReader(open(LEX / "measures.tsv", encoding="utf-8"), delimiter="\t"))
u = np.array([int(r["uses"]) for r in R]); BANDS = 20
band = np.minimum((np.argsort(np.argsort(u + np.random.default_rng(0).random(len(u)) * 0.01)) * BANDS) // len(u), BANDS - 1)
def within(x):
    out = np.full(len(x), np.nan)
    for b in range(BANDS):
        m = (band == b) & ~np.isnan(x); idx = np.where(m)[0]
        out[idx] = np.argsort(np.argsort(x[idx])) / max(len(idx) - 1, 1)
    return out
cols = {"cosine": np.array([float(r["cosine_rank"]) for r in R]), "euclid_raw": np.array([float(r["euclid_raw_rank"]) for r in R]),
        "dice": np.array([float(r["dice_rank"]) for r in R])}
fx = {k + "_freq": within(v) for k, v in cols.items()}
head = list(R[0].keys()) + list(fx)
with open(LEX / "measures.tsv", "w", encoding="utf-8") as f:
    f.write("\t".join(head) + "\n")
    for i, r in enumerate(R): f.write("\t".join([r[h] for h in R[0].keys()] + [f"{fx[k][i]:.3f}" for k in fx]) + "\n")
pool = np.array([bool(r["pool_group"]) for r in R])
sp = lambda a, b, m=pool: round(float(spearmanr(a[m], b[m], nan_policy="omit").correlation), 3)
res = {"with uses, before → after": {k: [sp(cols[k], u), sp(fx[k + "_freq"], u)] for k in cols},
       "cosine vs euclid_raw, before → after": [sp(cols["cosine"], cols["euclid_raw"]), sp(fx["cosine_freq"], fx["euclid_raw_freq"])],
       "cosine vs dice, before → after": [sp(cols["cosine"], cols["dice"]), sp(fx["cosine_freq"], fx["dice_freq"])],
       "euclid_raw vs dice, before → after": [sp(cols["euclid_raw"], cols["dice"]), sp(fx["euclid_raw_freq"], fx["dice_freq"])]}
(LEX / "measures_summary.json").write_text(json.dumps({**json.loads((LEX / "measures_summary.json").read_text()), "frequency_corrected": res}, indent=1))
print(json.dumps(res, indent=1))
import statistics as st, collections
P = [i for i in range(len(R)) if pool[i] and not R[i]["seed"]]
for k in fx:
    s = sorted(P, key=lambda i: fx[k][i])
    print(f"\n{k} nearest: " + ", ".join(f"{R[i]['word']}({R[i]['uses']})" for i in s[:14]))
    print(f"{k} farthest: " + ", ".join(f"{R[i]['word']}({R[i]['uses']})" for i in s[-8:]))
g = collections.defaultdict(lambda: collections.defaultdict(list))
for i in P:
    for k in fx: g[R[i]["pool_group"]][k].append(fx[k][i])
print("\ngroup median, corrected: cosine / euclid raw / dice")
for grp, v in sorted(g.items(), key=lambda x: st.median(x[1]["cosine_freq"])):
    print(f"  {grp:18} " + "  ".join(f"{st.median(v[k]):.2f}" for k in fx))
