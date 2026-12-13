#!/usr/bin/env python3
"""Step 6 of the embeddings plan: fix the vocabulary once, for all five models and every bootstrap sample.
Writes 03-lexicon/vocabulary.tsv (one row per word the models learn) and 03-lexicon/rare_pool_words.tsv."""
# ─────────────────────────────────────────────────────────────────────────────
# VOCABULARY (3 Dec 2026)
# Every word used 5 times or more in the training text, plus every word in the remix pool however rare,
# as long as the training text uses it at least once. Justin: the rare pool words "might point the way forward
# or expose a weakness in this intertextual body of sound word knowledge" — their uncertainty is the point.
# A word with under 5 uses gets a shaky position; its spread across the bootstrap models shows how shaky.
# All five models use exactly this list (inside them the frequency threshold is 0: Gensim min_count=1), so
# they can be compared. Words outside it can still be placed by FastText from their pieces, marked as such.
# Pool words are matched through the training text's spelling (spellings.tsv: channelled → channeled) and
# apostrophes (’ → ').
# Run:  python3 01-scripts/16_vocabulary.py
# ─────────────────────────────────────────────────────────────────────────────
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import spellings
BASE = Path(__file__).resolve().parent.parent; LEX = BASE / "03-lexicon"
CUTOFF = 5

B = {r["word"]: r for r in csv.DictReader(open(LEX / "burstiness.tsv", encoding="utf-8"), delimiter="\t")}
SP = spellings.load()
pool = {}
for r in csv.DictReader(open(LEX / "labels.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    l, c = r["label(y/n/?)"].strip(), r["claude"].strip()
    if not ((l == "y") if l else (c.startswith("y") if c else r["auto"] == "in")): continue
    w = r["word"].lower().replace("’", "'"); w = SP.get(w, w)
    pool.setdefault(w, (r["word"], r["category"], r["also"]))

rows, rare, absent = [], [], []
for w, b in B.items():
    u = int(b["uses"]); p = pool.get(w)
    if u >= CUTOFF or p:
        why = "uses" if u >= CUTOFF else "pool"
        rows.append((w, u, b["books"], why, p[1] if p else "", p[2] if p else "", b["bursty"], b["home_book"], b["home_share"]))
        if why == "pool": rare.append((p[0], w, u, b["books"], b["home_book"], p[1], p[2]))
absent = [(v[0], w) for w, v in pool.items() if w not in B]
rows.sort(key=lambda r: -r[1])
with open(LEX / "vocabulary.tsv", "w", encoding="utf-8") as f:
    f.write("word\tuses\tbooks\tin_because\tpool_group\tpool_also\tbursty\thome_book\thome_share\n")
    for r in rows: f.write("\t".join(map(str, r)) + "\n")
with open(LEX / "rare_pool_words.tsv", "w", encoding="utf-8") as f:
    f.write("word\tin_training_text\tuses\tbooks\thome_book\tgroup\talso\n")
    for r in sorted(rare, key=lambda r: (r[5], -r[2])): f.write("\t".join(map(str, r)) + "\n")
print(f"vocabulary: {len(rows):,} words ({sum(r[3] == 'uses' for r in rows):,} used {CUTOFF}+ times, "
      f"{len(rare)} rare pool words added); pool words in it: {sum(1 for r in rows if r[4] or r[0] in pool):,} of {len(pool):,}")
if absent: print(f"pool words not in the training text at all (FastText only): {len(absent)}: " + ", ".join(a for a, _ in absent))

from archive import record_run
record_run("16_vocabulary", params={"cutoff": CUTOFF, "plus": "every remix-pool word used at least once"},
           inputs=[LEX / "burstiness.tsv", LEX / "labels.tsv", LEX / "spellings.tsv"],
           outputs=[LEX / "vocabulary.tsv", LEX / "rare_pool_words.tsv"],
           stats={"vocabulary": len(rows), "rare_pool_added": len(rare), "pool_absent": len(absent)})
