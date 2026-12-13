#!/usr/bin/env python3
"""Step 13: find what the books' acronyms stand for, so the training text can use the words (added 2 Dec 2026)."""
# ─────────────────────────────────────────────────────────────────────────────
# ACRONYMS
# Justin (2 Dec 2026): the sentence often says what an acronym is, as in "textual data mining (TDM)". Where a book
# spells one out, the training text uses its words instead: SPL becomes "sound pressure level", MNS "mirror neuron
# system", CMT "conceptual metaphor theory". That keeps the meaning and gives the model sound language, not letters.
#
# Found where a run of words is followed by the acronym in brackets and the words' initials spell it ("acoustic
# niche hypothesis (ANH)"); small words (of, the, and…) may sit in between, and hyphenated words count each part
# ("signal-to-noise ratio (SNR)"). The commonest spelling-out wins; a plural is made singular when the acronym is.
# A few are defined another way in the books (a glossary, "an LFO (a low-frequency oscillator)") and are added by hand
# below (BY_HAND), each with where it is defined.
#
# Writes 03-lexicon/acronyms.tsv: acronym, expansion, times (how often a book spells it out), source (books / by hand).
# Edit the expansion column by hand if you like; hand edits are kept when this runs again.
# Which acronyms are actually expanded is decided in names_review.tsv: decision "expand".
# Run:  python3 01-scripts/13_acronyms.py
# ─────────────────────────────────────────────────────────────────────────────
import re, csv, collections
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "03-lexicon" / "acronyms.tsv"
SMALL = {"of", "the", "and", "for", "in", "on", "a", "an", "to", "with", "by", "de", "&"}
BY_HAND = {
    "SNR": ("signal-to-noise ratio", "Pijanowski: “signal-to-noise ratio (SNR)”"),
    "ERP": ("event-related brain potential", "Koelsch: “event-related brain potential (ERP)”"),
    "ADI": ("acoustic diversity index", "Pijanowski, table: “Acoustic diversity ADI index”"),
    "EEG": ("electroencephalography", "Koelsch: “measured by electroencephalography (EEG)”"),
    "BGN": ("background noise", "Pijanowski, table: “Background noise BG-dB or BGN”"),
    "AR":  ("acoustic richness index", "Pijanowski: “an acoustic richness index (AR)”"),
    "NP":  ("number of spectral peaks", "Pijanowski, table: “Number of spectral peaks NP”"),
    "SFX": ("sound effects", "Ward, glossary: “effects are also referred to as SFX”"),
    "ADR": ("automated dialogue replacement", "Ward, glossary: “ADR Automated Dialogue Replacement”"),
    "LFO": ("low-frequency oscillator", "Collins: “an LFO (a low-frequency oscillator)”"),
    "NMT": ("neural metaphor theory", "the project's own field"),
    "DME": ("dialogue, music and effects", "Ward, glossary"),
}

def singular(phrase, acronym):
    if acronym.endswith("s"): return phrase
    w = phrase.split()
    last = w[-1]
    if last.endswith("ices"): last = last[:-4] + "ex"          # indices → index
    elif last.endswith("ies"): last = last[:-3] + "y"
    elif last.endswith("s") and not last.endswith("ss"): last = last[:-1]
    return " ".join(w[:-1] + [last])

found = collections.defaultdict(collections.Counter)
for p in sorted((BASE / "02-corpus").glob("*.txt")):
    t = p.read_text(encoding="utf-8"); t = re.sub(r"(\w)[-­]\s*\n\s*(\w)", r"\1\2", t); t = re.sub(r"\s+", " ", t)
    for m in re.finditer(r"\(([A-Z][A-Za-z&]{1,7})\)", t):
        ac = m.group(1); need = [c.lower() for c in ac if c.isupper()]
        if len(need) < 2: continue
        words = re.findall(r"[A-Za-zÀ-ÿ][\w’'-]*", t[max(0, m.start() - 160): m.start()])
        got, i = [], len(words) - 1
        while need and i >= 0:
            w = words[i]
            if w.lower() in SMALL and got: got.insert(0, w); i -= 1; continue
            ini = [x[0].lower() for x in w.split("-") if x and x.lower() not in SMALL]
            if ini and ini == need[-len(ini):]: need = need[:-len(ini)]; got.insert(0, w); i -= 1
            elif w[0].lower() == need[-1]: need.pop(); got.insert(0, w); i -= 1
            else: break
        if not need and got and got[0].lower() not in SMALL:
            found[ac][singular(" ".join(got).lower(), ac)] += 1

old = {}
if OUT.exists():
    old = {r["acronym"]: r for r in csv.DictReader(open(OUT, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)}
rows = {}
for ac, c in found.items():
    e, n = c.most_common(1)[0]
    rows[ac] = [ac, e, str(n), "books"]
for ac, (e, where) in BY_HAND.items():
    if ac not in rows: rows[ac] = [ac, e, "", "by hand: " + where]
for ac, r in old.items():              # your own edits win
    if r.get("source", "").startswith("edited") or (ac in rows and r["expansion"] != rows[ac][1] and r.get("source") == "edited"):
        rows[ac] = [ac, r["expansion"], r.get("times", ""), r["source"]]
with open(OUT, "w", encoding="utf-8") as f:
    f.write("acronym\texpansion\ttimes\tsource\n")
    for ac in sorted(rows): f.write("\t".join(rows[ac]) + "\n")
print(f"{len(rows)} acronyms with their words ({sum(1 for r in rows.values() if r[3] == 'books')} spelled out in the books, "
      f"{sum(1 for r in rows.values() if r[3] != 'books')} added by hand) → {OUT.relative_to(BASE)}")
