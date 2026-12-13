#!/usr/bin/env python3
"""Step 5 of the embeddings plan: burstiness. For every word in the training text: how often it is used,
in how many books, which book uses it most (its home book) and that book's share of its uses.
Writes 03-lexicon/burstiness.tsv."""
# ─────────────────────────────────────────────────────────────────────────────
# BURSTINESS (3 Dec 2026)
# A bursty word is common inside one book and rare everywhere else (Antoniak & Mimno 2018, p. 111).
# Sampling sentences for training keeps such words from vanishing from whole samples, but their positions
# still mostly reflect one author's usage. That is true and printable ("acoulogy: Chion, 100%"), so every
# word carries its home book and share from here on.
# Bursty here = used 20 times or more, with 90% or more of the uses in one book.
# Hints for sorting the bursty words (doc 04 has three groups: extraction damage, names, terms of art):
#   capitalised   share of uses written with a capital mid-sentence (03-lexicon/capitals.tsv): a name that slipped through?
#   pool          y if the word is in the remix pool (03-lexicon/labels.tsv), with its group: likely a term of art
# Run:  python3 01-scripts/15_burstiness.py
# ─────────────────────────────────────────────────────────────────────────────
import csv, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
BASE = Path(__file__).resolve().parent.parent
BOOKS, LEX, CORPUS = BASE / "10-training-text" / "books", BASE / "03-lexicon", BASE / "02-corpus"
MIN_USES, SHARE = 20, 0.9

per = collections.defaultdict(collections.Counter)      # word → book → uses
books = sorted(BOOKS.glob("*.txt"))
for p in books:
    c = per                                            # local name
    for line in p.read_text(encoding="utf-8").splitlines():
        for w in line.split("\t", 1)[-1].split():
            c[w][p.stem] += 1

fields = {r["id"]: r for r in csv.DictReader(open(CORPUS / "fields.tsv", encoding="utf-8"), delimiter="\t")}
caps = {r["word"]: float(r["capitalised_share"]) for r in csv.DictReader(open(LEX / "capitals.tsv", encoding="utf-8"), delimiter="\t")}
pool = {}
for r in csv.DictReader(open(LEX / "labels.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
    l, cl = r["label(y/n/?)"].strip(), r["claude"].strip()
    inn = (l == "y") if l else (cl.startswith("y") if cl else r["auto"] == "in")
    if inn: pool[r["word"]] = r["category"]

rows = []
for w, c in per.items():
    uses = sum(c.values()); home, n = c.most_common(1)[0]
    rows.append((w, uses, len(c), home, n / uses))
rows.sort(key=lambda r: -r[1])
with open(LEX / "burstiness.tsv", "w", encoding="utf-8") as f:
    f.write("word\tuses\tbooks\thome_book\thome_share\tbursty\thome_genre\thome_field\tcapitalised\tpool\n")
    for w, u, b, h, s in rows:
        fl = fields.get(h, {})
        f.write(f"{w}\t{u}\t{b}\t{h}\t{s:.3f}\t{'y' if u >= MIN_USES and s >= SHARE else ''}\t{fl.get('genre', '')}\t"
                f"{fl.get('field', '')}\t{caps.get(w, 0):.2f}\t{('y: ' + pool[w]) if w in pool else ''}\n")

big = [r for r in rows if r[1] >= MIN_USES]
burst = [r for r in big if r[4] >= SHARE]
print(f"{len(rows):,} different words in {len(books)} books; {len(big):,} used {MIN_USES}+ times; "
      f"{len(burst):,} of those bursty ({SHARE:.0%}+ in one book)")
short = lambda h: h.split("-", 1)[1][:22] if "-" in h else h[:22]
names = [r for r in burst if caps.get(r[0], 0) >= 0.5 and not r[0].startswith("<")]
terms = [r for r in burst if r[0] in pool]
rest = [r for r in burst if r not in names and r not in terms and not r[0].startswith("<")]
for title, grp in (("looks like a name (capitalised half the time or more)", names),
                   ("in the remix pool (terms of art?)", terms), ("the rest", rest)):
    print(f"\n{title}: {len(grp)}")
    print("   " + ", ".join(f"{w} {u} ({short(h)} {s:.0%})" for w, u, b, h, s in grp[:25]))
by_home = collections.Counter(r[3] for r in burst)
print("\nbooks owning the most bursty words: " + ", ".join(f"{short(h)} {n}" for h, n in by_home.most_common(8)))

from archive import record_run
record_run("15_burstiness", params={"min_uses": MIN_USES, "share": SHARE},
           inputs=books + [LEX / "capitals.tsv", LEX / "labels.tsv", CORPUS / "fields.tsv"],
           outputs=[LEX / "burstiness.tsv"],
           stats={"words": len(rows), "words_20plus": len(big), "bursty": len(burst),
                  "bursty_names": len(names), "bursty_in_pool": len(terms), "bursty_rest": len(rest)})
