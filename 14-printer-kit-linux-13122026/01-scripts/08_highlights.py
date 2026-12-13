#!/usr/bin/env python3
"""Import your Zotero highlights, find them in the corpus, and build a training sheet from them.
Outputs 04-classifier/highlights/: zotero_highlights.tsv (every highlight, as Zotero has it),
highlight_labels.tsv (corpus sentences marked highlighted or not, with your colour key),
methods_highlights.tsv (highlights in the methods shelf, 09-methods/: kept apart, never used as labels) and
unmatched.tsv (highlights from books that are in neither, or that couldn't be found)."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 8 — YOUR HIGHLIGHTS AS LABELS
# Instead of labelling a spreadsheet, use the passages you already highlighted
# while reading. Each highlight is located in the corpus text of its book; the
# sentences it covers become "highlighted: y", and the sentences around them
# that you read but didn't mark become "highlighted: n". Your colour key
# (from 31 Oct 2026) becomes a second label:
#   green  = sonic-metaphor-adjacent     orange = actionable strategy
#   red    = important to the essay      purple = a question
# Zotero is never modified: the script reads a temporary copy of its database.
# Run:  python3 01-scripts/08_highlights.py
#       python3 01-scripts/08_highlights.py --db /path/to/zotero.sqlite
# Then: python3 01-scripts/07_train.py --sheet highlights --column highlighted
#       python3 01-scripts/07_train.py --sheet highlights --column key --positive green
# ─────────────────────────────────────────────────────────────────────────────

# Built-in toolkits: databases, text patterns, accents, copying, temporary files, randomness, options, system.
import sqlite3, re, unicodedata, shutil, tempfile, random, argparse, collections, sys
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# The same cleaning, sentence splitting and junk test as step 6.
from textsplit import clean, sentences, junk, sid, GLYPHS

# The project folder, the corpus, and where this step writes.
BASE = Path(__file__).resolve().parent.parent
CORPUS, OUT = BASE / "02-corpus", BASE / "04-classifier" / "highlights"
# The methods shelf: papers about how to build the system (folder 13 of the libraries).
METHODS = BASE / "09-methods"
OUT.mkdir(parents=True, exist_ok=True)

# Settings you can change from the command line.
ap = argparse.ArgumentParser()
# Where Zotero keeps its database (the standard place on a Mac).
ap.add_argument("--db", default=str(Path.home() / "Zotero" / "zotero.sqlite"))
# The day your colour key starts: highlights made before it get no key label.
ap.add_argument("--key-from", default="2026-10-31")
# How far either side of your first and last highlight in a book counts as "read" (in letters).
ap.add_argument("--margin", type=int, default=6000)
# Unhighlighted sentences to keep per highlighted one (so the two sides stay roughly balanced).
ap.add_argument("--neg-ratio", type=float, default=2.0)
# Shortest and longest sentence kept, in words.
ap.add_argument("--min-words", type=int, default=6)
ap.add_argument("--max-words", type=int, default=80)
# The random seed for choosing unhighlighted sentences.
ap.add_argument("--seed", type=int, default=1902)
A = ap.parse_args()

# Your colour key, by Zotero's colour codes.
COLOUR = {"#5fb236": "green", "#f19837": "orange", "#ff6666": "red", "#a28ae5": "purple",
          "#ffd400": "yellow", "#e56eee": "pink", "#2ea8e5": "blue"}
KEY = {"green": "sonic-metaphor-adjacent", "orange": "actionable strategy",
       "red": "important to the essay", "purple": "a question"}

# 1. READ ZOTERO (from a copy, so a running Zotero is never disturbed).
tmp = Path(tempfile.mkdtemp()) / "zotero-copy.sqlite"
shutil.copy2(A.db, tmp)
# Zotero keeps its newest changes in a log file beside the database (zotero.sqlite-wal)
# until it merges them in. Copy that log too, or recent highlights are missed.
# (Fixed 1 December 2026: before this, 21 of 35 highlights in one paper were missing.)
wal = Path(A.db + "-wal")
if wal.exists():
    shutil.copy2(wal, Path(str(tmp) + "-wal"))
# Open the copy normally (not read-only), so SQLite can read the log into it.
# This changes only the temporary copy; Zotero's own files are never touched.
db = sqlite3.connect(tmp)
# Every highlight or underline with text: its id, colour, text, comment, date, and its book's title.
rows = db.execute("""
  SELECT a.itemID, a.color, a.text, COALESCE(a.comment, ''), i.dateAdded, COALESCE(tv.value, '?')
  FROM itemAnnotations a
  JOIN items i ON i.itemID = a.itemID
  JOIN itemAttachments att ON att.itemID = a.parentItemID
  LEFT JOIN itemData d ON d.itemID = att.parentItemID
       AND d.fieldID = (SELECT fieldID FROM fields WHERE fieldName = 'title')
  LEFT JOIN itemDataValues tv ON tv.valueID = d.valueID
  WHERE a.text IS NOT NULL AND length(a.text) > 0""").fetchall()
# Tags on each highlight (e.g. "sonic metaphor").
tags = collections.defaultdict(list)
for iid, name in db.execute("SELECT it.itemID, t.name FROM itemTags it JOIN tags t USING(tagID)"): tags[iid].append(name)
db.close()

# Each highlight as a record: colour name, and its key label if it was made after the key started.
H = []
for iid, col, text, comment, date, title in rows:
    name = COLOUR.get(col, col)
    era = "key" if date[:10] >= A.key_from else "pre-key"
    H.append({"zid": iid, "colour": name, "key": name if era == "key" and name in KEY else "",
              "era": era, "date": date[:10], "title": title, "comment": comment.replace("\t", " ").replace("\n", " "),
              "tags": ", ".join(tags[iid]), "text": text.replace("\t", " ").replace("\n", " ")})
# Save every highlight as Zotero has it, before any matching.
with open(OUT / "zotero_highlights.tsv", "w", encoding="utf-8") as f:
    f.write("zotero_id\tdate\tcolour\tkey\tera\ttitle\ttags\tcomment\ttext\n")
    for h in H: f.write(f"{h['zid']}\t{h['date']}\t{h['colour']}\t{h['key']}\t{h['era']}\t{h['title']}\t{h['tags']}\t{h['comment']}\t{h['text']}\n")

# 2. MATCHING. Highlights and corpus text are compared as bare letters and digits: no spaces,
# punctuation or capitals, so OCR spacing errors ("Halfwa y") and odd quote marks don't matter.
def norm(t):
    # The same letter repair as the corpus gets (Zotero stores the PDF's symbols too).
    for g, ch in GLYPHS.items(): t = t.replace(g, ch)
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", t).lower())

# The texts a folder's manifest keeps (as in step 6).
def kept(folder):
    texts, man = [], folder / "manifest.tsv"
    if not man.exists(): return texts
    for row in man.read_text(encoding="utf-8").splitlines()[1:]:
        c = row.split("\t")
        if c[5].startswith("duplicate") or c[6]: continue
        if (folder / f"{c[0]}.txt").exists(): texts.append(folder / f"{c[0]}.txt")
    return texts
# For each text: its sentences, each sentence's span in the text's bare-letter string, and that string.
def load(texts):
    docs = {}
    for f in sorted(texts):
        sents, spans, parts, pos = sentences(clean(f.read_text(encoding="utf-8"))), [], [], 0
        for s in sents:
            n = norm(s); spans.append((pos, pos + len(n))); parts.append(n); pos += len(n)
        docs[f.stem] = {"sents": sents, "spans": spans, "flat": "".join(parts)}
    return docs
# The corpus, and the methods shelf (empty if 09-methods/ hasn't been extracted yet).
DOC = load(kept(CORPUS))
MDOC = load(kept(METHODS))

# Find one highlight: the text it's in, and where (start and end in that text's bare-letter string).
def locate(h, docs=DOC):
    n = norm(h["text"])
    # Too short to place reliably (a single word or two).
    if len(n) < 25: return None
    # Exact: the whole highlight appears in a text.
    for tid, d in docs.items():
        i = d["flat"].find(n)
        if i >= 0: return tid, i, i + len(n), "exact"
    # Partial: a 40-letter piece from the start, middle or end appears; the span is estimated from it.
    for off in (0, len(n) // 2 - 20, len(n) - 40):
        piece = n[max(off, 0):max(off, 0) + 40]
        for tid, d in docs.items():
            i = d["flat"].find(piece)
            if i >= 0:
                start = max(0, i - max(off, 0)); return tid, start, start + len(n), "partial"
    # Not in the corpus (the book isn't there, or its text differs too much).
    return None

# Locate every highlight: in the corpus first, then on the methods shelf.
found, methods, missing = [], [], []
for h in H:
    r = locate(h)
    if r: h["tid"], h["a"], h["b"], h["how"] = r; found.append(h); continue
    r = locate(h, MDOC)
    if r: h["tid"], h["a"], h["b"], h["how"] = r; methods.append(h)
    else: missing.append(h)
# Methods highlights are a record of how the system was built, not labels: listed here, never trained on.
with open(OUT / "methods_highlights.tsv", "w", encoding="utf-8") as f:
    f.write("zotero_id\tdate\tcolour\tkey\ttitle\tcomment\tmethods_text\tmatch\ttext\n")
    for h in methods:
        f.write(f"{h['zid']}\t{h['date']}\t{h['colour']}\t{h['key']}\t{h['title']}\t{h['comment']}\t{h['tid']}\t{h['how']}\t{h['text']}\n")
# Save the ones that couldn't be placed, so nothing disappears silently.
with open(OUT / "unmatched.tsv", "w", encoding="utf-8") as f:
    f.write("zotero_id\tcolour\ttitle\ttext\n")
    for h in missing: f.write(f"{h['zid']}\t{h['colour']}\t{h['title']}\t{h['text']}\n")

# 3. LABELS. A sentence is "highlighted" when a highlight covers at least 30% of it, or when it
# holds at least 60% of a (short) highlight. A sentence covered by several highlights takes the
# colour of the one covering most of it.
pos, neg = {}, []
by_text = collections.defaultdict(list)
for h in found: by_text[h["tid"]].append(h)
rng = random.Random(A.seed)
for tid, hs in by_text.items():
    d = DOC[tid]
    # The stretch of the book you evidently read: first highlight to last, plus a margin.
    lo, hi = min(h["a"] for h in hs) - A.margin, max(h["b"] for h in hs) + A.margin
    cands = []
    for s, (a, b) in zip(d["sents"], d["spans"]):
        words = re.findall(r"[a-zà-ÿ']+", s.lower())
        if not (A.min_words <= len(words) <= A.max_words) or junk(s, words): continue
        best, cover = None, 0.0
        for h in hs:
            ov = min(b, h["b"]) - max(a, h["a"])
            if ov <= 0: continue
            c = max(ov / max(b - a, 1), ov / max(h["b"] - h["a"], 1) if ov / max(h["b"] - h["a"], 1) >= 0.6 else 0)
            if ov / max(b - a, 1) >= 0.3 or ov / max(h["b"] - h["a"], 1) >= 0.6:
                if c > cover: best, cover = h, c
        i = sid(tid, s)
        if best: pos[i] = (tid, s, best)
        elif lo <= a <= hi: cands.append((i, tid, s))
    # Unhighlighted sentences from the read stretch, up to neg_ratio per highlighted sentence here.
    k = round(A.neg_ratio * sum(1 for v in pos.values() if v[0] == tid))
    rng.shuffle(cands); neg += cands[:k]

# Write the training sheet (same layout idea as the sentence sheet; step 7 reads it by column name).
SHEET = OUT / "highlight_labels.tsv"
with open(SHEET, "w", encoding="utf-8") as f:
    f.write("id\thighlighted(y/n)\tkey\tcolour\tera\tnote\ttext\tdrawn_by\tsentence\n")
    for i, (tid, s, h) in pos.items():
        note = "; ".join(x for x in (h["comment"], h["tags"]) if x)
        f.write(f"{i}\ty\t{h['key']}\t{h['colour']}\t{h['era']}\t{note}\t{tid}\tzotero:{h['zid']}:{h['how']}\t{s.replace(chr(9), ' ')}\n")
    for i, tid, s in neg:
        f.write(f"{i}\tn\t\t\t\t\t{tid}\tread-not-highlighted\t{s.replace(chr(9), ' ')}\n")

# Summary.
cnt = collections.Counter(h["colour"] for h in found)
keyc = collections.Counter(v[2]["key"] for v in pos.values() if v[2]["key"])
print(f"{len(H)} highlights in Zotero; {len(found)} found in the corpus "
      f"({sum(h['how'] == 'exact' for h in found)} exact, {sum(h['how'] == 'partial' for h in found)} partial), "
      f"{len(methods)} on the methods shelf → methods_highlights.tsv, {len(missing)} not found → unmatched.tsv")
print(f"{len(by_text)} corpus texts carry highlights; {len(pos)} sentences highlighted, {len(neg)} read-but-not-highlighted")
print("key labels on highlighted sentences (from " + A.key_from + "): " + ", ".join(f"{k} {v}" for k, v in keyc.most_common()))
print(f"→ {SHEET.relative_to(BASE)}")

# File a record (the highlight list and the sheet are snapshotted: Zotero itself can change later).
from archive import record_run
record_run("08_highlights", params={"db": A.db, "key_from": A.key_from, "key": KEY, "margin": A.margin,
           "neg_ratio": A.neg_ratio, "min_words": A.min_words, "max_words": A.max_words, "seed": A.seed},
           inputs=[CORPUS / "manifest.tsv"],
           outputs=[OUT / "zotero_highlights.tsv", SHEET, OUT / "methods_highlights.tsv", OUT / "unmatched.tsv"],
           stats={"zotero_highlights": len(H), "found": len(found), "methods": len(methods), "missing": len(missing), "texts": len(by_text),
                  "highlighted_sentences": len(pos), "not_highlighted": len(neg), "key_labels": dict(keyc),
                  "colours_found": dict(cnt)},
           snapshot=[OUT / "zotero_highlights.tsv", SHEET, OUT / "methods_highlights.tsv"])
