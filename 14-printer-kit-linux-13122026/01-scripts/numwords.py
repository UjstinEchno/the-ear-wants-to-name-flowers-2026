#!/usr/bin/env python3
"""Numbers → <num>, digits and spelled out, for the training text (step 4). Decided 2 Dec 2026."""
# ─────────────────────────────────────────────────────────────────────────────
# NUMBERS (added 2 Dec 2026, at Justin's request: "spelled numbers should be swapped into <num> as well")
# A count is not sound language: "three microphones" and "forty microphones" should teach the model the same
# thing. So a number becomes <num>, whether it is written 1,200 / 1960s / 5.1 or "twenty-five" / "two hundred
# and fifty thousand". A whole number phrase becomes one <num>, not one per word.
#
# Swapped:
#   digits         12, 1,200, 3.5, 1960s, mid-1960s, 20th, 1960–70 (a range is one <num>), 35mm, 440Hz, and
#                  reference shapes like 34n12 or 112ff; not glued to letters (MP3, C4 stay as they are)
#   note markers   a footnote number stuck to the end of a sentence ("…the world.34") is removed
#   cardinals      two … ninety, hundred, thousand, million, billion, dozen (and their plurals)
#   "one"          only inside a number ("one hundred", "twenty-one"); alone it is a word ("no one", "one hears")
#   Roman numerals in capitals, two letters or more: II, VIII, XIX (since 2 Dec 2026, 23:55)
#   ordinals       thirteenth and up: these are mostly centuries ("nineteenth-century", "twentieth"), i.e. eras
# Kept as words:
#   first … twelfth  order words, and the intervals and time words of sound: a second, a third, a fifth, a ninth
#   zero             "degree zero", "zero point": an idea more than a count
#   number + word    "three-dimensional", "twelve-tone", "two-way": a hyphenated compound whose other half is
#                    not a number is one word about sound or space, so it stays whole. Except centuries:
#                    "nineteenth-century" becomes "<num>-century" (an era, like the names of eras)
#   chord figures    "six-four", "six-three", "five-three", "four-three", "four-two" (figured bass): music, not counts
# Step 4 calls swap(text) after names, publishers and initials, before lowercasing.
#
# (Not called numbers.py: that name would hide Python's own "numbers" module, which gensim and numpy import.)
# Run on its own to see what it would swap:  python3 01-scripts/numwords.py
# ─────────────────────────────────────────────────────────────────────────────
import re

UNITS = r"two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
TENS = r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
BIG = r"hundreds?|thousands?|millions?|billions?|dozens?"
ORD_BIG = (r"thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|"
           r"twentieth|thirtieth|fortieth|fiftieth|sixtieth|seventieth|eightieth|ninetieth|hundredth|thousandth|millionth")
ORD_SMALL = r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth"   # only after a tens word: "twenty-first"
CARD = rf"(?:{UNITS}|{TENS}|{BIG})"
# a word that can be part of a number phrase, including "one" and "a" small ordinal after a hyphenated tens word
PART = rf"(?:(?:{TENS})-(?:one|{UNITS}|{ORD_SMALL})|{CARD}|{ORD_BIG})"
JOIN = r"(?:\s+and\s+|\s*-\s*|\s+)"                      # "hundred and fifty", "twenty-five", "two hundred"
B, E = r"(?<![\w’'-])", r"(?![\w’'-])"
WORDS = re.compile(
    B + rf"(?:one{JOIN}(?={PART}{E}))?" +               # "one" only when a number word follows
    PART + rf"(?:{JOIN}(?:one|{PART}){E})*" + rf"(?:-(?:{UNITS}|one|thirds?|halves|half|quarters?|fifths?|tenths?){E})?" + E,
    re.I)
WORDS = re.compile(WORDS.pattern[:-len(E)] + rf"(?:{E}|(?=-centur))", re.I)   # "nineteenth-century" too
# digits, with what clings to them in references and measurements: 34n12 (page 34, note 12), 88a, 112ff, 35mm, 440Hz
SUFFIX = r"(?:st|nd|rd|th|s|’s|'s|(?:nn?l?\d+)+n?|n|ff|[abcdf]|mm|cm|ms|k?hz|db)?"
DIGITS = re.compile(r"(?<![\w’'.])\d+(?:[.,:/]\d+)*" + SUFFIX + r"(?:\s*[–-]\s*\d+" + SUFFIX + r")?(?:(?![\w-])|(?=-centur))", re.I)
# Roman numerals in capitals, two letters or more (II, VIII, XIX, XL): chapter and volume numbers. Only whole,
# valid numerals, so CIVIL, MIX or LID never match; a single I (the pronoun) or V is left alone.
ROMAN = re.compile(r"(?<![\w’'-])(?=[IVXLC]{2,}(?![\w’'-]))C{0,3}(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})(?![\w’'-])")
# Months (since 3 Dec 2026, Justin: "months can go"): every month name becomes <num>, like the dates they mostly sit in.
# Capitalised only; "May" only next to a number, so the verb ("May I…") stays.
MONTH = re.compile(r"(?<![\w’'-])(?:January|February|March|April|June|July|August|September|October|November|December|"
                   r"(?:Jan|Feb|Mar|Apr|Aug|Sept?|Oct|Nov|Dec)\.|May(?=,?\s+(?:\d|<num>))|(?<=<num>\s)May)(?![\w’'-])")
# footnote markers glued to the end of a sentence ("…the world.34 Next"): removed, not swapped
NOTE = re.compile(r"(?<=[a-z)\]][.,;:”’\"])\d{1,3}(?=[\s“\"]|$)")

CHORDS = {"six-four", "six-three", "five-three", "four-three", "four-two"}
CENTURY = re.compile(rf"(?:{ORD_BIG}|(?:{TENS})-(?:first|second|third)|\d+(?:st|nd|rd|th))$", re.I)

def _ok(m, t):
    if m.group(0).lower() in CHORDS: return False
    # a number word hyphenated to a non-number word is a compound ("three-dimensional", "twelve-tone"): keep it,
    # unless it is a century ("nineteenth-century", "twenty-first-century")
    after = t[m.end():m.end() + 2]
    if after[:1] == "-" and after[1:2].isalpha():
        return bool(CENTURY.search(m.group(0)) and re.match(r"-centur", t[m.end():m.end() + 7], re.I))
    return True

def swap(t):
    """Swap numbers for <num>; returns (new_text, count)."""
    n = 0
    def rep(m):
        nonlocal n
        if not _ok(m, m.string): return m.group(0)
        n += 1; return "<num>"
    t = WORDS.sub(rep, t)
    t = NOTE.sub("", t)
    t = DIGITS.sub(rep, t)
    t = ROMAN.sub(rep, t)
    t = MONTH.sub(rep, t)
    return t, n

if __name__ == "__main__":
    import collections, random
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent
    words, digits, kept, samples = collections.Counter(), 0, collections.Counter(), []
    for p in sorted((base / "02-corpus").glob("*.txt")):
        t = re.sub(r"\s+", " ", p.read_text(encoding="utf-8"))
        for m in WORDS.finditer(t):
            if _ok(m, t):
                words[m.group(0).lower()] += 1
                if random.random() < 0.002: samples.append(t[max(0, m.start() - 35): m.end() + 25])
            else: kept[t[m.start():m.end() + 14].split()[0].lower()] += 1
        digits += sum(1 for m in DIGITS.finditer(t) if _ok(m, t))
    print(f"{sum(words.values()):,} spelled-out numbers and {digits:,} written in digits would become <num>")
    print("most common spelled:", ", ".join(f"{w} {c}" for w, c in words.most_common(18)))
    print("longest phrases:", " | ".join(sorted(words, key=len)[-6:]))
    print("kept as compounds:", ", ".join(f"{w} {c}" for w, c in kept.most_common(14)))
    random.seed(3)
    for e in random.sample(samples, min(10, len(samples))): print("   …" + e + "…")
