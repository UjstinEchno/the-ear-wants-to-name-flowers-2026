#!/usr/bin/env python3
"""The attention lexicon: which words your highlights favour, compared with what you read past.
Reads 04-classifier/highlights/highlight_labels.tsv (step 8). Writes 03-lexicon/attention.tsv."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 9 — WHAT YOUR EAR PICKS OUT
# No model: a count. For every word, how many of your highlighted sentences
# use it, against how many of the sentences around them (read, not marked)
# do. The score z says how much more your highlights favour the word than
# chance would explain: above 2 is a strong preference, around 0 is none,
# below 0 is a word you tend to read past. The same comparison is made for
# each colour of your key (green, red, orange, purple) against the others.
# Run:  python3 01-scripts/09_attention.py
# Then: python3 01-scripts/03_decompose.py --ear   (the stream uses this lexicon)
# ─────────────────────────────────────────────────────────────────────────────

# Built-in toolkits: text patterns, maths, counting, options, system.
import re, math, collections, argparse, sys
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# Common words (the, and, which…) are left out: they say nothing about attention.
from seeds import STOP

# The project folder, the highlight sheet from step 8, and the lexicon folder.
BASE = Path(__file__).resolve().parent.parent
SHEET = BASE / "04-classifier" / "highlights" / "highlight_labels.tsv"
LEX = BASE / "03-lexicon"

# Settings.
ap = argparse.ArgumentParser()
# A word needs at least this many sentences (highlighted + not) to get a score.
ap.add_argument("--min-count", type=int, default=5)
A = ap.parse_args()

# The words of a sentence: lowercase, letters only, three letters or more, common words left out.
def toks(s):
    return {w for w in re.findall(r"[a-z]+", s.lower()) if len(w) > 2 and w not in STOP}

# Compare two groups of sentences word by word. For each word: in how many sentences of each group
# it appears, and z, the difference in its log-odds between the groups divided by its uncertainty
# (a standard way to say "this word is over-represented, and not just by luck").
def compare(a, b, minc):
    ca, cb = collections.Counter(), collections.Counter()
    for s in a: ca.update(toks(s))
    for s in b: cb.update(toks(s))
    out = {}
    for w in set(ca) | set(cb):
        if ca[w] + cb[w] < minc: continue
        # Shares in each group (with half a count added, so zeros don't break the maths).
        pa, pb = (ca[w] + .5) / (len(a) + 1), (cb[w] + .5) / (len(b) + 1)
        # Log-odds difference over its standard error.
        z = (math.log(pa / (1 - pa)) - math.log(pb / (1 - pb))) / math.sqrt(1 / (ca[w] + .5) + 1 / (cb[w] + .5))
        out[w] = (round(z, 2), ca[w], cb[w])
    return out

# Read the sheet: columns by name.
lines = SHEET.read_text(encoding="utf-8").splitlines()
cols = [h.split("(")[0] for h in lines[0].split("\t")]
rows = [dict(zip(cols, l.split("\t"))) for l in lines[1:]]

# Highlighted against read-but-not-highlighted.
hi = [r["sentence"] for r in rows if r["highlighted"] == "y"]
no = [r["sentence"] for r in rows if r["highlighted"] == "n"]
main = compare(hi, no, A.min_count)
# Each key colour against the other key colours (key-era highlights only).
KEYS = ["green", "red", "orange", "purple"]
per = {k: compare([r["sentence"] for r in rows if r["key"] == k],
                  [r["sentence"] for r in rows if r["key"] in KEYS and r["key"] != k], 3) for k in KEYS}
# One highlighted sentence per word, as an example of where your attention met it.
example = {}
for s in hi:
    for w in toks(s): example.setdefault(w, s[:140].replace("\t", " "))

# Write the lexicon, strongest preference first.
with open(LEX / "attention.tsv", "w", encoding="utf-8") as f:
    f.write("word\tz\tin_highlights\tin_rest\t" + "\t".join(f"z_{k}" for k in KEYS) + "\texample\n")
    for w, (z, a, b) in sorted(main.items(), key=lambda kv: -kv[1][0]):
        f.write(f"{w}\t{z}\t{a}\t{b}\t" + "\t".join(str(per[k][w][0]) if w in per[k] else "" for k in KEYS)
                + f"\t{example.get(w, '')}\n")

# Summary on screen.
top = sorted(main.items(), key=lambda kv: -kv[1][0])
print(f"{len(hi)} highlighted vs {len(no)} read-but-not sentences; {len(main)} words scored → 03-lexicon/attention.tsv")
print("strongest: " + ", ".join(w for w, _ in top[:25]))
print(f"words with z ≥ 1: {sum(v[0] >= 1 for v in main.values())},  z ≥ 2: {sum(v[0] >= 2 for v in main.values())}")
for k in KEYS:
    print(f"{k:>7}: " + ", ".join(w for w, v in sorted(per[k].items(), key=lambda kv: -kv[1][0])[:12]))

# File a record.
from archive import record_run
record_run("09_attention", params={"min_count": A.min_count, "stopwords": "seeds.STOP", "colour_min_count": 3},
           inputs=[SHEET], outputs=[LEX / "attention.tsv"],
           stats={"highlighted": len(hi), "not_highlighted": len(no), "words": len(main),
                  "z_ge_1": sum(v[0] >= 1 for v in main.values()), "z_ge_2": sum(v[0] >= 2 for v in main.values())},
           snapshot=[LEX / "attention.tsv"])
