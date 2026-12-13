#!/usr/bin/env python3
"""Publisher words: remove "University of Chicago Press", "trans.", "pp." from the training text (step 4). Decided 2 Dec 2026."""
# ─────────────────────────────────────────────────────────────────────────────
# PUBLISHER WORDS (added 2 Dec 2026, at Justin's request: "We do not need those")
# Bibliographies and notes repeat the machinery of publishing: imprints ("Duke University Press", "Zone Books",
# "Routledge, Chapman and Hall, Inc."), and abbreviations (ed., eds., trans., pp., vol., no. 3, ibid., et al.).
# Left in, words like "press", "university" and "books" sit next to the article titles in every reference.
#
# Removed, only where they are bibliography:
#   imprints        a run of capitalised words ending in Press, Publishers, Publishing, Books, Verlag, Editions,
#                   Éditions, Inc., Ltd., Co. ("University of Chicago Press", "MIT Press", "Penguin Books")
#   abbreviations   ed. eds. trans. tr. comp. repr. rev. ibid. id. cf. et al. n.d. op. cit. passim,
#                   and pp. p. vol. vols. no. nos. ch. chap. fig. when a number follows ("no. 3", "pp. 44–49")
#   by-lines        "Translated by", "Edited by", "Introduction by", "Foreword by" (capitalised, as in references)
#   cross-references  "Chapter 3", "see chapter two", "Part IV", "Figure 10.4", "Table 3" (added 2 Dec 2026)
# Kept: the same words as ordinary language. "the press", "a university", "books", "press the key", "he said no.",
# "translated by ear" (lowercase).
# Step 4 calls strip(text) after names and journals are swapped and before lowercasing.
#
# Run on its own to see what it would remove:  python3 01-scripts/publishers.py
# ─────────────────────────────────────────────────────────────────────────────
import re

W = r"(?:[A-Z][\w’'&.-]*)"
CON = r"(?:of|the|and|for|&|de|du|des|la|le|für|und|der)"
IMPRINT = re.compile(r"(?<![\w’'-])((?:" + W + r"(?:,?\s+(?:" + CON + r"\s+)*))*" +
                     r"(?:Press|Publishers|Publishing|Books|Verlag|Editions|Éditions|Inc\.|Ltd\.|Co\.))(?![\w’'-])")
ABBR = re.compile(r"(?<![\w’'.-])(?:[Ee]ds?\.|[Tt]rans\.|[Tt]r\.|[Cc]omp\.|[Rr]epr\.|[Rr]ev\.|[Ii]bid\.?|[Ii]d\.|[Cc]f\.|"
                  r"et al\.?|n\.d\.|op\. cit\.|passim)(?![\w’'-])")
NUMBERED = re.compile(r"(?<![\w’'.-])(?:pp?|vols?|nos?|ch|chap|figs?)\.\s*(?=[\dIVXLC])")
# Cross-references (added 2 Dec 2026): a book pointing at its own parts. "Chapter 3", "see chapter two", "Part IV",
# "Section 2.1", "Figure 10.4", "Table 3", "Plate 7". Only with a number, a Roman numeral or a number word after it,
# so "the last chapter" and "a figure of speech" stay.
NUMWORD = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)"
XREF = re.compile(r"(?:\(?\s*(?:[Ss]ee|[Cc]f\.?)\s+)?(?<![\w’'-])(?:[Cc]hapters?|[Ss]ections?|[Pp]arts?|[Ff]igures?|[Tt]ables?|[Pp]lates?|[Ee]xamples?|[Aa]ppendix|[Aa]ppendices)"
                  r"\s+(?:\d+(?:[.:]\d+)*[a-z]?|[IVXLC]+\b|[A-Z]\b|" + "(?i:" + NUMWORD + r")\b)"
                  r"(?:\s*(?:and|&|,|–|-|to)\s*(?:\d+(?:[.:]\d+)*|[IVXLC]+\b))*\)?")
BYLINE = re.compile(r"\b(?:Translated|Edited|Introduction|Foreword|Afterword|Preface|Selected|Compiled) by\b")

def strip(t):
    """Remove publisher words from a text; returns (new_text, counts)."""
    counts = {}
    def sub(name, pat, t, keep=None):
        n = 0
        def f(m):
            nonlocal n
            if keep and keep(m): return m.group(0)
            n += 1; return " "
        t = pat.sub(f, t); counts[name] = n; return t
    # An imprint needs at least two words ("MIT Press"), so "Press the key" at a sentence start stays.
    t = sub("imprints", IMPRINT, t, keep=lambda m: len(m.group(1).split()) < 2)
    t = sub("abbreviations", ABBR, t)
    t = sub("numbered", NUMBERED, t)
    t = sub("by-lines", BYLINE, t)
    t = sub("cross-references", XREF, t)
    return re.sub(r"  +", " ", t), counts

if __name__ == "__main__":
    import collections, random
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent
    tot = collections.Counter(); per = collections.Counter(); imp = collections.Counter()
    for p in sorted((base / "02-corpus").glob("*.txt")):
        t = re.sub(r"\s+", " ", p.read_text(encoding="utf-8"))
        _, c = strip(t); tot.update(c); per[p.stem] = sum(c.values())
        imp.update(m.group(1) for m in IMPRINT.finditer(t) if len(m.group(1).split()) >= 2)
    print(f"{sum(tot.values()):,} would be removed: " + ", ".join(f"{n:,} {k}" for k, n in tot.most_common()))
    print("most in: " + ", ".join(f"{b.split('-', 1)[1][:28]} {n}" for b, n in per.most_common(4)))
    print("commonest imprints: " + "; ".join(f"{k} {n}" for k, n in imp.most_common(25)))
