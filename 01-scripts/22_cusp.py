#!/usr/bin/env python3
"""Catastrophe geometry, first experiment (3 Dec 2026): does a word's use jump between two senses as its context
turns more or less sonic? (doc 06, §5: the cusp). Writes 12-visuals/cusp.json for the cusp viewer.
For each target word, every use in the training text becomes two numbers:
  state x     which of the word's two senses this use is closer to. The uses are placed by averaging the SGNS
              positions of the words around them (5 on each side, function words left out), then split in two with
              k-means; x runs from −1 (the other sense) to +1 (the sense nearer sound), through the two centres.
  dial a      how sonic the surrounding passage is: the 3 sentences before and the 3 after (not the sentence itself),
              averaged and measured against the sound centre (the onomatopoeia seeds). Given as a rank, 0 to 1.
A cusp shows as a jump: at low a the uses sit in one sense, at high a in the other, and in between there is a zone
where both are common (bistability). Each sense is named by the context words most typical of it.
SGNS: the 50 bootstrap models lined up (Procrustes) and averaged. MODELS= and VOCAB= as in 20_space_3d.py."""
import os, csv, json, sys, collections, re
from pathlib import Path
import numpy as np
from scipy.linalg import orthogonal_procrustes
from sklearn.cluster import KMeans
sys.path.insert(0, str(Path(__file__).parent)); import spellings; from seeds import SEEDS
BASE = Path(__file__).resolve().parent.parent; LEX = BASE / "03-lexicon"; BOOKS = BASE / "10-training-text" / "books"
MOD = Path(os.environ.get("MODELS", BASE / "11-models"))
vocab = ([l for l in Path(os.environ["VOCAB"]).read_text(encoding="utf-8").split("\n")] if os.environ.get("VOCAB") else
         [r["word"] for r in csv.DictReader(open(LEX / "vocabulary.tsv", encoding="utf-8"), delimiter="\t")])
ix = {w: i for i, w in enumerate(vocab)}; SP = spellings.load()
TARGETS = "tone bright noise warm loud echo resonance harmony pitch sharp flat color dissonance attuned timbre low-key".split()
WIN, PASS, CAP = 5, 3, 1500

ms = sorted((MOD / "bootstrap" / "sgns").glob("*/vectors.npy"))
CACHE = MOD / "_sgns_aligned_mean.npy"           # the lined-up average, kept so reruns are quick
if CACHE.exists() and CACHE.stat().st_mtime > max(m.stat().st_mtime for m in ms): E = np.load(CACHE); ms = []
ref = np.nan_to_num(np.load(ms[0]) if ms else np.zeros((1, 1)).astype(np.float32)); ref /= np.maximum(np.linalg.norm(ref, axis=1, keepdims=True), 1e-9)
acc = np.zeros_like(ref); n = np.zeros(len(ref))
for m in ms:
    V = np.load(m).astype(np.float32); have = ~np.isnan(V[:, 0]); V = np.nan_to_num(V)
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
    ok = have & (np.abs(ref).sum(1) > 0); R, _ = orthogonal_procrustes(V[ok], ref[ok])
    acc[have] += (V @ R)[have]; n[have] += 1
if ms:
    E = acc / np.maximum(n, 1)[:, None]; E /= np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-9); np.save(CACHE, E)
seeds = [ix[SP.get(w, w)] for w in SEEDS["onomatopoeia"].split() if SP.get(w, w) in ix]
centre = E[seeds].mean(0); centre /= np.linalg.norm(centre)
# the seven sound poles (sound_poles.tsv): the dial can measure the passage against any of them
POLES = list(csv.DictReader(open(LEX / "sound_poles.tsv", encoding="utf-8"), delimiter="\t"))
PC = []
for p in POLES:
    ids = [ix[SP.get(w, w)] for w in p["seeds"].split() if SP.get(w, w) in ix]; c = E[ids].mean(0); PC.append(c / np.linalg.norm(c))
PC = np.stack(PC)

uses = collections.Counter()
books = []
for p in sorted(BOOKS.glob("*.txt")):
    lines = [l.split("\t", 1) for l in p.read_text(encoding="utf-8").splitlines()]
    sents = [l[-1].split() for l in lines]; sids = [l[0] for l in lines]
    books.append((p.stem, sents, sids)); [uses.update(s) for s in sents]
STOP = {w for w, _ in uses.most_common(150)} | {w for w in uses if w.startswith("<")}
def mean_vec(ws):
    ids = [ix[w] for w in ws if w in ix and w not in STOP]
    if len(ids) < 2: return None
    v = E[ids].mean(0); return v / (np.linalg.norm(v) or 1)

out = {"made": "SGNS, 50 bootstrap models lined up and averaged", "words": {}, "poles": [[p["pole"], p["theory"]] for p in POLES]}
for t in TARGETS:
    rows = []
    for bid, sents, sids in books:
        for si, s in enumerate(sents):
            for pos in [k for k, w in enumerate(s) if w == t]:
                u = mean_vec(s[max(0, pos - WIN):pos] + s[pos + 1:pos + 1 + WIN])
                around = [w for j in range(max(0, si - PASS), min(len(sents), si + PASS + 1)) if j != si for w in sents[j]]
                pv = mean_vec(around)
                if u is None or pv is None: continue
                snip = " ".join(s[max(0, pos - 8):pos + 9])
                rows.append((u, float(pv @ centre), snip, bid, s[max(0, pos - WIN):pos] + s[pos + 1:pos + 1 + WIN], sids[si], PC @ pv))
    if len(rows) < 3: print(t, "too few uses:", len(rows)); continue
    rng = np.random.default_rng(1)
    if len(rows) > CAP: rows = [rows[i] for i in sorted(rng.choice(len(rows), CAP, replace=False))]
    U = np.stack([r[0] for r in rows]); A = np.array([r[1] for r in rows])
    km = KMeans(2, n_init=10, random_state=1).fit(U); c0, c1 = km.cluster_centers_
    sound = 1 if (c1 @ centre) > (c0 @ centre) else 0
    cs, co = (c1, c0) if sound == 1 else (c0, c1)
    axis = cs - co; mid = (cs + co) / 2
    x = (U - mid) @ axis / ((axis @ axis) / 2)            # −1 at the other centre, +1 at the sound centre
    lab = (km.labels_ == sound).astype(int)
    a = np.argsort(np.argsort(A)) / max(len(A) - 1, 1)
    # names: context words most typical of each sense (smoothed log-odds)
    cnt = [collections.Counter(), collections.Counter()]
    for r, l in zip(rows, lab): cnt[l].update(w for w in r[4] if w not in STOP and w != t)
    def typical(k):
        T = [sum(c.values()) for c in cnt]
        sc = {w: np.log((cnt[k][w] + .5) / (T[k] + 1)) - np.log((cnt[1 - k][w] + .5) / (T[1 - k] + 1)) for w in cnt[k] if cnt[k][w] >= 3}
        return [w for w, _ in sorted(sc.items(), key=lambda z: -z[1])[:6]]
    # dial against each pole, as a rank
    AP = np.stack([r[6] for r in rows]); ap = np.argsort(np.argsort(AP, 0), 0) / max(len(rows) - 1, 1)
    # three senses: room for a sense that is not sound at all (the tone of an email)
    km3 = KMeans(3, n_init=10, random_state=1).fit(U); l3 = km3.labels_
    c3 = [collections.Counter() for _ in range(3)]
    for r, l in zip(rows, l3): c3[l].update(w for w in r[4] if w not in STOP and w != t)
    def typical3(k):
        T = [sum(c.values()) for c in c3]; rest = collections.Counter(); [rest.update(c3[j]) for j in range(3) if j != k]; Tr = sum(rest.values())
        sc = {w: np.log((c3[k][w] + .5) / (T[k] + 1)) - np.log((rest[w] + .5) / (Tr + 1)) for w in c3[k] if c3[k][w] >= 3}
        return [w for w, _ in sorted(sc.items(), key=lambda z: -z[1])[:6]]
    order3 = list(np.argsort([-(km3.cluster_centers_[k] / np.linalg.norm(km3.cluster_centers_[k])) @ centre for k in range(3)]))
    l3 = np.array([order3.index(l) for l in l3])
    bins = np.minimum((a * 10).astype(int), 9)
    share = [float(lab[bins == b].mean()) if (bins == b).any() else None for b in range(10)]
    both = [b for b in range(10) if share[b] is not None and .25 <= share[b] <= .75]
    out["words"][t] = {"n": len(rows), "uses_in_library": uses[t], "sound": typical(1), "other": typical(0), "share": share,
                       "bistable": [min(both) / 10, (max(both) + 1) / 10] if both else None,
                       "senses3": [typical3(order3[k]) for k in range(3)],
                       "u": [[round(float(a[i]), 3), round(float(x[i]), 3), int(lab[i]), rows[i][5], rows[i][3], [round(float(v), 2) for v in ap[i]], int(l3[i])] for i in range(len(rows))]}
    print(f"{t:11} {len(rows):5} uses  sound-sense share by dial tenth: " + " ".join("-" if s is None else f"{s:.2f}" for s in share) +
          f"  | sound: {', '.join(typical(1)[:4])} | other: {', '.join(typical(0)[:4])}")
# ── the full sentence of every use, as the book has it (same sentence ids as steps 6, 8 and 14), and each book's
#    genre and field (02-corpus/fields.tsv), so the viewer can split the uses by them ──
from textsplit import clean, sentences, sid as sid_of
need = collections.defaultdict(set)
for d in out["words"].values():
    for u in d["u"]: need[u[4]].add(u[3])
orig = {}
for b, ids in need.items():
    for s in sentences(clean((BASE / "02-corpus" / f"{b}.txt").read_text(encoding="utf-8").replace("\u00ad", ""))):
        k = sid_of(b, s)
        if k in ids: orig[k] = s if len(s) <= 700 else s[:700] + "…"
F = {r["id"]: r for r in csv.DictReader(open(BASE / "02-corpus" / "fields.tsv", encoding="utf-8"), delimiter="\t")}
genres = sorted({F.get(b, {}).get("genre", "") or "?" for b in need}); fields = sorted({F.get(b, {}).get("field", "") or "?" for b in need})
out["genres"], out["fields"], out["books"] = genres, fields, {}
for b in need:
    f = F.get(b, {}); out["books"][b] = [b.split("-", 1)[-1].rsplit("-", 1)[0].replace("-", " "), genres.index(f.get("genre", "") or "?"), fields.index(f.get("field", "") or "?")]
for d in out["words"].values():
    for u in d["u"]: u.append(orig.get(u[3], ""))     # u = [dial, x, sense, sentence id, book, dial per pole, sense of 3, sentence, (x, sense from BERT)]
# ── contextual senses, when 23_contextual.py has run: the same split, made on BERT's positions for each use ──
cv = BASE / "12-visuals" / "contextual_vectors.npz"
if cv.exists():
    Zf = np.load(cv); Z = {k: Zf[k] for k in Zf.files}     # read each array once (an .npz decompresses on every access)
    key = {(w, s): i for i, (w, s) in enumerate(zip(Z["word"], Z["sid"]))}
    for t, d in out["words"].items():
        ids = [key.get((t, u[3])) for u in d["u"]]
        ok = [i is not None and Z["found"][i] for i in ids]
        if sum(ok) < 10: continue
        Vc = np.stack([Z["v"][i].astype(np.float32) for i, k in zip(ids, ok) if k]); Vc /= np.linalg.norm(Vc, axis=1, keepdims=True)
        km = KMeans(2, n_init=10, random_state=1).fit(Vc)
        lab_s = np.array([u[2] for u, k in zip(d["u"], ok) if k])
        one = 1 if (lab_s[km.labels_ == 1].mean() if (km.labels_ == 1).any() else 0) >= (lab_s[km.labels_ == 0].mean() if (km.labels_ == 0).any() else 0) else 0
        cs, co = km.cluster_centers_[one], km.cluster_centers_[1 - one]; ax = cs - co
        xc = (Vc - (cs + co) / 2) @ ax / ((ax @ ax) / 2); lc = (km.labels_ == one).astype(int)
        it = iter(range(len(Vc)))
        for u, k in zip(d["u"], ok):
            if k: j = next(it); u += [round(float(xc[j]), 3), int(lc[j])]
            else: u += [None, None]
        agree = float((lc == lab_s).mean())
        # names for BERT's two senses: the words most typical of each sense's sentences
        cc = [collections.Counter(), collections.Counter()]
        for u, k in zip([u for u, k in zip(d["u"], ok) if k], lc):
            cc[k].update(w for w in re.findall(r"[a-z][a-z'-]+", u[7].lower()) if w not in STOP and w != t)
        def typ(k):
            T = [sum(c.values()) for c in cc]
            sc = {w: np.log((cc[k][w] + .5) / (T[k] + 1)) - np.log((cc[1 - k][w] + .5) / (T[1 - k] + 1)) for w in cc[k] if cc[k][w] >= 3}
            return [w for w, _ in sorted(sc.items(), key=lambda z: -z[1])[:6]]
        d["ctx"] = {"agree": round(agree, 2), "sound": typ(1), "other": typ(0)}
        print(f"{t:11} contextual split agrees with the averaged-neighbours split on {agree:.0%} of uses")
contextual = []
for t, d in out["words"].items():
    for u in d["u"]:
        contextual.append({"word": t, "sid": u[3], "book": u[4], "sentence": orig.get(u[3], "")})
(BASE / "12-visuals" / "uses_for_contextual.json").write_text(json.dumps(contextual, ensure_ascii=False), encoding="utf-8")
print(f"{len(orig):,} sentences found of {sum(len(v) for v in need.values()):,}")
(BASE / "12-visuals" / "cusp.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
