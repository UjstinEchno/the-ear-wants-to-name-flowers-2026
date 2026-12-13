#!/usr/bin/env python3
"""Step 8: read all the trained models and measure, for every word, how much sound is left in it.
Writes 03-lexicon/sound_distance.tsv (every vocabulary word) and 03-lexicon/neighbours.tsv (every remix-pool word)."""
# ─────────────────────────────────────────────────────────────────────────────
# MEASURING (3 Dec 2026), following doc 04 §4 and §11 ("Measuring: distance, stability, agreement").
#   sound centre   in each model: the average direction of the onomatopoeia seeds (seeds.py), the words that are
#                  nothing but sound (clatter, rustle, murmur…). A seed word is measured against the centre of the
#                  others (leave one out), so it isn't measured against itself.
#   distance       cosine distance from that centre (0 = pure sound, 1 = unrelated, up to 2 = opposite), measured
#                  inside each model, then averaged over the 50 bootstrap models of each algorithm (positions are
#                  never averaged across models: each model's space sits at its own angle)
#   spread         the standard deviation of that distance over the 50 models: how unsure the library is
#   neighbours     each pool word's 10 nearest words in each model; per algorithm the 10 that turn up most often
#   stability      how much one model's top 10 overlaps another's, same algorithm (Jaccard, 0 to 1)
#   agreement      how much the five algorithms' top 10s overlap (Jaccard, averaged over the 10 pairs)
#   settings       median spread in the fixed, shuffled and bootstrap runs: where instability comes from
# Each model's measurements are cached next to it (measure.npz), so this can stop and restart.
# Run:  python3 01-scripts/19_measure.py      (--limit 60: measure at most 60 new models this run)
# ─────────────────────────────────────────────────────────────────────────────
import csv, sys, json, argparse, itertools
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import spellings
from seeds import SEEDS
BASE = Path(__file__).resolve().parent.parent; LEX, MOD = BASE / "03-lexicon", BASE / "11-models"
ALGOS = ["sgns", "fasttext", "glove", "ppmi", "lsa"]
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); A = ap.parse_args()

vrows = list(csv.DictReader(open(LEX / "vocabulary.tsv", encoding="utf-8"), delimiter="\t"))
vocab = [r["word"] for r in vrows]; ix = {w: i for i, w in enumerate(vocab)}
SP = spellings.load()
seeds = sorted({ix[SP.get(w, w)] for w in SEEDS["onomatopoeia"].split() if SP.get(w, w) in ix})
pool = {}                                     # vocabulary id → (word as in labels, group, also)
for r in csv.DictReader(open(LEX / "labels.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    l, c = r["label(y/n/?)"].strip(), r["claude"].strip()
    if not ((l == "y") if l else (c.startswith("y") if c else r["auto"] == "in")): continue
    w = r["word"].lower().replace("’", "'"); w = SP.get(w, w)
    if w in ix: pool.setdefault(ix[w], (r["word"], r["category"], r["also"]))
P = np.array(sorted(pool), dtype=np.int64)
K = 10

def measure(d):
    V = np.load(d / "vectors.npy").astype(np.float32)
    ok = ~np.isnan(V[:, 0]); V[~ok] = 0
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
    S = V[[s for s in seeds if ok[s]]].sum(0)
    c = S / np.linalg.norm(S)
    dist = 1 - V @ c
    for s in seeds:                                   # leave one out
        if ok[s]: cs = S - V[s]; dist[s] = 1 - V[s] @ (cs / np.linalg.norm(cs))
    dist[~ok] = np.nan
    sims = V[P] @ V.T; sims[:, ~ok] = -9; sims[np.arange(len(P)), P] = -9
    nb = np.argpartition(-sims, K, axis=1)[:, :K]
    nb = np.take_along_axis(nb, np.argsort(-np.take_along_axis(sims, nb, 1), 1), 1).astype(np.int32)
    nb[~ok[P]] = -1
    np.savez_compressed(d / "measure.npz", dist=dist.astype(np.float32), nb=nb, seeds=len(seeds))

dirs = sorted(MOD.glob("*/*/*/"))
todo = [d for d in dirs if (d / "vectors.npy").exists() and (not (d / "measure.npz").exists()
        or (d / "measure.npz").stat().st_mtime < (d / "vectors.npy").stat().st_mtime)]
for n, d in enumerate(todo):
    if A.limit and n >= A.limit: break
    measure(d)
left = len(todo) - (min(len(todo), A.limit) if A.limit else len(todo))
if left: print(f"{len(dirs) - left} of {len(dirs)} models measured; run again for the other {left}."); sys.exit()

# ── put the 50 bootstrap models of each algorithm together ──
def load(setting, algo):
    ds = sorted((MOD / setting / algo).glob("*/measure.npz"))
    m = [np.load(x) for x in ds]
    return np.stack([x["dist"] for x in m]), np.stack([x["nb"] for x in m])
R = {a: load("bootstrap", a) for a in ALGOS}
mean = {a: np.nanmean(R[a][0], 0) for a in ALGOS}
sd = {a: np.nanstd(R[a][0], 0) for a in ALGOS}
cnt = {a: (~np.isnan(R[a][0])).sum(0) for a in ALGOS}

def consensus(nbs):                                   # the 10 neighbours found most often, per pool word
    out = []
    for i in range(nbs.shape[1]):
        v, k = np.unique(nbs[:, i][nbs[:, i] >= 0], return_counts=True)
        out.append(list(v[np.argsort(-k)][:K]))
    return out
jac = lambda a, b: len(set(a) & set(b)) / len(set(a) | set(b)) if (a or b) else np.nan
cons = {a: consensus(R[a][1]) for a in ALGOS}
rng = np.random.default_rng(0)
stab = {}
for a in ALGOS:
    nbs = R[a][1]; pairs = [tuple(rng.choice(len(nbs), 2, replace=False)) for _ in range(30)]
    stab[a] = [np.nanmean([jac([x for x in nbs[i, p] if x >= 0], [x for x in nbs[j, p] if x >= 0]) for i, j in pairs])
               for p in range(len(P))]
agree = [np.mean([jac(cons[a][p], cons[b][p]) for a, b in itertools.combinations(ALGOS, 2)]) for p in range(len(P))]

ALLm = np.nanmean(np.stack([mean[a] for a in ALGOS]), 0); ALLs = np.nanmean(np.stack([sd[a] for a in ALGOS]), 0)
pos = {int(v): i for i, v in enumerate(P)}
with open(LEX / "sound_distance.tsv", "w", encoding="utf-8") as f:
    f.write("word\tuses\tbooks\tpool_group\tpool_also\tdistance\tspread\t" +
            "\t".join(f"{a}\t{a}_spread" for a in ALGOS) + "\tagreement\tseed\n")
    for i in np.argsort(ALLm):
        r = vrows[i]; p = pool.get(i)
        f.write(f"{vocab[i]}\t{r['uses']}\t{r['books']}\t{p[1] if p else ''}\t{p[2] if p else ''}\t{ALLm[i]:.3f}\t{ALLs[i]:.3f}\t" +
                "\t".join(f"{mean[a][i]:.3f}\t{sd[a][i]:.3f}" for a in ALGOS) +
                (f"\t{agree[pos[i]]:.2f}" if i in pos else "\t") + f"\t{'y' if i in seeds else ''}\n")
with open(LEX / "neighbours.tsv", "w", encoding="utf-8") as f:
    f.write("word\tgroup\talso\tdistance\tspread\tagreement\t" + "\t".join(f"{a}\t{a}_stability" for a in ALGOS) + "\n")
    for p in np.argsort([ALLm[i] for i in P]):
        i = P[p]; w, g, al = pool[i]
        f.write(f"{w}\t{g}\t{al}\t{ALLm[i]:.3f}\t{ALLs[i]:.3f}\t{agree[p]:.2f}\t" +
                "\t".join(f"{', '.join(vocab[j] for j in cons[a][p])}\t{stab[a][p]:.2f}" for a in ALGOS) + "\n")
diag = {}
for s in ("fixed", "shuffled", "bootstrap"):
    for a in ALGOS:
        D = load(s, a)[0]
        if len(D) >= 2: diag[f"{s}/{a}"] = round(float(np.nanmedian(np.nanstd(D[:, P], 0))), 4)
(LEX / "measure_settings.json").write_text(json.dumps(diag, indent=1))
print(f"{len(dirs)} models; centre from {len(seeds)} onomatopoeia seeds; {len(vocab):,} words measured, {len(P)} pool words")
print("median spread of pool words' distance, by setting:")
for a in ALGOS: print(f"   {a:9}" + "  ".join(f"{s} {diag.get(f'{s}/{a}', float('nan')):.4f}" for s in ("fixed", "shuffled", "bootstrap")))
from archive import record_run
record_run("19_measure", params={"centre": "onomatopoeia seeds, leave one out", "k": K, "stability_pairs": 30},
           inputs=[LEX / "vocabulary.tsv", LEX / "labels.tsv"], outputs=[LEX / "sound_distance.tsv", LEX / "neighbours.tsv"],
           stats={"models": len(dirs), "seeds": len(seeds), "pool": int(len(P))})
