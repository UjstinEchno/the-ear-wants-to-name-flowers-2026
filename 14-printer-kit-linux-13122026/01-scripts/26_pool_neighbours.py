#!/usr/bin/env python3
"""Step 26 (4 Dec 2026): each remix-pool word's nearest POOL words, in each of the five ears.
For the printer's neighbour walk: the stream steps from a word to one of its neighbours, and blends join neighbours.
neighbours.tsv (step 19) lists neighbours from the whole vocabulary (lasers, tubing, OCR debris like kravania);
here only pool words count, so the walk stays inside sound language. Same space as the 3D viewer's links
(20_space_3d.py): per ear, the 50 bootstrap models lined up by orthogonal Procrustes onto the first (rotation only),
averaged, then cosine between pool words. Procrustes is done with numpy's SVD (the same maths as scipy's).
Writes 03-lexicon/pool_neighbours.tsv: word, ear, then the K nearest as 'word:cosine', nearest first."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 26 — POOL NEIGHBOURS. Read by remix.py (neighbour walk) and nothing else.
# ─────────────────────────────────────────────────────────────────────────────
# Built-in toolkits: tables (csv), the system, file paths.
import csv, sys
from pathlib import Path
# Number arrays.
import numpy as np
# The project folder, the word lists and the models.
BASE = Path(__file__).resolve().parent.parent; LEX = BASE / "03-lexicon"; MOD = BASE / "11-models"
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# One spelling (British → American), as the models were trained.
import spellings
# Files a record of this run in 06-archive/.
from archive import record_run
# The five ears, and how many neighbours to keep per ear.
ALGOS = ["sgns", "fasttext", "glove", "ppmi", "lsa"]; K = 10
# The models' vocabulary, in row order, and each word's row.
vocab = [r["word"] for r in csv.DictReader(open(LEX / "vocabulary.tsv", encoding="utf-8"), delimiter="\t")]
ix = {w: i for i, w in enumerate(vocab)}
# British → American.
SP = spellings.load()
# The pool words (as neighbours.tsv lists them, in the books' spelling), and the model row of each.
pool = [r["word"] for r in csv.DictReader(open(LEX / "neighbours.tsv", encoding="utf-8"), delimiter="\t")]
def key(w):
    # lowercase, straight apostrophe, American spelling: how the training text writes it.
    w = w.lower().replace("’", "'"); return SP.get(w, w)
# Pool words the models know (coo and bray are not in the training text).
words = [w for w in pool if key(w) in ix]; P = np.array([ix[key(w)] for w in words])

# Unit-length rows, with missing words (NaN) as zeros.
def unit(V):
    V = np.nan_to_num(V.astype(np.float32)); return V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)

rows = []
for a in ALGOS:
    # This ear's 50 bootstrap models.
    ms = sorted((MOD / "bootstrap" / a).glob("*/vectors.npy"))
    if not ms: print(a, "no models, skipped"); continue
    # The first model is the reference every other is rotated onto.
    raw0 = np.load(ms[0]); ref = unit(raw0); have0 = ~np.isnan(raw0[:, 0].astype(np.float32))
    # Sum of the lined-up vectors, and how many models contributed to each word.
    acc = np.zeros_like(ref); n = np.zeros(len(ref))
    for m in ms:
        raw = np.load(m); have = ~np.isnan(raw[:, 0].astype(np.float32)); V = unit(raw)
        # Words both models have: find the rotation R that best lays this model onto the reference
        # (orthogonal Procrustes: R = U·Vᵀ from the SVD of Aᵀ·B).
        ok = have & have0; U, _, Wt = np.linalg.svd(V[ok].T @ ref[ok]); R = U @ Wt
        # Add the rotated vectors of the words this model has.
        acc[have] += (V @ R)[have]; n[have] += 1
    # The pool words' averaged positions, back to unit length; cosine between every pair.
    M = acc[P] / np.maximum(n[P], 1)[:, None]; M = unit(M); S = M @ M.T; np.fill_diagonal(S, -9)
    # Each pool word's K nearest pool words.
    for i, w in enumerate(words):
        nb = np.argsort(-S[i])[:K]
        rows.append((w, a, ", ".join(f"{words[j]}:{S[i, j]:.3f}" for j in nb)))
    print(a, "done", flush=True)

# Write the sheet.
out = LEX / "pool_neighbours.tsv"
with open(out, "w", encoding="utf-8") as f:
    f.write("word\tear\tneighbours\n")
    for r in rows: f.write("\t".join(r) + "\n")
print(f"{len(words)} pool words x {len(rows) // max(1, len(words))} ears -> {out.name}")
# File the run record.
record_run("26_pool_neighbours", params={"k": K, "space": "bootstrap models lined up (Procrustes) and averaged, per ear"},
           inputs=[LEX / "vocabulary.tsv", LEX / "neighbours.tsv"], outputs=[out], stats={"words": len(words), "rows": len(rows)})
