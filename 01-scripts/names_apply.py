#!/usr/bin/env python3
"""Swap names and cited journal titles for placeholders, for the training text (step 4). Added 2 Dec 2026."""
# ─────────────────────────────────────────────────────────────────────────────
# APPLYING THE NAME SHEETS
# Reads the two review sheets and swaps, in one pass, longest first, matching capitalisation exactly:
#   03-lexicon/names_review.tsv     replace rows → <person>, <character> (names that live in the novels), <place>
#                                    (places, buildings, venues), <org> (organisations) or <event> (events and eras)
#   03-lexicon/names_review.tsv     expand rows  → the acronym's own words, from 03-lexicon/acronyms.tsv ("SPL" → "sound pressure level")
#   03-lexicon/journals_review.tsv  cited rows   → <journal>, only before a volume number or date
#                                    replace rows → <journal> everywhere
# Rows marked keep or check are left as words.
# Three rules on top (agreed 2 Dec 2026):
#   sound terms     a name followed by a sound term stays, because there it's a concept, not a person:
#                   Doppler effect, Helmholtz resonator, Fourier transform, Shepard tone, Haas effect
#   possessives     "Deleuze's" becomes <person>, not "<person>'s", so the model doesn't learn a separate word
#   honorifics      Mr, Mrs, Miss, Ms, Dr, Professor, Sir, Lord, Lady, Saint, St directly before a swapped name are
#                   dropped with it ("Mr Valley" → <character>). Elsewhere "miss" and "lord" stay words.
# Run on its own to try it on a few sentences:  python3 01-scripts/names_apply.py
# ─────────────────────────────────────────────────────────────────────────────
import re, csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LEX = BASE / "03-lexicon"
SOUND_TERMS = (r"effects?|shifts?|resonators?|transforms?|analysis|series|tones?|tunings?|curves?|formulas?|equations?|"
               r"scales?|commas?|temperaments?|tubes?|organs?|pipes?|harps?|horns?|scattering|masking|units?|waves?|"
               r"filters?|noise|cycles?|intervals?|ratios?|laws?|principles?")
HONORIFIC = r"(?:(?:Mr|Mrs|Ms|Dr|St)\.?|Miss|Professor|Prof\.|Sir|Lord|Lady|Saint|Madame|Mme\.?|Monsieur|M\.)\s+"
NUM = r"(?!(?:18|19|20)\d\d\b)\d{1,4}"
MON = (r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan\.|Feb\.|Mar\.|"
       r"Apr\.|Aug\.|Sept?\.|Oct\.|Nov\.|Dec\.|Winter|Spring|Summer|Fall|Autumn)")
CITED = (r"(?=,?\s*(?:vol\.\s*)?" + NUM + r"(?:\s*[.:/]\s*\d|\s*,\s*no\.|\s*\(\s*(?:\d|" + MON + r"))|,\s*" + MON +
         r"\s+\d{4}|,\s*\d{4}\s*,\s*(?:vol|pp?)\.)")

def _rows(path):
    if not path.exists(): return []
    return list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))

def load():
    names = {r["name"]: r["kind"] for r in _rows(LEX / "names_review.tsv") if r["decision"] == "replace"}
    # surnames written alone ("Chion" for "Michel Chion"), from 11b_surnames.py (since 3 Dec 2026)
    for r in _rows(LEX / "surnames.tsv"):
        if r["decision"] == "replace": names.setdefault(r["surname"], r["kind"])
    # second pass (11c_names_second_pass.py, since 3 Dec 2026): rare names the tagger missed; "remove" = a stray title
    for r in _rows(LEX / "names_second_pass.tsv"):
        if r["decision"] in ("replace", "remove"):
            for f in r["forms"].split():
                names.setdefault(f, r["kind"] if r["decision"] == "replace" else "")
    # decision "expand": an acronym the books spell out becomes its words (SPL → sound pressure level), from acronyms.tsv
    words = {r["acronym"]: r["expansion"] for r in _rows(LEX / "acronyms.tsv")}
    expand = {r["name"]: words[r["name"]] for r in _rows(LEX / "names_review.tsv") if r["decision"] == "expand" and r["name"] in words}
    jall = {r["journal"] for r in _rows(LEX / "journals_review.tsv") if r["decision"] == "replace"}
    jcited = {r["journal"] for r in _rows(LEX / "journals_review.tsv") if r["decision"] == "cited"}
    return names, jall, jcited, expand

def _alt(items):
    return "|".join(re.escape(x) for x in sorted(items, key=len, reverse=True))

class Swapper:
    def __init__(self):
        self.names, self.jall, self.jcited, self.expand = load()
        B, E = r"(?<![\w’'-])", r"(?![\w-])"
        parts = []
        if self.jcited: parts.append(r"(?P<jc>" + B + "(?:" + _alt(self.jcited) + ")" + E + CITED + ")")
        if self.jall:   parts.append(r"(?P<ja>" + B + "(?:" + _alt(self.jall) + ")" + E + ")")
        if self.expand:
            parts.append(r"(?P<x>" + B + "(?P<acr>" + _alt(self.expand) + r")(?P<pl>s)?" + E + ")")
        if self.names:
            parts.append(r"(?P<n>" + B + "(?:" + HONORIFIC + ")?(?P<name>" + _alt(self.names) + r")(?:[’']s)?" + E +
                         r"(?!\s+(?:" + SOUND_TERMS + r")\b))")
        self.pat = re.compile("|".join(parts)) if parts else None

    def __call__(self, t):
        """Returns (new_text, counts)."""
        counts = {"<person>": 0, "<character>": 0, "<place>": 0, "<org>": 0, "<event>": 0, "<journal>": 0}
        if not self.pat: return t, counts
        # "sound pressure level (SPL)": the bracket only defines the acronym, so it goes rather than repeat the words
        if self.expand:
            t = re.sub(r"\s*\(\s*(?:" + _alt(self.expand) + r")s?\s*\)", "", t)
        def f(m):
            if "x" in self.pat.groupindex and m.group("x"):
                counts["expanded"] = counts.get("expanded", 0) + 1
                w = self.expand[m.group("acr")]
                return w + ("s" if m.group("pl") else "")
            if m.group("n") if "n" in self.pat.groupindex else None:
                k = self.names[m.group("name")]
            else:
                k = "<journal>"
            counts[k or "removed: titles"] = counts.get(k or "removed: titles", 0) + 1
            return k
        return self.pat.sub(f, t), counts

if __name__ == "__main__":
    s = Swapper()
    print(f"{len(s.names):,} names, {len(s.jall) + len(s.jcited):,} journal titles loaded")
    for x in ["Deleuze's concept of the fold, after Mr Valley left with Gerda.",
              "the Doppler effect and a Helmholtz resonator, as Helmholtz himself wrote",
              "Orpheus sings; the Kaluli listen; a Cartesian ear; the Theremin wails",
              "Hyde, “Roots of Form,” Journal of Music Theory 24 (1980): 16–19.",
              "the rise of sound studies; see Sound Studies 5, no. 2 (2019); organised sound",
              "John Cage’s 4′33″ in New York; Wolf heard a wolf howl",
              "a sound pressure level (SPL) meter; CMT and the MNS, recorded at NBC in NJ (SKS 2:20)"]:
        print("  ", x, "\n → ", s(x)[0])
