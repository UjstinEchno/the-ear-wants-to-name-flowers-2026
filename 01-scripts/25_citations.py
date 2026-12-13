# Step 25 (since 4 Dec 2026): find citations, bibliography lines, index entries and contents lines in the whole library.
# Reads 02-corpus/*.txt, splits sentences exactly as step 14 does, and sorts each sentence with citations.py:
#   strict -> removed by step 14 without asking (listed in 03-lexicon/citations.tsv)
#   loose  -> 99-items-to-remove/01-citations-review-claude-<date>.tsv: put "r" in the decision column to remove it;
#             blank means keep. A strict line you want back: add it to the review sheet with "k".
# Sentences step 14 already drops as junk are skipped.
import csv, sys, time, collections
from pathlib import Path
HERE = Path(__file__).parent; BASE = HERE.parent
sys.path.insert(0, str(HERE))
from textsplit import clean, sentences, junk, sid
import citations as C
CORPUS = BASE / "02-corpus"; LEX = BASE / "03-lexicon"; REV = BASE / "99-items-to-remove"
DROP = {"spaced letters", "few letters", "reference"}
import json
FIELDS = {r["id"]: r for r in csv.DictReader(open(CORPUS / "fields.tsv", encoding="utf-8"), delimiter="\t")}
# The remix pool (1,240 words): review the loose lines that carry pool words first.
POOL = {w["w"] for w in json.load(open(BASE / "12-visuals" / "space-3d.json", encoding="utf-8"))["words"]}
def pool_words(s): return sorted({w for w in re.findall(r"[a-z][a-z'-]*", s.lower()) if w in POOL})
import re
t0 = time.time(); rows = []; n = collections.Counter()
for p in sorted(CORPUS.glob("*.txt")):
    bid = p.stem; fiction = FIELDS.get(bid, {}).get("genre", "").lower() == "fiction"
    t = clean(p.read_text(encoding="utf-8").replace("­", ""))
    for s in sentences(t):
        ws = s.split()
        if not ws or junk(s, ws) in DROP: continue
        n["sentences"] += 1
        r = C.strict(s, fiction)
        if r: rows.append((sid(bid, s), bid, "strict", r, s)); n["strict"] += 1; n["strict: " + r] += 1; continue
        r = C.loose(s)
        if r: rows.append((sid(bid, s), bid, "loose", r, s)); n["loose"] += 1; n["loose: " + r] += 1
with open(LEX / "citations.tsv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["sentence_id", "book", "tier", "reason", "sentence"]); w.writerows(rows)
# The review sheet keeps any decisions already made.
old = {}
for q in REV.glob("01-citations-review-*.tsv"):
    for r in csv.DictReader(open(q, encoding="utf-8"), delimiter="\t"): old[r["sentence_id"]] = r["decision"]
name = REV / "01-citations-review-claude-04122026.tsv"
with open(name, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["decision", "pool_words", "sentence_id", "book", "reason", "sentence"])
    keep = [(i, b, tier, r, s) for i, b, tier, r, s in rows if tier == "loose" or old.get(i)]
    keep.sort(key=lambda x: (-len(pool_words(x[4])), x[1]))
    for i, b, tier, r, s in keep: w.writerow([old.get(i, ""), ", ".join(pool_words(s)), i, b, ("[strict] " if tier == "strict" else "") + r, s])
for k, v in sorted(n.items()): print(f"{k}: {v:,}")
print(f"{time.time() - t0:.0f} s  ->  {name.name}")
