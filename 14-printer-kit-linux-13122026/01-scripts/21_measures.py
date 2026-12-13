#!/usr/bin/env python3
"""Three ways of measuring how much sound is in a word, set against the first pass (cosine, 19_measure.py).
Writes 03-lexicon/measures.tsv and prints how far the measures agree (3 Dec 2026, Justin's question)."""
# ─────────────────────────────────────────────────────────────────────────────
#   cosine        (first pass) angle between a word and the sound centre, in each model; 1 − cosine similarity
#   euclid_norm   straight-line distance after every vector is scaled to length 1. On such vectors it is
#                 √(2 × cosine distance), so it must rank words exactly as cosine does: computed as a check.
#   euclid_raw    straight-line distance on the vectors as the models leave them. Their length carries extra
#                 information, mostly how often and how variously a word is used, so this mixes "how sound-like"
#                 with "how common". Different algorithms give lengths on different scales, so each is turned
#                 into a rank (0 = nearest to sound, 1 = farthest) before averaging over the five.
#   dice          no model at all: weighted Dice coefficient (Curran 2004) between the words a word keeps company
#                 with (window 5 in the training text, weighted by positive PMI) and the company the onomatopoeia
#                 seeds keep, taken together. 1 = exactly the same company, 0 = none in common. "Who do you stand
#                 next to", where the models answer "what are you like".
# Spearman's rank correlation compares the orderings (1 = same order).
# ─────────────────────────────────────────────────────────────────────────────
import csv, sys, json
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.stats import spearmanr
sys.path.insert(0, str(Path(__file__).parent))
import spellings
from seeds import SEEDS
BASE = Path(__file__).resolve().parent.parent; LEX, MOD, BOOKS = BASE / "03-lexicon", BASE / "11-models", BASE / "10-training-text" / "books"
ALGOS = ["sgns", "fasttext", "glove", "ppmi", "lsa"]
vrows = list(csv.DictReader(open(LEX / "vocabulary.tsv", encoding="utf-8"), delimiter="\t"))
vocab = [r["word"] for r in vrows]; ix = {w: i for i, w in enumerate(vocab)}; NV = len(vocab)
SP = spellings.load()
seeds = sorted({ix[SP.get(w, w)] for w in SEEDS["onomatopoeia"].split() if SP.get(w, w) in ix})

# ── Euclidean, raw and normalised, over the 50 bootstrap models of each algorithm ──
def pct(x):                                   # rank → 0..1, NaN kept
    r = np.full_like(x, np.nan); ok = ~np.isnan(x)
    r[ok] = np.argsort(np.argsort(x[ok])) / max(ok.sum() - 1, 1); return r
raw_rank, norm_check = [], []
for a in ALGOS:
    acc = []
    for m in sorted((MOD / "bootstrap" / a).glob("*/vectors.npy")):
        V = np.load(m).astype(np.float32); ok = ~np.isnan(V[:, 0]); V[~ok] = 0
        S = V[[s for s in seeds if ok[s]]]; ssum, sn = S.sum(0), len(S)
        d = np.linalg.norm(V - ssum / sn, axis=1)
        for s in seeds:
            if ok[s]: d[s] = np.linalg.norm(V[s] - (ssum - V[s]) / (sn - 1))
        d[~ok] = np.nan; acc.append(d)
        if m.parent.name == "001":
            Vn = V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9); c = Vn[[s for s in seeds if ok[s]]].sum(0)
            c /= np.linalg.norm(c); en = np.linalg.norm(Vn - c, axis=1); cd = 1 - Vn @ c
            norm_check.append(spearmanr(en[ok], cd[ok]).correlation)
    raw_rank.append(pct(np.nanmean(np.stack(acc), 0)))
euclid_raw = np.nanmean(np.stack(raw_rank), 0)

# ── Dice on the company words keep, straight from the training text ──
rows, cols = [], []
for p in sorted(BOOKS.glob("*.txt")):
    for line in p.read_text(encoding="utf-8").splitlines():
        ids = np.array([ix[w] for w in line.split("\t", 1)[-1].split() if w in ix], dtype=np.int32)
        for d in range(1, 6):
            if len(ids) > d: rows += [ids[:-d], ids[d:]]; cols += [ids[d:], ids[:-d]]
r, c = np.concatenate(rows), np.concatenate(cols); del rows, cols
C = sparse.csr_matrix((np.ones(len(r), np.float32), (r, c)), shape=(NV, NV)); del r, c
C.sum_duplicates()
tot = C.data.sum(); wsum = np.asarray(C.sum(1)).ravel(); cctx = np.asarray(C.sum(0)).ravel() ** 0.75; cctx /= cctx.sum()
def ppmi_rows(M, rs):
    M = M.tocoo(); v = np.log(M.data) + np.log(tot) - np.log(np.maximum(rs[M.row], 1)) - np.log(cctx[M.col] * tot)
    keep = v > 0
    return sparse.csr_matrix((v[keep], (M.row[keep], M.col[keep])), shape=M.shape)
W = ppmi_rows(C, wsum)
seedrow = sparse.csr_matrix(C[seeds].sum(0))
Sv = np.asarray(ppmi_rows(seedrow, np.array([seedrow.sum()])).todense()).ravel()
Wc = W.tocoo()
mins = np.bincount(Wc.row, np.minimum(Wc.data, Sv[Wc.col]), minlength=NV)
dice = 2 * mins / (np.asarray(W.sum(1)).ravel() + Sv.sum())

# ── put together ──
D = {r["word"]: r for r in csv.DictReader(open(LEX / "sound_distance.tsv", encoding="utf-8"), delimiter="\t")}
cos = np.array([float(D[w]["distance"]) for w in vocab]); cos_rank = pct(cos)
dice_rank = pct(-dice)                         # high Dice = near sound
pool = np.array([bool(D[w]["pool_group"]) for w in vocab]); grp = [D[w]["pool_group"] for w in vocab]
with open(LEX / "measures.tsv", "w", encoding="utf-8") as f:
    f.write("word\tuses\tpool_group\tcosine\tcosine_rank\teuclid_raw_rank\tdice\tdice_rank\tseed\n")
    for i in np.argsort(cos):
        f.write(f"{vocab[i]}\t{vrows[i]['uses']}\t{grp[i]}\t{cos[i]:.3f}\t{cos_rank[i]:.3f}\t{euclid_raw[i]:.3f}\t{dice[i]:.4f}\t"
                f"{dice_rank[i]:.3f}\t{'y' if i in seeds else ''}\n")
sp = lambda a, b, m: spearmanr(a[m], b[m], nan_policy="omit").correlation
uses = np.array([int(r["uses"]) for r in vrows])
res = {"euclid_norm_vs_cosine (model 001 of each algorithm)": [round(x, 4) for x in norm_check],
       "euclid_raw_vs_cosine": {"all": sp(euclid_raw, cos, slice(None)), "pool": sp(euclid_raw, cos, pool)},
       "dice_vs_cosine": {"all": sp(dice_rank, cos_rank, slice(None)), "pool": sp(dice_rank, cos_rank, pool)},
       "dice_vs_euclid_raw": {"pool": sp(dice_rank, euclid_raw, pool)},
       "frequency_vs": {"cosine": sp(cos, uses, pool), "euclid_raw": sp(euclid_raw, uses, pool), "dice": sp(dice_rank, uses, pool)}}
(LEX / "measures_summary.json").write_text(json.dumps(res, indent=1, default=float))
print(json.dumps(res, indent=1, default=lambda x: round(float(x), 3)))
