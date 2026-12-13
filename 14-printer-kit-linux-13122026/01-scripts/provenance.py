"""Look up where words come from: which texts, how often, and the evidence that made them sound words."""
# ─────────────────────────────────────────────────────────────────────────────
# PROVENANCE LOOK-UPS, used by trace.py and by the printing log.
# ─────────────────────────────────────────────────────────────────────────────
#
# Text patterns.
import re
# lru_cache: remember a function's answer so a file is read only once per run.
from functools import lru_cache
# A convenient way to work with file paths.
from pathlib import Path

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where the word lists and the texts live.
LEX, CORPUS = BASE / "03-lexicon", BASE / "02-corpus"

# Make a readable short title from a book's file name.
def short_title(filename):
    # Drop the .pdf / .epub ending.
    t = re.sub(r"\.(pdf|epub)$", "", filename, flags=re.I)
    # Cut at ' -- ', '[' or '{' (where archive file names add authors, ISBNs and hashes).
    t = re.split(r" -- |\[|\{", t)[0] or t
    # Drop leading numbers like '09-', and turn _ and + into spaces.
    t = re.sub(r"^\d+[-_.]+", "", t).replace("_", " ").replace("+", " ")
    # A hyphen between a lowercase and a capital letter becomes a space (Sound-Theory → Sound Theory).
    t = re.sub(r"(?<=[a-z])-(?=[A-Z])", " ", t)
    # Collapse repeated spaces, trim, keep at most 48 characters.
    t = re.sub(r"\s+", " ", t).strip()[:48]
    # If nothing is left, use the full file name.
    return t or filename

# Remember the result after the first call.
@lru_cache(None)
# Every text in the corpus: its library, file name and short title, by text id.
def texts():
    # The look-up being built.
    out = {}
    # Read the manifest from step 1, skipping the header.
    for l in (CORPUS / "manifest.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        # Split each row at tabs.
        c = l.split("\t")
        # id → library, file name, short title.
        out[c[0]] = {"folder": c[1], "file": c[2], "title": short_title(c[2])}
    # Hand it back.
    return out

# Remember the result after the first call.
@lru_cache(None)
# For each candidate word, the texts that use it and how often (from step 2).
def occurrences():
    # The look-up being built.
    out = {}
    # The file step 2 wrote.
    p = LEX / "occurrences.tsv"
    # If it exists:
    if p.exists():
        # read it, skipping the header;
        for l in p.read_text(encoding="utf-8").splitlines()[1:]:
            # split each line into the word and the rest (empty if the word has no texts);
            w, rest = (l.split("\t") + [""])[:2]
            # the rest is 'textid:count textid:count…'; split each at its last colon.
            out[w] = [(d, int(c)) for d, c in (x.rsplit(":", 1) for x in rest.split())]
    # Hand it back.
    return out

# Remember the result after the first call.
@lru_cache(None)
# For each candidate word, its full row of evidence from step 2 (score, lift, seed…).
def evidence():
    # The look-up being built.
    out = {}
    # Read the candidate list.
    lines = (LEX / "candidates.tsv").read_text(encoding="utf-8").splitlines()
    # The column names from its header.
    head = lines[0].split("\t")
    # For each word's row:
    for l in lines[1:]:
        # pair each column name with its value.
        c = l.split("\t"); out[c[0]] = dict(zip(head, c))
    # Hand it back.
    return out

# A short note of which texts use a word most, for the print log.
def sources(word, k=2):
    """'Title (count); Title (count)' for the k texts that use the word most."""
    # The word's texts, most uses first (none if unknown).
    occ = occurrences().get(word, [])
    # The first k as 'Title (count)', joined with semicolons.
    return "; ".join(f"{texts().get(d, {}).get('title', d)} ({c})" for d, c in occ[:k])
