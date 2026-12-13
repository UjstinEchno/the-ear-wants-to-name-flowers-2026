#!/usr/bin/env python3
"""Label the word sheet one key at a time, in Terminal. Writes straight into 03-lexicon/labels.tsv."""
# ─────────────────────────────────────────────────────────────────────────────
# WORD LABELLER (added 1 Dec 2026)
# Shows one word at a time from 03-lexicon/labels.tsv, in the sheet's order (doubtful words first),
# with why it was picked and an example of it in your books. Press one key:
#   n  keep it out           y  bring it in          ?  unsure (counts as blank)
#   p  phrase: not on its own, but yes as part of the pair shown under "usually" (acoustic indices).
#      The single word stays out; the pair is written in the note column ("phrase: acoustic indices")
#      so phrases can be brought in as units later.
#   space or return: skip (leave blank: the automatic rule decides)
#   c  type a category for the word (e.g. resonance, radiation, relay), then return
#   b  back one word         q  save and quit
# Saving only changes the row you are on: the sheet is re-read first, so edits made to it elsewhere
# (by hand, or by another program) are kept.
# Every key is saved at once, so you can quit any time and carry on later where you stopped.
# For each word it also shows the word it most often sits next to ("acoustic arenas 63%"), because a
# word's sound sometimes lives in a phrase (noise abatement), and examples from up to three different books.
# These come from a one-off scan of the corpus, kept in 03-lexicon/_label_contexts.json (rebuilt if the corpus changes).
# Run:  python3 01-scripts/label_words.py            (starts at the first word you haven't marked)
#       python3 01-scripts/label_words.py --from 400 (start at row 400)
#       python3 01-scripts/label_words.py --revisit      (only the words you've already marked)
#       python3 01-scripts/label_words.py --revisit p,n (only the words marked p or n)
#       python3 01-scripts/label_words.py --check       (only the words Claude marked in its first pass, 1 Dec 2026)
# Claude's first pass: the "claude" column says what Claude marked and why ("y", "n: false root", "suggest y (...)").
# In --check, pressing y, n, p or ? makes the mark yours and clears Claude's note; space leaves it for later.
# ─────────────────────────────────────────────────────────────────────────────
import sys, os, argparse, textwrap
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--sheet", default=str(BASE / "03-lexicon" / "labels.tsv"))
ap.add_argument("--from", dest="start", type=int, default=None, help="row to start at (1 = first word)")
ap.add_argument("--check", action="store_true", help="step only through the rows Claude marked")
ap.add_argument("--revisit", nargs="?", const="y,n,p,?", default=None, help="step only through words already marked (e.g. p,n)")
A = ap.parse_args()
SHEET = Path(A.sheet)

lines = SHEET.read_text(encoding="utf-8").splitlines()
import re, json, collections
head, rows = lines[0].split("\t"), [l.split("\t") for l in lines[1:]]
col = {h.split("(")[0]: i for i, h in enumerate(head)}
L, W, WHY, AUTO, CAT, CTX, NOTE = col["label"], col["word"], col.get("why"), col.get("auto"), col.get("category"), col.get("context"), col.get("note")
CLA = col.get("claude")
ALS = col.get("also")      # other groups, since 2 Dec 2026 (shown, edited in Numbers)
for r in rows: r += [""] * (len(head) - len(r))
by_word = {r[W]: r for r in rows}

# Save one row: re-read the sheet, change only that word's label, category and note, write it back.
def save(r=None):
    if r is None: return
    cur = [l.split("\t") for l in SHEET.read_text(encoding="utf-8").splitlines()]
    for x in cur[1:]:
        if x[W] == r[W]:
            x += [""] * (len(head) - len(x))
            for c_ in (L, CAT, NOTE, CLA):
                if c_ is not None: x[c_] = r[c_]
        elif x[W] in by_word:
            # keep this program's copy in step with edits made elsewhere
            y = by_word[x[W]]
            for c_ in range(min(len(x), len(y))): y[c_] = x[c_]
    tmp = SHEET.with_suffix(".part")
    tmp.write_text("\n".join("\t".join(x) for x in cur) + "\n", encoding="utf-8")
    tmp.replace(SHEET)

# One key, without pressing return (falls back to whole lines when not in a terminal).
def key():
    if not sys.stdin.isatty():
        line = sys.stdin.readline()
        return "q" if line == "" else (line.rstrip("\n")[:1] or " ")
    import termios, tty
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd); return sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)

# Neighbours and examples for every word in the sheet, from the corpus (cached).
def contexts(words):
    corpus = BASE / "02-corpus"; man = corpus / "manifest.tsv"
    cache = BASE / "03-lexicon" / "_label_contexts.json"
    stamp = str(man.stat().st_mtime) if man.exists() else ""
    if cache.exists():
        c = json.loads(cache.read_text(encoding="utf-8"))
        if c.get("stamp") == stamp and c.get("v") == 2 and set(words) <= set(c["words"]): return c["words"]
    print("Reading your books once to find each word's neighbours and examples (about a minute)…", flush=True)
    want = set(words); left = collections.defaultdict(collections.Counter); right = collections.defaultdict(collections.Counter)
    total = collections.Counter(); ex = collections.defaultdict(dict); per_book = collections.defaultdict(collections.Counter)
    rows_ = [l.split("\t") for l in man.read_text(encoding="utf-8").splitlines()[1:]]
    for r in rows_:
        if r[5].startswith("duplicate") or r[6] or not (corpus / f"{r[0]}.txt").exists(): continue
        t = (corpus / f"{r[0]}.txt").read_text(encoding="utf-8").replace("\n", " ").replace("\f", " ")
        toks = [(m.group(0).lower(), m.start(), m.end()) for m in re.finditer(r"[A-Za-zÀ-ÿ]+(?:['’-][A-Za-zÀ-ÿ]+)*", t)]
        book = r[2].rsplit(".", 1)[0]
        for k, (w, a, b) in enumerate(toks):
            if w not in want: continue
            total[w] += 1
            if k > 0: left[w][toks[k-1][0]] += 1
            if k + 1 < len(toks): right[w][toks[k+1][0]] += 1
            per_book[w][book] += 1
            # Keep the 2nd use in each book where there is one (the 1st is often a contents page or index).
            if per_book[w][book] <= 2: ex[w][book] = t[max(0, a - 90):b + 90].strip()
    STOPW = set("the a an and of in to is as that this its it for on with by or from at be are was his her their".split())
    out = {}
    for w in words:
        best = ""
        for side, cnt in (("L", left[w]), ("R", right[w])):
            for nb, n in cnt.most_common(5):
                if nb in STOPW: continue
                share = n / max(total[w], 1)
                if share >= 0.15 and (not best or share > best[2]): best = (side, nb, share)
                break
        phrase = "" if not best else (f"{best[1]} {w}" if best[0] == "L" else f"{w} {best[1]}") + f"  {best[2]:.0%} of {total[w]} uses"
        # Examples from the three books that use the word most, with how many uses each.
        top = per_book[w].most_common(3)
        out[w] = {"phrase": phrase, "examples": [[f"{b}, {n} uses", ex[w][b]] for b, n in top]}
    cache.write_text(json.dumps({"stamp": stamp, "v": 2, "words": out}, ensure_ascii=False), encoding="utf-8")
    return out
CTXS = contexts([r[W] for r in rows])  # (cache format v2)

# Read a line of text (for the category), with normal typing and return.
def line(prompt):
    sys.stdout.write(prompt); sys.stdout.flush()
    return sys.stdin.readline().strip()

i = (A.start - 1) if A.start else next((k for k, r in enumerate(rows) if not r[L].strip()), len(rows))
# --revisit: visit only rows whose mark is in the list, in sheet order (marks are as they were at start).
VISIT = None
if A.revisit:
    want = {m.strip() for m in A.revisit.split(",")}
    VISIT = [k for k, r in enumerate(rows) if r[L].strip() in want]
    i = 0
if A.check and CLA is not None:
    VISIT = [k for k, r in enumerate(rows) if r[CLA].strip()]
    i = 0
marks = {"n": "n", "y": "y", "?": "?"}
width = min(os.get_terminal_size().columns if sys.stdout.isatty() else 100, 100)
while 0 <= i < (len(VISIT) if VISIT is not None else len(rows)):
    r = rows[VISIT[i] if VISIT is not None else i]
    done = sum(1 for x in rows if x[L].strip() in ("y", "n", "p"))
    if sys.stdout.isatty(): print("\033[2J\033[H", end="")
    print(((f"checking Claude's marks {i+1}/{len(VISIT)}" if A.check else f"revisiting {i+1}/{len(VISIT)}") + f"   (row {VISIT[i]+1})" if VISIT is not None else f"row {i+1}/{len(rows)}") + f"   ({done} marked so far)")
    print(f"\n   {r[W].upper()}" + (f"      [{r[L]}]" if r[L].strip() else "") + (f"   category: {r[CAT]}" if CAT is not None and r[CAT] else ""))
    info = [x for x in ((r[AUTO] and f'auto: {r[AUTO]}') if AUTO is not None else "", (r[WHY] and f'why: {r[WHY]}') if WHY is not None else "", (r[CAT] and f'group: {r[CAT]}') if CAT is not None else "", (r[ALS] and f'also: {r[ALS]}') if ALS is not None else "") if x]
    if info: print("   " + "   ".join(info))
    if CLA is not None and r[CLA].strip(): print(f"   Claude: {r[CLA]}" + (f"   ({r[NOTE]})" if NOTE is not None and r[NOTE] else ""))
    cx = CTXS.get(r[W], {})
    if cx.get("phrase"): print(f"   usually: {cx['phrase']}")
    shown = cx.get("examples") or ([["", r[CTX]]] if CTX is not None and r[CTX] else [])
    for book, e in shown[:3]:
        print("\n" + textwrap.fill(e, width - 3, initial_indent="   … ", subsequent_indent="     "))
        if book: print(f"     ({book[:width - 8]})")
    print("\n   n out   y in   p phrase only   ? unsure   c category   space skip   b back   q quit")
    k = key().lower()
    if k == "q": break
    if k == "b": i -= 1; continue
    if k == "c":
        if CAT is not None:
            new = line("\n   category (return to keep '" + r[CAT] + "'): ")
            if new: r[CAT] = new; save(r)
        continue
    if k in marks or k == "p":
        if CLA is not None: r[CLA] = ""
    if k in marks: r[L] = marks[k]; save(r)
    if k == "p":
        ph = CTXS.get(r[W], {}).get("phrase", "").split("  ")[0]
        r[L] = "p"
        if NOTE is not None and ph: r[NOTE] = f"phrase: {ph}"
        save(r)
    i += 1
print(f"\nSaved {SHEET}. {sum(1 for x in rows if x[L].strip()=='n')} marked n, {sum(1 for x in rows if x[L].strip()=='y')} marked y, {sum(1 for x in rows if x[L].strip()=='p')} marked p (phrase only).")
print("Next: python3 01-scripts/03_decompose.py")
