#!/usr/bin/env python3
"""Stray initials: remove "R." in "R. Murray Schafer", for the training text (step 4). Decided 2 Dec 2026."""
# ─────────────────────────────────────────────────────────────────────────────
# INITIALS (added 2 Dec 2026, at Justin's request)
# References are full of initials ("R. W. Flint", "M. C. Escher", "Offenhauser, W. H. and J. J. Israel"): about
# 13,000 in the corpus, most in the reference-heavy books (Pijanowski, Geertz, Thompson, Ingold). After
# lowercasing they become one-letter "words" (r, w, j) that sit next to everything and mean nothing.
#
# The rule: a lone capital letter with a full stop, followed by another capitalised word or initial, is removed.
# Never removed:
#   I          the pronoun ("Neville and I." in Woolf) and the Roman numeral ("World War I.", "Volume I.")
#   after a word that makes the letter mean something: a note or key (middle C., key of A., B flat),
#              a numbered thing (Part A., Appendix B., Plan B., Type A., Group C., Track A., Side B.)
# Step 4 (the training text) calls strip(text) after names and journals are swapped and before lowercasing.
#
# Run on its own to see what it would remove:  python3 01-scripts/initials.py
# ─────────────────────────────────────────────────────────────────────────────
import re

KEEP_AFTER = (r"key|keys|middle|note|notes|flat|sharp|major|minor|string|plan|type|vitamin|part|appendix|figure|fig|"
              r"war|volume|vol|act|group|exhibit|model|class|side|track|section|chapter|letter|point|channel|level|grade|"
              r"scale|row|column|series|option|case|zone|area|room|hall|building|stage|phase|step")

def _ok(m, t):
    before = [w.strip("(,;:") for w in t[max(0, m.start() - 30): m.start()].lower().split()]
    if before and re.fullmatch(KEEP_AFTER, before[-1]): return False
    # "key of A.", "string of E."
    if len(before) > 1 and before[-1] == "of" and re.fullmatch(r"keys?|string|scale|chord", before[-2]): return False
    return True

# Not after a letter or a lowercase abbreviation ("e.g."), but yes inside a run of initials ("J.R.", "U.S.").
PAT = re.compile(r"(?<![\w’'-])(?<![a-z]\.)([A-HJ-Z])\.(?=\s*[A-Z])")

def strip(t):
    """Remove stray initials from a text; returns (new_text, count)."""
    out, last, n = [], 0, 0
    for m in PAT.finditer(t):
        if not _ok(m, t): continue
        out.append(t[last:m.start()]); last = m.end(); n += 1
        # swallow one following space, so "R. Murray" becomes "Murray", not " Murray"
        if t[last:last + 1] == " ": last += 1
    out.append(t[last:])
    return "".join(out), n

if __name__ == "__main__":
    import collections, random
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent
    total = collections.Counter(); kept = []
    for p in sorted((base / "02-corpus").glob("*.txt")):
        t = re.sub(r"\s+", " ", p.read_text(encoding="utf-8"))
        _, n = strip(t); total[p.stem] = n
        kept += [t[max(0, m.start() - 30): m.end() + 20] for m in PAT.finditer(t) if not _ok(m, t)]
    print(f"{sum(total.values()):,} initials would be removed; most in: " +
          ", ".join(f"{b.split('-', 1)[1][:28]} {n}" for b, n in total.most_common(4)))
    print(f"{len(kept)} kept because of the word before (a sample):")
    random.seed(2)
    for e in random.sample(kept, min(12, len(kept))): print("   …" + e + "…")
