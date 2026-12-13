#!/usr/bin/env python3
"""Step 12: find journal names in the corpus, to take them out of the training text (with the names, doc 04 §11 step 3)."""
# ─────────────────────────────────────────────────────────────────────────────
# JOURNALS (added 2 Dec 2026, at Justin's request: "take all journal names out")
# Notes and bibliographies repeat journal titles hundreds of times ("Journal of the Acoustical Society
# of America" 120 times, JASA 97 more). The embeddings would learn them as if they were the authors' words,
# and some of them are made of the very words the project cares about (Organised Sound, Sound Studies,
# Music Perception, Applied Acoustics).
#
# Found two ways:
#   by name    a capitalised title containing a journal word: Journal, Quarterly, Review, Bulletin,
#              Proceedings, Transactions, Annals, Magazine, Yearbook, Gazette, Monthly, Weekly, Times, Letters,
#              Revue, Zeitschrift, Jahrbuch
#   by place   a capitalised title right where a citation puts the journal: after the article's title (a
#              closing quote or full stop) and before a volume number or date ("Screen 27.6", "Nature 264,
#              no. 5599", "Leonardo 32, no. 1 (1999)", "Artforum, Summer 2015")
#
# Review sheet: 03-lexicon/journals_review.tsv, one row per title. Columns:
#   decision   replace  take it out everywhere it appears
#              cited    take it out only where it is cited (followed by a volume number or date). For titles
#                       that are also words or phrases: Organised Sound, Sound Studies, Nature, Screen, October
#              keep     not a journal (a book title, a section heading, an author-and-year reference)
#              check    decide
#   claude     Claude's suggestion and reason (first pass, 2 Dec 2026)
#   journal, cited (uses in citation position), uses (all uses with this capitalisation), books, example
# Decided 2 Dec 2026: every title is "cited". Citations are bibliographic labels, not language; the same words in
# an author's prose stay. You can still set a row to replace or keep. Decisions are kept when the sheet is rebuilt.
# Nothing in 02-corpus is changed: step 4 (the training text) swaps replace and cited titles for <journal>,
# longest titles first, matching the capitalisation exactly.
#
# Run:  python3 01-scripts/12_journals.py      (about a minute; no extra software needed)
# ─────────────────────────────────────────────────────────────────────────────
import re, csv, collections
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CORPUS, LEX = BASE / "02-corpus", BASE / "03-lexicon"
SHEET = LEX / "journals_review.tsv"

def text(p):
    t = p.read_text(encoding="utf-8").replace("\f", "\n\n")
    t = re.sub(r"(\w)[-­]\s*\n\s*(\w)", r"\1\2", t)
    return re.sub(r"\s+", " ", t)
T = {p.stem: text(p) for p in sorted(CORPUS.glob("*.txt"))}

MON = (r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan\.|Feb\.|"
       r"Mar\.|Apr\.|Aug\.|Sept?\.|Oct\.|Nov\.|Dec\.|Winter|Spring|Summer|Fall|Autumn)")
# What follows a journal in a citation: a volume (not a year) with an issue, page or date, or a date.
NUM = r"(?!(?:18|19|20)\d\d\b)\d{1,4}"
VOL = (r"(?:,?\s*(?:vol\.\s*)?" + NUM + r"(?:\s*[.:/]\s*\d|\s*,\s*no\.|\s*\(\s*(?:\d|" + MON + r"))"
       r"|,\s*" + MON + r"\s+\d{4}|,\s*\d{4}\s*,\s*(?:vol|pp?)\.)")
W = r"[A-Z][\w’'&-]*"
CON = r"(?:of|the|and|for|in|on|&|de|des|du|la|le|für|und|der|a)"
TITLE = r"((?:The\s+)?" + W + r"(?:\s+(?:" + CON + r"\s+)*" + W + r"){0,7})"
KW = r"(?:Journal|Quarterly|Review|Reviews|Bulletin|Proceedings|Transactions|Annals|Magazine|Yearbook|Gazette|Monthly|Weekly|Times|Letters|Revue|Zeitschrift|Jahrbuch)"
by_place = re.compile(r"(?:[”\"’'.?!)]|,)\s+(?:in\s+)?" + TITLE + r"(?=" + VOL + r")")
by_name = re.compile(r"(?<![\w’'-])((?:(?:The\s+)?" + W + r"\s+(?:" + CON + r"\s+)*)*" + KW +
                     r"(?:\s+(?:of|for|on|in|de|für)(?:\s+(?:the|and|&))?\s+" + W + r"(?:\s+(?:(?:and|&|of|the|in)\s+)*" + W + r")*)?)(?![\w’'-])")
SKIP = re.compile(r"^(?:In|See|Cf|Vol|No|Op|pp?|Chapter|Chapters|Figure|Figures|Fig|Table|Tables|Example|Examples|Exercise|"
                  r"Plate|Part|Book|Section|Act|Scene|Track|Disc|Volume|Number|Ibid|Id|Box|Folder|Series)\b|(?:Press|University)$")

cited = collections.Counter(); found_by = collections.defaultdict(set); ex = {}; per_book = collections.defaultdict(collections.Counter)
for b, t in T.items():
    for m in by_place.finditer(t):
        s = m.group(1).strip()
        if SKIP.search(s): continue
        cited[s] += 1; found_by[s].add("place"); per_book[s][b] += 1
        ex.setdefault(s, t[max(0, m.start() - 70): m.end() + 40])
    for m in by_name.finditer(t):
        s = m.group(1).strip()
        if len(s.split()) < 2 or SKIP.search(s): continue
        found_by[s].add("name"); per_book[s][b] += 1
        ex.setdefault(s, t[max(0, m.start() - 70): m.end() + 40])
names = [s for s in found_by if ("name" in found_by[s] and sum(per_book[s].values()) >= 2) or cited[s] >= 3]

# All uses with this capitalisation, anywhere (longest titles first, so a title inside a longer one isn't counted twice).
full = " ".join(T.values()); uses = collections.Counter()
order = sorted(names, key=len, reverse=True)
for i in range(0, len(order), 300):
    pat = re.compile(r"(?<![\w’'-])(" + "|".join(re.escape(n) for n in order[i:i + 300]) + r")(?![\w’'-])")
    for m in pat.finditer(full): uses[m.group(1)] += 1
low = collections.Counter(re.findall(r"[a-z][a-z’'-]*", full))

old, note = {}, {}
if SHEET.exists():
    for r in csv.DictReader(open(SHEET, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        old[r["journal"]], note[r["journal"]] = r["decision"], r.get("claude", "")

rows = []
for s in names:
    words = [w for w in s.split() if not re.fullmatch(CON, w)]
    common = all(low[w.lower()] >= 20 for w in words)      # made only of ordinary words: Organised Sound, Nature
    if "name" in found_by[s]:
        d = "cited" if common and re.search(r"(?:Times|Letters|Review|Reviews)$", s) and len(words) <= 2 else "replace"
    elif re.fullmatch(r"[A-Z]{3,7}", s): d = "replace"     # abbreviations: JASA, JSMPE, PAAAS
    else: d = "cited" if common else "check"
    top = ", ".join(f"{b.split('-', 1)[-1][:26]} {c}" for b, c in per_book[s].most_common(3))
    e = re.sub(r'"(\S)', r'“\1', ex.get(s, "")).replace('"', '”').replace("\t", " ")
    # Decided 2 Dec 2026: one rule for every title. A journal is taken out only where it is cited, so the same
    # words in an author's own sentence stay ("the rise of sound studies"). The by-name/by-place guess is kept
    # in the claude column, for reference.
    guess = {"replace": "journal by name", "cited": "journal title made of ordinary words", "check": "found in a citation slot; may be a book title"}[d]
    rows.append([old.get(s, "cited"), note.get(s) or guess, s, str(cited[s]), str(uses[s]), top, e])
rank = {"check": 0, "cited": 1, "replace": 2, "keep": 3}
rows.sort(key=lambda r: (rank.get(r[0], 4), -int(r[4])))
with open(SHEET, "w", encoding="utf-8") as f:
    f.write("decision\tclaude\tjournal\tcited\tuses\tbooks\texample\n")
    for r in rows: f.write("\t".join(r) + "\n")
c = collections.Counter(r[0] for r in rows)
print(f"{len(rows)} journal titles: {c['replace']} replace, {c['cited']} cited only, {c['check']} to check, {c['keep']} keep; "
      f"{sum(int(r[3]) for r in rows if r[0] == 'cited') + sum(int(r[4]) for r in rows if r[0] == 'replace'):,} uses to take out → {SHEET.relative_to(BASE)}")
