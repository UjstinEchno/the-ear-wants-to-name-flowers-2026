#!/usr/bin/env python3
"""Step 4 of the embeddings plan: build the training text the five models learn from.
Writes 10-training-text/books/<book>.txt (one sentence per line: sentence id, tab, words),
10-training-text/_index.tsv (one row per book: field, genre, counts) and 03-lexicon/capitals.tsv."""
# ─────────────────────────────────────────────────────────────────────────────
# TRAINING TEXT (2 Dec 2026)
# Every sentence of every book, in this order:
#   1. clean        re-join words split across lines ("rever-\nberation"), unwrap lines, drop soft hyphens
#   2. split        into sentences, the same way as steps 6 and 8 (textsplit.py), so sentence ids match
#   3. drop junk    OCR debris, reference-list lines (checked on the sentence as written)
#   3b. citations   (since 4 Dec 2026) your hand list first: 99-items-to-remove/00-corrections-running-list-*.tsv
#                   (remove, or edit to new_text; rows marked "suggested" wait for you); then citations.py's strict rules
#                   (bibliography, index, contents, captions, titles on their own), except lines you marked "k" in
#                   99-items-to-remove/01-citations-review-*.tsv; lines you marked "r" there go too.
#   4. swap         names, places, characters, organisations, events, cited journals, book abbreviations
#                   (names_apply.py: 03-lexicon/names_review.tsv, journals_review.tsv); acronyms → their words
#   5. remove       publisher words and cross-references (publishers.py), stray initials (initials.py)
#   6. numbers      → <num>, digits and spelled out (numwords.py)
#   7. count        capitals before they're lost: each word's capitalised uses mid-sentence, and in ALL CAPS
#   8. words        web and e-mail addresses removed; lowercase; keep hyphens and apostrophes inside words (low-key, tam-tam, listener's);
#                   all other punctuation goes; the placeholders (<person>, <num>…) stay whole
#   9. spelling     British → American (03-lexicon/spellings.tsv): colour → color, centre → center, analyse → analyze
# A sentence with fewer than 2 words left is dropped (nothing to learn from as a neighbour).
#
# Run:  python3 01-scripts/14_training_text.py            (skips books already done)
#       python3 01-scripts/14_training_text.py --force    (redo every book; normally not needed: a book is
#                                                          redone by itself when its text, these scripts or the sheets change)
#       python3 01-scripts/14_training_text.py --limit 10 (at most 10 books this run: for short time limits)
# ─────────────────────────────────────────────────────────────────────────────
import re, sys, csv, json, time, argparse, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from textsplit import clean, sentences, junk, sid
from names_apply import Swapper
import publishers, initials, numwords, spellings, citations

BASE = Path(__file__).resolve().parent.parent
CORPUS, LEX = BASE / "02-corpus", BASE / "03-lexicon"
OUT = BASE / "10-training-text"; BOOKS, CAPS = OUT / "books", OUT / "_caps"
for d in (OUT, BOOKS, CAPS): d.mkdir(exist_ok=True)

ap = argparse.ArgumentParser()
ap.add_argument("--force", action="store_true")
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--min-words", type=int, default=2)
A = ap.parse_args()

# Hand corrections and the citation review (step 3b).
REV = BASE / "99-items-to-remove"
REMOVE, EDIT, KEEP = set(), {}, set()
for q in sorted(REV.glob("00-corrections-running-list-*.tsv")):
    for r in csv.DictReader(open(q, encoding="utf-8"), delimiter="\t"):
        if r.get("status", "").strip().lower() in ("suggested", "no", "skip"): continue
        if r["action"] == "remove": REMOVE.add(r["sentence_id"])
        elif r["action"] == "edit" and r.get("new_text", "").strip(): EDIT[r["sentence_id"]] = r["new_text"].strip()
for q in sorted(REV.glob("01-citations-review-*.tsv")):
    for r in csv.DictReader(open(q, encoding="utf-8"), delimiter="\t"):
        d = r["decision"].strip().lower()
        if d.startswith("r"): REMOVE.add(r["sentence_id"])
        elif d.startswith("k"): KEEP.add(r["sentence_id"])
GENRE = {r["id"]: r["genre"] for r in csv.DictReader(open(CORPUS / "fields.tsv", encoding="utf-8"), delimiter="\t")}

# Junk kinds dropped. "capitals" (headings, shouting) is kept: capitals are counted, and BANG is a word.
DROP = {"spaced letters", "few letters", "reference"}
TAG = r"<(?:person|character|place|org|event|journal|ref|num|format)>"
# A word: letters or digits, with hyphens or apostrophes only inside it; or a placeholder.
WORD = re.compile(TAG + r"|[^\W_]+(?:['-][^\W_]+)*")

# Web addresses and e-mail addresses go before the words are taken ("https www microphenomenology com").
URL = re.compile(r"(?:https?://|www\.)\S+|\S+@\S+\.\w+|\b\S+\.(?:com|org|net|edu)(?:/\S*)?\b")
# Latin abbreviations that would leave stray letters ("e.g." → "e g", and "i.e." → a false "i").
CYRILLIC = re.compile(r"[\u0400-\u04FF]")   # a few lines of a Russian song (Daughtry): left out of the training text
ABBR = re.compile(r"(?<![\w.])(?:e\.\s?g|i\.\s?e|viz|cf|ca)\.", re.I)
swap = Swapper()
# British spellings → American, so colour and color are one word (03-lexicon/spellings.tsv; since 3 Dec 2026).
SPELL = spellings.load()

def one_book(path):
    bid = path.stem; fiction = GENRE.get(bid, "").lower() == "fiction"
    raw = path.read_text(encoding="utf-8").replace("­", "")      # soft hyphens
    t = clean(raw)
    n = collections.Counter(); caps = collections.defaultdict(lambda: [0, 0, 0])   # uses, Capitalised, ALL CAPS
    lines = []
    for s in sentences(t):
        ws = s.split()
        if not ws: continue
        j = junk(s, ws)
        if j in DROP: n["dropped: " + j] += 1; continue
        si = sid(bid, s)                                 # the id stays the sentence's own, even after an edit
        if si in REMOVE: n["dropped: by hand"] += 1; continue
        if si in EDIT: s = EDIT[si]; n["edited by hand"] += 1
        elif si not in KEEP and citations.strict(s, fiction): n["dropped: citation"] += 1; continue
        x, c = swap(s); n.update(c)
        x, c = publishers.strip(x); n.update({"removed: " + k: v for k, v in c.items()})
        x, k = initials.strip(x); n["removed: initials"] += k
        x, k = numwords.swap(x); n["<num>"] += k
        x = ABBR.sub(" ", x); x = URL.sub(" ", x); x = x.replace("’", "'").replace("‘", "'")
        toks = WORD.findall(x)
        for i, w in enumerate(toks):
            if w.startswith("<"): continue
            lw = w.lower(); caps[lw][0] += 1
            if i > 0 and w[:1].isupper() and not w.isupper(): caps[lw][1] += 1
            if len(w) > 1 and w.isupper() and w.isalpha(): caps[lw][2] += 1
        toks = [w if w.startswith("<") else w.lower() for w in toks if not CYRILLIC.search(w)]
        for i, w in enumerate(toks):
            if w in SPELL: toks[i] = SPELL[w]; n["respelled"] += 1
        if len(toks) < A.min_words: n["dropped: too short"] += 1; continue
        lines.append(si + "\t" + " ".join(toks)); n["sentences"] += 1; n["tokens"] += len(toks)
    (BOOKS / f"{bid}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (CAPS / f"{bid}.json").write_text(json.dumps({"stamp": STAMP, "counts": n, "caps": caps}), encoding="utf-8")
    return n

todo = sorted(p for p in CORPUS.glob("*.txt"))
done_now = 0; t0 = time.time()
# A book is up to date if it was done after its text last changed, with the same scripts and sheets as now.
import hashlib
HERE = Path(__file__).parent
STAMP = hashlib.sha1(b"".join(f.read_bytes() for f in [Path(__file__)] +
        [HERE / n for n in ("textsplit.py", "names_apply.py", "publishers.py", "initials.py", "numwords.py", "spellings.py", "citations.py")] +
        sorted(REV.glob("00-corrections-running-list-*.tsv")) + sorted(REV.glob("01-citations-review-*.tsv")) +
        [LEX / n for n in ("names_review.tsv", "journals_review.tsv", "acronyms.tsv", "spellings.tsv", "surnames.tsv", "names_second_pass.tsv")])).hexdigest()[:12]
def fresh(p):
    c = CAPS / f"{p.stem}.json"
    if not c.exists() or c.stat().st_mtime < p.stat().st_mtime: return False
    try: return json.loads(c.read_text(encoding="utf-8")).get("stamp") == STAMP
    except Exception: return False
for p in todo:
    if not A.force and fresh(p): continue
    if A.limit and done_now >= A.limit: break
    n = one_book(p); done_now += 1
    print(f"  {p.stem[:50]:<50} {n['sentences']:>7,} sentences {n['tokens']:>9,} words  ({time.time() - t0:.0f}s)", flush=True)

left = [p for p in todo if not fresh(p)]
if left:
    print(f"{done_now} books done this run, {len(left)} still to do: run again."); sys.exit(0)

# All books done: the index and the capitals table.
fields = {r["id"]: r for r in csv.DictReader(open(CORPUS / "fields.tsv", encoding="utf-8"), delimiter="\t")}
tot = collections.Counter(); caps = collections.defaultdict(lambda: [0, 0, 0]); keys = set()
rows = []
for p in todo:
    d = json.loads((CAPS / f"{p.stem}.json").read_text(encoding="utf-8"))
    tot.update(d["counts"]); keys |= set(d["counts"])
    for w, v in d["caps"].items():
        for i in range(3): caps[w][i] += v[i]
    f = fields.get(p.stem, {})
    rows.append((p.stem, f.get("genre", ""), f.get("field", ""), f.get("field_2", ""), d["counts"]))
keys = ["sentences", "tokens"] + sorted(k for k in keys if k not in ("sentences", "tokens"))
with open(OUT / "_index.tsv", "w", encoding="utf-8") as f:
    f.write("book\tgenre\tfield\tfield_2\t" + "\t".join(keys) + "\n")
    for b, g, f1, f2, c in rows: f.write(f"{b}\t{g}\t{f1}\t{f2}\t" + "\t".join(str(c.get(k, 0)) for k in keys) + "\n")
with open(LEX / "capitals.tsv", "w", encoding="utf-8") as f:
    f.write("word\tuses\tcapitalised\tall_caps\tcapitalised_share\tall_caps_share\n")
    for w, (u, c, a) in sorted(caps.items(), key=lambda x: -x[1][0]):
        f.write(f"{w}\t{u}\t{c}\t{a}\t{c / u:.3f}\t{a / u:.3f}\n")
print(f"{len(todo)} books: {tot['sentences']:,} sentences, {tot['tokens']:,} words")
for k in keys[2:]: print(f"   {k}: {tot[k]:,}")

from archive import record_run
record_run("14_training_text", params={"order": "clean, split, drop junk, hand corrections and citations, swap names, publishers, initials, numbers, capitals, lowercase",
           "drop_junk": sorted(DROP), "min_words": A.min_words},
           inputs=[CORPUS / "fields.tsv", LEX / "names_review.tsv", LEX / "journals_review.tsv", LEX / "acronyms.tsv"] + todo,
           outputs=[OUT / "_index.tsv", LEX / "capitals.tsv"],
           stats={k: tot[k] for k in keys})
