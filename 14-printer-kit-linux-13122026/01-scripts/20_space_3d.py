#!/usr/bin/env python3
"""Step 9: the space in three dimensions, for the 3D viewer (12-visuals/space-3d.json).
For each of the five ears: line up its 50 bootstrap models (orthogonal Procrustes onto the first, on the words they
share), average the lined-up vectors, and lay the remix-pool words out in 3D with t-SNE (cosine). Lining up first is
what makes averaging positions legitimate: each model's space sits at its own angle, and Procrustes only rotates.
Also written: each word's measured distance from the sound centre and spread (19_measure.py), its groups, uses, and
its 6 nearest neighbours per ear, so the viewer can also place words by their real distance from sound."""
import csv, json, sys
from pathlib import Path
import numpy as np
from sklearn.manifold import TSNE
from scipy.linalg import orthogonal_procrustes
import os
BASE = Path(__file__).resolve().parent.parent; LEX = BASE / "03-lexicon"
MOD = Path(os.environ.get("MODELS", BASE / "11-models"))
ALGOS = ["sgns", "fasttext", "glove", "ppmi", "lsa"]
vocab = ([l for l in Path(os.environ["VOCAB"]).read_text(encoding="utf-8").split("\n")] if os.environ.get("VOCAB") else
         [r["word"] for r in csv.DictReader(open(LEX / "vocabulary.tsv", encoding="utf-8"), delimiter="\t")])   # VOCAB: an older model set's word list
ix = {w: i for i, w in enumerate(vocab)}
D = {r["word"]: r for r in csv.DictReader(open(LEX / "sound_distance.tsv", encoding="utf-8"), delimiter="\t")}
# Frequency-corrected ranks (21b_frequency.py): cosine, Dice, Euclidean on raw vectors, each 0 = nearest among words
# used about as often. The viewers read them as "m" (added to this script 8 Dec 2026; on 3 Dec they were patched in by hand).
def _f(x):
    try: return round(float(x), 3)
    except (TypeError, ValueError): return None
FREQ = {r["word"]: [_f(r.get("cosine_freq")), _f(r.get("dice_freq")), _f(r.get("euclid_raw_freq"))]
        for r in csv.DictReader(open(LEX / "measures.tsv", encoding="utf-8"), delimiter="\t")}
# The pool keeps each book's spelling (listener’s, clamour); the measures use the training text's (listener's, clamor).
import spellings as _sp
_SPELL = _sp.load()
def _key(w):
    w = w.replace("’", "'")
    return w if w in FREQ else _SPELL.get(w, w)
NB = {r["word"]: r for r in csv.DictReader(open(LEX / "neighbours.tsv", encoding="utf-8"), delimiter="\t")}
sys.path.insert(0, str(Path(__file__).parent)); import spellings; SP = spellings.load()
words = []
for w, r in NB.items():
    t = SP.get(w.lower().replace("’", "'"), w.lower().replace("’", "'"))
    if t in ix: words.append((w, t))
P = np.array([ix[t] for _, t in words])
out = {"words": [], "layouts": {}, "ears": [], "leiden": {}}
K = 10
knn = {}
for a in ALGOS:
    ms = sorted((MOD / "bootstrap" / a).glob("*/vectors.npy"))
    if len(ms) < 50 and not os.environ.get("PARTIAL"): print(a, "skipped:", len(ms), "models"); continue
    if not ms: continue
    out["ears"].append(a)
    ref = np.load(ms[0]).astype(np.float32); acc = np.zeros_like(ref); n = np.zeros(len(ref))
    for m in ms:
        V = np.load(m).astype(np.float32); ok = ~np.isnan(V[:, 0]) & ~np.isnan(ref[:, 0])
        V = np.nan_to_num(V); V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
        R, _ = orthogonal_procrustes(V[ok], np.nan_to_num(ref[ok]) / np.maximum(np.linalg.norm(np.nan_to_num(ref[ok]), axis=1, keepdims=True), 1e-9))
        have = ~np.isnan(np.load(m)[:, 0])
        acc[have] += (V @ R)[have]; n[have] += 1
    M = acc[P] / np.maximum(n[P], 1)[:, None]
    M /= np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
    Sm = M @ M.T; np.fill_diagonal(Sm, -9); knn[a] = np.argsort(-Sm, 1)[:, :K]
    Y = TSNE(n_components=3, metric="cosine", init="pca", perplexity=30, random_state=1).fit_transform(M)
    Y -= Y.mean(0); Y /= np.abs(Y).max()
    out["layouts"][a] = np.round(Y, 3).tolist()
    print(a, "done", flush=True)
# ── Leiden: the clusters the library makes on its own ──
# A link between two pool words for every ear in which one is among the other's 10 nearest pool words (so a link
# weighs 1 to 10: up to 5 ears, both directions). Leiden (Traag, Waltman & van Eck 2019) at several resolutions,
# from a few continents to many islands. Each cluster gets its size, its commonest hand groups, and its most
# connected words (its name in the viewer).
import igraph as ig, leidenalg as la, collections
from sklearn.metrics import adjusted_mutual_info_score
Wt = collections.Counter()
for a, nb in knn.items():
    for i, row in enumerate(nb):
        for j in row: Wt[(min(i, int(j)), max(i, int(j)))] += 1
G = ig.Graph(n=len(words), edges=list(Wt), edge_attrs={"weight": list(Wt.values())})
groups = [NB[w]["group"] for w, _ in words]
for res in (0.6, 1.0, 1.6, 2.5, 4.0):
    part = la.find_partition(G, la.RBConfigurationVertexPartition, weights="weight", resolution_parameter=res, seed=1)
    m = part.membership; cl = []
    strength = G.strength(weights="weight")
    for c in range(max(m) + 1):
        ids = [i for i in range(len(m)) if m[i] == c]
        gc = collections.Counter(groups[i] for i in ids).most_common(3)
        sub = G.subgraph(ids); st = sub.strength(weights="weight")
        top = [words[ids[k]][0] for k in sorted(range(len(ids)), key=lambda k: -st[k])[:6]]
        cl.append({"n": len(ids), "groups": [[g, n] for g, n in gc], "words": top})
    ami = adjusted_mutual_info_score(groups, m)
    out["leiden"][str(res)] = {"m": m, "clusters": cl, "ami": round(float(ami), 3)}
    print(f"resolution {res}: {len(cl)} clusters, agreement with the hand groups (adjusted mutual information) {ami:.2f}; "
          f"biggest: " + "; ".join(f"{c['words'][0]}/{c['words'][1]} ({c['n']})" for c in sorted(cl, key=lambda c: -c["n"])[:5]))

# sound poles (24_sound_poles.py): each word's frequency-corrected rank at each pole
PL = list(csv.DictReader(open(LEX / "sound_poles.tsv", encoding="utf-8"), delimiter="\t"))
PR = {r["word"]: r for r in csv.DictReader(open(LEX / "sound_profiles.tsv", encoding="utf-8"), delimiter="\t")}
out["poles"] = [[p["pole"], p["theory"], p["sound as"]] for p in PL]
for w, t in words:
    d, nb = D[t], NB[w]
    out["words"].append({"w": w, "g": nb["group"], "also": nb["also"], "d": float(d["distance"]), "s": float(d["spread"]),
                         "u": int(d["uses"]), "ag": float(nb["agreement"]),
                         "dist": {a: float(d[a]) for a in ALGOS if a in d},
                         "m": FREQ.get(_key(w), [None, None, None]),
                         "nb": {a: nb[a].split(", ")[:6] for a in ALGOS},
                         "p": [float(PR[t][p["pole"] + "_rank"]) if t in PR else None for p in PL]})
(BASE / "12-visuals" / "space-3d.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(words), "words")
