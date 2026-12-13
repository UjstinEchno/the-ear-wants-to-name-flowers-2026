#!/usr/bin/env python3
"""Step 10: remove boilerplate from the corpus before training embeddings (doc 04, §11, step 2)."""
# ─────────────────────────────────────────────────────────────────────────────
# BOILERPLATE (added 1 Dec 2026)
# Text that is part of the book's printing, not its writing, and repeats on many pages.
# The embeddings would learn these lines as if the authors had written them dozens of times:
#   running heads   the book or chapter title at the top of every page ("THE AUDIBLE PAST", "ACOUSTIC TERRITORIES")
#   page numbers    and other edge lines with no letters (a print date stamp on every page: "10-07-2019 17:36:47")
#   watermarks      "This content downloaded from …" (JSTOR), repeated on every page
#   cover pages     JSTOR's cover page
#   copyright pages ISBN, Library of Congress, "All rights reserved" … (only in the first 12 pages or the last 5)
# How running heads are found: in a book with pages, take the top 3 and bottom 3 lines of every page,
# ignore digits and case, and count on how many pages each line appears. A line on at least 4 pages
# (and at least 3% of them) is a running head. OCR'd books garble their heads a little differently on
# every page ("24 / Bubba"), so a short edge line with a page number that is at least 80% like a
# running head counts too.
# Books without pages (EPUBs) have no running heads; only their copyright blocks are removed.
#
# Run:  python3 01-scripts/10_boilerplate.py           (dry run: report only, changes nothing)
#       python3 01-scripts/10_boilerplate.py --apply   (remove it)
# --apply keeps each original in 02-corpus/_raw/ and rewrites 02-corpus/<id>.txt, so every later step
# reads the cleaned text without changes. Run it again after step 1 (01_extract.py): it notices when
# a text has been re-extracted and starts from the new one.
# Everything removed is listed in 02-corpus/boilerplate.tsv (book, kind, page, line).
# ─────────────────────────────────────────────────────────────────────────────
import sys, re, hashlib, json, difflib, collections, shutil
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CORPUS = BASE / "02-corpus"; RAW = CORPUS / "_raw"; LOG = CORPUS / "boilerplate.tsv"; STATE = CORPUS / "_raw" / "_cleaned.json"
APPLY = "--apply" in sys.argv
EDGE = 3

def sha(t): return hashlib.sha1(t.encode("utf-8")).hexdigest()

# A line's fingerprint: lowercase, digits and roman page numbers out, spacing and stray marks squashed.
def key(l):
    k = l.lower().replace("﻿", "")
    k = re.sub(r"\d+", " ", k)
    k = re.sub(r"(?<![a-z])[ivxlc]{1,6}(?![a-z])", " ", k)
    k = re.sub(r"[^\w\s’'&:-]", " ", k)
    return re.sub(r"\s+", " ", k).strip()

JSTOR_LINE = re.compile(r"this content downloaded from|all use subject to https?://about\.jstor\.org/terms", re.I)
JSTOR_COVER = re.compile(r"JSTOR is a not-for-profit service", re.I)
COPYRIGHT = [r"copyright|©", r"\bISBN\b", r"library of congress", r"all rights reserved", r"cataloging[- ]in[- ]publication",
             r"british library", r"printed (?:and bound )?in", r"no part of this (?:book|publication)", r"first published"]
def copyright_hits(t): return sum(1 for p in COPYRIGHT if re.search(p, t, re.I))

def clean_paged(pages):
    edge = collections.Counter()
    for p in pages:
        ls = [l for l in p.splitlines() if l.strip()]
        edge.update({key(l) for l in ls[:EDGE] + ls[-EDGE:] if key(l)})
    need = max(4, 0.03 * len(pages))
    heads = {k for k, n in edge.items() if n >= need and len(k) <= 120}
    out, removed = [], []
    for i, p in enumerate(pages):
        if JSTOR_COVER.search(p):
            removed.append((i + 1, "jstor cover page", " ".join(p.split())[:100])); out.append(""); continue
        words = len(p.split())
        # Copyright pages sit in the first pages or the last few (colophons). Elsewhere a page with
        # "Copyright" on it is usually a music example or a figure credit, and stays.
        front_back = i < 12 or i >= len(pages) - 5
        if front_back and words < 400 and copyright_hits(p) >= 2:
            removed.append((i + 1, "copyright page", " ".join(p.split())[:100])); out.append(""); continue
        lines = p.splitlines(); nz = [j for j, l in enumerate(lines) if l.strip()]
        edges = set(nz[:EDGE] + nz[-EDGE:]); drop = set()
        for j, l in enumerate(lines):
            if not l.strip(): continue
            if JSTOR_LINE.search(l): drop.add(j); removed.append((i + 1, "watermark", l.strip())); continue
            if j not in edges: continue
            k = key(l)
            if not re.search(r"[a-z]", k):
                if len(l.strip()) <= 25: drop.add(j); removed.append((i + 1, "page number", l.strip()))
            elif k in heads:
                drop.add(j); removed.append((i + 1, "running head", l.strip()))
            elif len(l.strip()) <= 60 and re.search(r"\d", l) and heads and \
                    max(difflib.SequenceMatcher(None, k, h).ratio() for h in heads) >= 0.8:
                drop.add(j); removed.append((i + 1, "running head (garbled)", l.strip()))
        out.append("\n".join(l for j, l in enumerate(lines) if j not in drop))
    return "\f".join(out), removed

def clean_flat(t):
    blocks = re.split(r"(\n\s*\n)", t); removed = []
    for b in range(0, len(blocks), 2):
        x = blocks[b]
        if len(x.split()) < 300 and copyright_hits(x) >= 2:
            removed.append(("", "copyright block", " ".join(x.split())[:100])); blocks[b] = ""
    return "".join(blocks), removed

state = json.loads(STATE.read_text()) if STATE.exists() else {}
log, summary = [], []
for f in sorted(CORPUS.glob("*.txt")):
    cur = f.read_text(encoding="utf-8"); raw_f = RAW / f.name
    # If this file is the cleaned text we wrote last time, start again from the kept original.
    src = raw_f.read_text(encoding="utf-8") if raw_f.exists() and state.get(f.name) == sha(cur) else cur
    if "\f" in src: new, rem = clean_paged(src.split("\f"))
    else: new, rem = clean_flat(src)
    kinds = collections.Counter(k for _, k, _ in rem)
    words = len(src.split()) - len(new.split())
    summary.append((f.stem, src.count("\f") + 1 if "\f" in src else 0, words, kinds))
    log += [(f.stem, k, str(pg), l) for pg, k, l in rem]
    if APPLY:
        RAW.mkdir(exist_ok=True)
        if src is cur: raw_f.write_text(cur, encoding="utf-8")
        f.write_text(new, encoding="utf-8"); state[f.name] = sha(new)

LOG.write_text("book\tkind\tpage\tline\n" + "\n".join("\t".join(x) for x in log) + "\n", encoding="utf-8")
if APPLY: STATE.write_text(json.dumps(state, indent=0))
tot = collections.Counter()
for s, pages, w, k in sorted(summary, key=lambda x: -x[2]):
    tot.update(k)
    if w: print(f"{w:7,} words  {s[:60]:60}  " + ", ".join(f"{n} {kk}" for kk, n in k.most_common()))
print(f"\n{sum(x[2] for x in summary):,} words in all. " + ", ".join(f"{n} {k}" for k, n in tot.most_common()))
print(("Removed. Originals kept in 02-corpus/_raw/. " if APPLY else "Dry run: nothing changed. ") + f"List: {LOG.relative_to(BASE)}")
