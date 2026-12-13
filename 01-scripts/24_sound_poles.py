#!/usr/bin/env python3
"""Sound as several poles, not one centre (3 Dec 2026). Justin: what we define as SOUND decides what is near it;
"how we think about sound determines what language is possible". The poles follow the theories of what sound is that
sit in the library itself (03-lexicon/sound_poles.tsv, editable: pole, theory, seeds): sound as event (O'Callaghan),
wave (acoustics), sensation (the perceptual tradition), object (Schaeffer, Chion), flux (Cox, Deleuze), music, voice.
For every vocabulary word: its cosine distance to each pole (the average direction of the pole's seed words; a seed is
measured against the others, leave-one-out), in each of the 50 bootstrap models of all five algorithms, averaged; and
its rank among words used about as often (20 frequency bands, 0 = nearest). Writes 03-lexicon/sound_profiles.tsv.
MODELS= and VOCAB= as in 20_space_3d.py."""
import csv, os, sys, json, collections
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import spellings
BASE = Path(__file__).resolve().parent.parent; LEX = BASE / "03-lexicon"
MOD = Path(os.environ.get("MODELS", BASE / "11-models"))
vocab = ([l for l in Path(os.environ["VOCAB"]).read_text(encoding="utf-8").split("\n")] if os.environ.get("VOCAB") else
         [r["word"] for r in csv.DictReader(open(LEX / "vocabulary.tsv", encoding="utf-8"), delimiter="\t")])
ix = {w: i for i, w in enumerate(vocab)}; SP = spellings.load()
P = list(csv.DictReader(open(LEX / "sound_poles.tsv", encoding="utf-8"), delimiter="\t"))
seeds = [[ix[SP.get(w, w)] for w in p["seeds"].split() if SP.get(w, w) in ix] for p in P]
ALGOS = ["sgns", "fasttext", "glove", "ppmi", "lsa"]
per_algo = []
for a in ALGOS:
    acc = []
    for m in sorted((MOD / "bootstrap" / a).glob("*/vectors.npy")):
        V = np.load(m).astype(np.float32); ok = ~np.isnan(V[:, 0]); V[~ok] = 0
        V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
        D = np.full((len(vocab), len(P)), np.nan, dtype=np.float32)
        for k, sd in enumerate(seeds):
            S = V[[s for s in sd if ok[s]]].sum(0); c = S / np.linalg.norm(S); D[:, k] = 1 - V @ c
            for s in sd:
                if ok[s]: cs = S - V[s]; D[s, k] = 1 - V[s] @ (cs / np.linalg.norm(cs))
        D[~ok] = np.nan; acc.append(D)
    per_algo.append(np.nanmean(np.stack(acc), 0)); print(a, len(acc), "models", flush=True)
dist = np.nanmean(np.stack(per_algo), 0)                     # words × poles
# frequency-corrected rank per pole
B = {r["word"]: r for r in csv.DictReader(open(LEX / "burstiness.tsv", encoding="utf-8"), delimiter="\t")}
uses = np.array([int(B[w]["uses"]) if w in B else 0 for w in vocab])
band = np.minimum((np.argsort(np.argsort(uses + np.random.default_rng(0).random(len(uses)) * .01)) * 20) // len(uses), 19)
rank = np.full_like(dist, np.nan)
for k in range(len(P)):
    for b in range(20):
        idx = np.where((band == b) & ~np.isnan(dist[:, k]))[0]
        rank[idx, k] = np.argsort(np.argsort(dist[idx, k])) / max(len(idx) - 1, 1)
pool = {}
for r in csv.DictReader(open(LEX / "labels.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    l, c = r["label(y/n/?)"].strip(), r["claude"].strip()
    if (l == "y") if l else (c.startswith("y") if c else r["auto"] == "in"):
        w = SP.get(r["word"].lower().replace("’", "'"), r["word"].lower().replace("’", "'"))
        if w in ix: pool.setdefault(ix[w], r["category"])
names = [p["pole"] for p in P]
with open(LEX / "sound_profiles.tsv", "w", encoding="utf-8") as f:
    f.write("word\tuses\tpool_group\tnearest_pole\t" + "\t".join(names) + "\t" + "\t".join(n + "_rank" for n in names) + "\n")
    for i in np.argsort(np.nanmin(rank, 1)):
        if np.isnan(rank[i]).all(): continue
        f.write(f"{vocab[i]}\t{uses[i]}\t{pool.get(i, '')}\t{names[int(np.nanargmin(rank[i]))]}\t" +
                "\t".join(f"{x:.3f}" for x in dist[i]) + "\t" + "\t".join(f"{x:.3f}" for x in rank[i]) + "\n")
# summary: each pole's nearest pool words (not its own seeds), and each hand group's median rank per pole
print("\nnearest pool words to each pole (frequency-corrected, seeds left out):")
sset = [set(s) for s in seeds]
for k, n in enumerate(names):
    cand = [i for i in pool if i not in sset[k] and not np.isnan(rank[i, k])]
    print(f"  {n:9} " + ", ".join(vocab[i] for i in sorted(cand, key=lambda i: rank[i, k])[:14]))
g = collections.defaultdict(list)
for i, grp in pool.items(): g[grp].append(i)
print("\nmedian rank of each hand group at each pole (0 = nearest):\n  " + " " * 18 + "  ".join(f"{n[:6]:>6}" for n in names))
for grp, ids in sorted(g.items()):
    med = [np.nanmedian(rank[ids, k]) for k in range(len(P))]
    print(f"  {grp:18}" + "  ".join(f"{m:6.2f}" for m in med) + f"   → {names[int(np.nanargmin(med))]}")
