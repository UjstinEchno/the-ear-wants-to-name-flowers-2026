#!/usr/bin/env python3
"""Step 7 of the embeddings plan: train one model of one algorithm on one sample of the training text.
Writes 11-models/<setting>/<algorithm>/<seed>/vectors.npy (one row per word of 03-lexicon/vocabulary.tsv, in its
order; NaN for a word that isn't in this sample) and run.json (everything needed to repeat it)."""
# ─────────────────────────────────────────────────────────────────────────────
# TRAINING (3 Dec 2026). Five ears, one library (doc 04, §11):
#   sgns      Gensim Word2Vec, skip-gram with negative sampling (sg=1, negative=5)
#   fasttext  Gensim FastText: SGNS whose words are built from their pieces (can place invented words)
#   ppmi      word-pair counts → positive PMI (context smoothing 0.75, subsampling 1e-5) → SVD, eigenvalues^0.5
#   lsa       sentences × words TF-IDF (sublinear, L2) → randomised SVD
#   glove     Stanford's GloVe (C program), given the same vocabulary
# Shared: window 5, 100 dimensions, the fixed vocabulary (step 6) and frequency threshold 0 inside the models.
# Settings (Antoniak & Mimno 2018): fixed = every sentence once, in book order; shuffled = every sentence once,
# random order; bootstrap = as many sentences as the library has, drawn with replacement, kept in drawn order.
# The seed decides everything random: the sample, the order, and the algorithm's own randomness.
# Run:  python3 01-scripts/17_train.py --algo sgns --setting bootstrap --seed 1
#       --fraction 0.1  trains on a tenth of the sample (for timing tests)     --threads 4
# ─────────────────────────────────────────────────────────────────────────────
import argparse, json, time, hashlib, subprocess, sys, os, platform, tempfile
from pathlib import Path
import numpy as np
BASE = Path(__file__).resolve().parent.parent
BOOKS, LEX, OUT = BASE / "10-training-text" / "books", BASE / "03-lexicon", BASE / "11-models"
GLOVE = Path(os.environ.get("GLOVE_DIR", Path.home() / "glove")) / "build"

ap = argparse.ArgumentParser()
ap.add_argument("--algo", required=True, choices=["sgns", "fasttext", "ppmi", "lsa", "glove"])
ap.add_argument("--setting", default="bootstrap", choices=["fixed", "shuffled", "bootstrap"])
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--fraction", type=float, default=1.0)
ap.add_argument("--threads", type=int, default=os.cpu_count() or 1)
ap.add_argument("--out", default=None)
A = ap.parse_args()
WIN, DIM = 5, 100
GLOVE_ITER = int(os.environ.get("GLOVE_ITER", 50))   # 50: the GloVe paper's advice for under 300 dimensions; 15 (its demo) left silence next to "after", "then"
t0 = time.time()

# ── the vocabulary and the sentences, as numbers ──
vocab = [l.split("\t")[0] for l in (LEX / "vocabulary.tsv").read_text(encoding="utf-8").splitlines()[1:]]
idx = {w: i for i, w in enumerate(vocab)}
sents = []
for p in sorted(BOOKS.glob("*.txt")):          # book order (publication years are not in fields.tsv yet)
    for line in p.read_text(encoding="utf-8").splitlines():
        ids = [idx[w] for w in line.split("\t", 1)[-1].split() if w in idx]
        if len(ids) >= 2: sents.append(np.array(ids, dtype=np.int32))
N = len(sents)
rng = np.random.default_rng(A.seed)
if A.setting == "fixed": order = np.arange(N)
elif A.setting == "shuffled": order = rng.permutation(N)
else: order = rng.integers(0, N, N)
order = order[: int(len(order) * A.fraction)]
sample = [sents[i] for i in order]
t_load = time.time() - t0

def as_words():
    class It:
        def __iter__(self):
            for s in sample: yield [vocab[i] for i in s]
    return It()

V = np.full((len(vocab), DIM), np.nan, dtype=np.float32)
extra = {}
if A.algo in ("sgns", "fasttext"):
    from gensim.models import Word2Vec, FastText
    kw = dict(vector_size=DIM, window=WIN, min_count=1, workers=A.threads, seed=A.seed, sg=1, negative=5)
    M = (Word2Vec if A.algo == "sgns" else FastText)(sentences=as_words(), **kw)
    for w, i in M.wv.key_to_index.items(): V[idx[w]] = M.wv.vectors[i]
    extra = {"epochs": M.epochs, "sample": M.sample, "alpha": M.alpha}
    if A.algo == "fasttext": extra.update(min_n=M.wv.min_n, max_n=M.wv.max_n, bucket=M.wv.bucket)
elif A.algo == "ppmi":
    from scipy import sparse
    from sklearn.utils.extmath import randomized_svd
    flat = np.concatenate(sample); sid = np.repeat(np.arange(len(sample)), [len(s) for s in sample])
    f = np.bincount(flat, minlength=len(vocab)) / len(flat)
    keep = rng.random(len(flat)) < np.minimum(1, np.sqrt(1e-5 / np.maximum(f[flat], 1e-12)))   # subsampling
    flat, sid = flat[keep], sid[keep]
    rows, cols = [], []
    for d in range(1, WIN + 1):
        same = sid[:-d] == sid[d:]
        rows += [flat[:-d][same], flat[d:][same]]; cols += [flat[d:][same], flat[:-d][same]]
    r, c = np.concatenate(rows), np.concatenate(cols)
    C = sparse.coo_matrix((np.ones(len(r), dtype=np.float32), (r, c)), shape=(len(vocab),) * 2).tocsr()
    wsum = np.asarray(C.sum(1)).ravel(); csum = np.asarray(C.sum(0)).ravel() ** 0.75
    C = C.tocoo(); tot = C.data.sum()
    pmi = np.log(C.data) + np.log(tot) - np.log(wsum[C.row]) - np.log(csum[C.col] / csum.sum() * tot)
    pos = pmi > 0
    P = sparse.csr_matrix((pmi[pos], (C.row[pos], C.col[pos])), shape=C.shape)
    U, S, _ = randomized_svd(P, DIM, random_state=A.seed)
    W = U * S ** 0.5
    present = wsum > 0
    V[present] = W[present]
    extra = {"cds": 0.75, "eig": 0.5, "sub": 1e-5, "pairs": int(len(r))}
elif A.algo == "lsa":
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.decomposition import TruncatedSVD
    docs = [" ".join(vocab[i] for i in s) for s in sample]
    tf = TfidfVectorizer(vocabulary=vocab, tokenizer=str.split, token_pattern=None, lowercase=False,
                         sublinear_tf=True, norm="l2")
    X = tf.fit_transform(docs)
    svd = TruncatedSVD(DIM, algorithm="randomized", random_state=A.seed).fit(X)
    W = (svd.components_ * svd.singular_values_[:, None]).T
    present = np.asarray((X != 0).sum(0)).ravel() > 0
    V[present] = W[present]
    extra = {"documents": "sentences", "sublinear_tf": True, "norm": "l2", "word_vectors": "V * singular values"}
elif A.algo == "glove":
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "corpus.txt").write_text("\n".join(" ".join(vocab[i] for i in s) for s in sample), encoding="utf-8")
        cnt = np.bincount(np.concatenate(sample), minlength=len(vocab))
        (td / "vocab.txt").write_text("\n".join(f"{vocab[i]} {cnt[i]}" for i in np.argsort(-cnt) if cnt[i] > 0) + "\n", encoding="utf-8")   # final newline: GloVe counts lines
        sh = lambda cmd, i=None, o=None: subprocess.run(cmd, stdin=open(i) if i else None, stdout=open(o, "w") if o else subprocess.DEVNULL,
                                                         stderr=subprocess.DEVNULL, check=True)
        sh([str(GLOVE / "cooccur"), "-vocab-file", str(td / "vocab.txt"), "-window-size", str(WIN), "-memory", "1.0"],
           td / "corpus.txt", td / "cooc.bin")
        sh([str(GLOVE / "shuffle"), "-memory", "1.0", "-seed", str(A.seed)], td / "cooc.bin", td / "cooc.shuf.bin")
        sh([str(GLOVE / "glove"), "-input-file", str(td / "cooc.shuf.bin"), "-vocab-file", str(td / "vocab.txt"),
            "-save-file", str(td / "vec"), "-vector-size", str(DIM), "-threads", str(A.threads), "-iter", str(GLOVE_ITER),
            "-x-max", "10", "-binary", "0", "-seed", str(A.seed)])
        for line in (td / "vec.txt").read_text(encoding="utf-8").splitlines():
            w, *x = line.split(" ")
            if w in idx: V[idx[w]] = np.array(x, dtype=np.float32)
    extra = {"iter": GLOVE_ITER, "x_max": 10}

secs = time.time() - t0
out = Path(A.out) if A.out else OUT / A.setting / A.algo / f"{A.seed:03d}"
out.mkdir(parents=True, exist_ok=True)
np.save(out / "vectors.npy", V.astype(np.float16))   # half precision: 6 MB a model instead of 12; plenty for cosines
import gensim, sklearn, scipy
meta = {"algo": A.algo, "setting": A.setting, "seed": A.seed, "fraction": A.fraction, "threads": A.threads,
        "window": WIN, "dim": DIM, "sentences_in_library": N, "units_drawn": int(len(order)),
        "distinct_units": int(len(np.unique(order))), "tokens": int(sum(len(s) for s in sample)),
        "words_present": int((~np.isnan(V[:, 0])).sum()), "vocabulary": len(vocab),
        "sample_sha1": hashlib.sha1(order.tobytes()).hexdigest()[:16],
        "seconds_load": round(t_load, 1), "seconds_total": round(secs, 1), "settings": extra,
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "gensim": gensim.__version__,
                     "sklearn": sklearn.__version__, "scipy": scipy.__version__},
        "machine": platform.platform(), "when": time.strftime("%Y-%m-%d %H:%M:%S")}
(out / "run.json").write_text(json.dumps(meta, indent=1))
print(f"{A.algo:9} {A.setting:9} seed {A.seed:3}  fraction {A.fraction}: {meta['tokens']:,} tokens, "
      f"{meta['words_present']:,} words, {secs:.0f}s (loading {t_load:.0f}s)  → {out}")
