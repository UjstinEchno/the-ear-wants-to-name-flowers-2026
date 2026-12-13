#!/usr/bin/env python3
"""Surnames on their own (3 Dec 2026). The names sheet has "Michel Chion", but the books mostly write "Chion"
(166 times in the training text before this fix). This lists the last word of every full name the sheet swaps
(<person> or <character>) as a surname to swap too: 03-lexicon/surnames.tsv (surname, kind, uses, capitalised, decision).
Only the capitalised form is swapped ("Mead" yes, "mead" no), and only surnames the books capitalise at least half the
time mid-sentence, so Man, Hand, Tone, Low or Park (last words of some full names) stay words. Edit the decision
column (replace / keep) by hand; a rebuild keeps your decisions. Found by checking nearest neighbours: in the first
LSA model, "echo" sat next to "pinchevski" and "amit".
Run after step 14 and 15 (it reads capitals.tsv and burstiness.tsv), then rerun step 14."""
import csv
from pathlib import Path
LEX = Path(__file__).resolve().parent.parent / "03-lexicon"
rd = lambda n, q=csv.QUOTE_NONE: list(csv.DictReader(open(LEX / n, encoding="utf-8"), delimiter="\t", quoting=q))
KEEP = {"American", "Basso", "Macho"}                 # a people's adjective, a voice (basso continuo), a word

N = rd("names_review.tsv")
inSheet = {r["name"] for r in N}
old = {r["surname"]: r["decision"] for r in rd("surnames.tsv")} if (LEX / "surnames.tsv").exists() else {}
C = {r["word"]: r for r in rd("capitals.tsv", csv.QUOTE_MINIMAL)}
B = {r["word"]: int(r["uses"]) for r in rd("burstiness.tsv", csv.QUOTE_MINIMAL)}
rows = {}
for r in N:
    if r["decision"] != "replace" or r["kind"] not in ("<person>", "<character>") or " " not in r["name"]: continue
    s = r["name"].split()[-1].rstrip("’'s") if r["name"].endswith(("’s", "'s")) else r["name"].split()[-1]
    if not s[:1].isupper() or len(s) < 3 or s in inSheet or s in rows: continue
    w = s.lower().replace("’", "'"); c = C.get(w)
    u = B.get(w, 0); cap = int(c["capitalised"]) / int(c["uses"]) if c and int(c["uses"]) else 0
    if not u or cap < 0.5: continue
    rows[s] = (r["kind"], u, cap, old.get(s, "keep" if s in KEEP else "replace"))
with open(LEX / "surnames.tsv", "w", encoding="utf-8") as f:
    f.write("surname\tkind\tuses\tcapitalised\tdecision\n")
    for s, (k, u, cap, d) in sorted(rows.items(), key=lambda x: -x[1][1]): f.write(f"{s}\t{k}\t{u}\t{cap:.2f}\t{d}\n")
rep = [s for s, v in rows.items() if v[3] == "replace"]
print(f"{len(rows)} surnames ({len(rep)} replace, {sum(rows[s][1] for s in rep):,} uses): " +
      ", ".join(sorted(rep, key=lambda s: -rows[s][1])[:20]))
