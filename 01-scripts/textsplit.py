"""Shared text handling: cleaning, sentence splitting, junk detection and sentence ids.
Used by step 6 (sentences about sound) and step 8 (your Zotero highlights), so both cut
the corpus into exactly the same sentences."""
# Built-in toolkits: text patterns, accents/ligatures, fingerprints.
import re, unicodedata, hashlib

# Short words that end with a full stop but don't end a sentence.
ABBREV = {"e.g", "i.e", "cf", "etc", "vs", "mr", "mrs", "ms", "dr", "st", "pp", "p", "vol", "ed", "eds",
          "trans", "fig", "ch", "no", "op", "ca", "al"}

# Letters that one PDF's font (Chattopadhyay, Beyond Matter) stored as private symbols, so
# "listener" came out as "li?tener". Found by checking which symbols sat inside words, and what
# word each one completed (?ound = sound, o?ject = object, inherentl? = inherently, ?chaeffer,
# K?YWORD = KEYWORD; the capital E also stands in for a lowercase e once: "an ?ar").
GLYPHS = {"\ue004": "s", "\ue003": "b", "\ue006": "y", "\ue002": "S", "\ue000": "B", "\ue001": "E", "\uf6dc": "1"}

# Prepare one text: normalise, re-join hyphenated words, unwrap lines, keep paragraph breaks.
def clean(t):
    # Put back the letters stored as private symbols (see GLYPHS above).
    for g, ch in GLYPHS.items(): t = t.replace(g, ch)
    # Ligatures such as "ﬁ" become "fi", odd spaces become plain ones.
    t = unicodedata.normalize("NFKC", t)
    # Re-join words split across a line with a hyphen ("rever-\nberation" → "reverberation").
    t = re.sub(r"(\w)[-­]\s*\n\s*(\w)", r"\1\2", t)
    # A blank line (paragraph break) always ends a sentence: mark it.
    t = re.sub(r"\n\s*\n+", "   ", t)
    # Every other line break is just the page's layout: make it a space.
    t = re.sub(r"\s*\n\s*", " ", t)
    # Squash runs of spaces.
    return re.sub(r"[ \t]+", " ", t)

# Split a cleaned text into sentences.
def sentences(t):
    # The finished sentences.
    out = []
    # Paragraph marks always end a sentence, so split on them first.
    for para in t.split(" "):
        # Candidate break points: . ! or ? (maybe followed by a quote or bracket), a space,
        # then something that can start a sentence (a capital, quote, bracket or digit).
        start = 0
        # For each candidate break point:
        for m in re.finditer(r"[.!?][\"'”’)\]]*\s+(?=[\"'“‘(\[]?[A-Z0-9])", para):
            # the word just before the full stop, in lowercase, without its stop;
            prev = re.findall(r"(\S+)$", para[start:m.start() + 1])
            # if it is a known abbreviation or a single initial ("J."), it isn't a break.
            if prev and (prev[0].lower().rstrip(".") in ABBREV or re.fullmatch(r"[A-Z]\.", prev[0])): continue
            # Otherwise cut here.
            out.append(para[start:m.end()].strip()); start = m.end()
        # Whatever is left after the last break is the paragraph's final sentence.
        out.append(para[start:].strip())
    # Hand back the non-empty ones.
    return [s for s in out if s]

# Is this sentence OCR debris or a reference list rather than prose?
def junk(s, words):
    # Spaced-out capitals from bad OCR ("M I C H E L"): too many one-letter "words".
    if sum(len(w) == 1 for w in words) > 0.2 * len(words): return "spaced letters"
    # Mostly digits and punctuation: page numbers, tables, citations.
    if sum(c.isalpha() for c in s) < 0.7 * len(s.replace(" ", "")): return "few letters"
    # Bibliography entries: a year in brackets plus "pp." or a publisher city.
    if re.search(r"\(\d{4}\)|\bpp\.|\bPress\b.*\d{4}", s): return "reference"
    # Shouting: mostly capitals (headings, running heads).
    if sum(c.isupper() for c in s) > 0.4 * sum(c.isalpha() for c in s): return "capitals"
    # Looks like prose.
    return ""

# A stable id for a sentence: the same sentence from the same text always gets the same id,
# so your labels follow it even if the corpus is rebuilt.
def sid(text_id, s):
    # First 10 characters of the fingerprint of "text id + sentence".
    return hashlib.sha256(f"{text_id}\t{s}".encode()).hexdigest()[:10]
