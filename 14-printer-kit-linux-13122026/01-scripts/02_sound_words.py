#!/usr/bin/env python3
"""Rank candidate 'sound words' in the corpus.
score = collocation with sound vocabulary + seed lexicon + sound-root match + onomatopoeic shape.
Outputs 03-lexicon/candidates.tsv, 03-lexicon/vocab.tsv and 03-lexicon/labels.tsv (for hand labelling)."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — FINDING SOUND WORDS
# Counts every word in the corpus, measures how often it appears near words
# about sound, adds evidence from the hand-made lists in seeds.py, and ranks
# every word by a single score. Also writes your labelling sheet.
# Run:  python3 01-scripts/02_sound_words.py
# ─────────────────────────────────────────────────────────────────────────────

# Built-in toolkits: text patterns (re), maths (math), accents/ligatures
# (unicodedata), counting helpers (collections), and the system (sys).
import re, math, unicodedata, collections, sys
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# Load the hand-made lists: seed words, anchor words, sound roots, stop words.
from seeds import SEEDS, ANCHORS, ROOTS, STOP
# The letter repair for PDFs that stored letters as private symbols (shared with steps 6 and 8).
from textsplit import GLYPHS

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where the texts are, and where the word lists will be written.
CORPUS, LEX = BASE / "02-corpus", BASE / "03-lexicon"
# How many words either side of an anchor word count as "near" it.
WIN = 5

# Prepare a text for counting.
def clean(t):
    # Put back letters stored as private symbols ("li?tener" → "listener"; see textsplit.py).
    for g, ch in GLYPHS.items(): t = t.replace(g, ch)
    # Normalise characters: ligatures such as "ﬁ" become "fi", odd spaces become plain ones.
    t = unicodedata.normalize("NFKC", t)
    # Re-join words split across a line with a hyphen ("rever-\nberation" → "reverberation").
    t = re.sub(r"(\w)[-\u00ad]\s*\n\s*(\w)", r"\1\2", t)   # re-join line-break hyphens
    # Lowercase everything, so "Sound" and "sound" count as one word.
    return t.lower()

# Look-up from each seed word to its group (onomatopoeia, descriptor…).
seed_cat = {}
# For each group and its words:
for cat, ws in SEEDS.items():
    # Record each word's group; if a word is in two groups, the first one listed wins.
    for w in ws.split(): seed_cat.setdefault(w, cat)

# Three tallies: how often each word occurs, in how many texts, and how often near an anchor.
freq, docs, cooc = collections.Counter(), collections.Counter(), collections.Counter()
# For each word, a tally per text: which texts use it and how often.
occ = collections.defaultdict(collections.Counter)   # word -> {text id: count}
# How often each word appears capitalised in mid-sentence (a sign of a proper name).
caps = collections.Counter()      # mid-sentence capitalised occurrences -> proper nouns
# How often each word is capitalised anywhere, sentence starts and citations included (added 1 Dec 2026).
anycaps = collections.Counter()
# Short example contexts for each word ("keyword in context").
kwic = collections.defaultdict(list)
# How many times any anchor word occurs (each one opens a window of nearby words).
anchor_windows = 0
# How many texts have been read.
ndocs = 0
# The texts to read: exactly those the latest extraction kept, as listed in its manifest.
# (Version 0.1 read every .txt file in 02-corpus/, so stray copies were counted twice.)
TEXTS = []
# For each row of the manifest after the header:
for _row in (CORPUS / "manifest.tsv").read_text(encoding="utf-8").splitlines()[1:]:
    # its columns: id, library, file, pages, words, note, error;
    _c = _row.split("\t")
    # skip duplicates and failed extractions,
    if _c[5].startswith("duplicate") or _c[6]: continue
    # and keep the text file if it exists.
    if (CORPUS / f"{_c[0]}.txt").exists(): TEXTS.append(CORPUS / f"{_c[0]}.txt")
# Read them in alphabetical order:
for f in sorted(TEXTS):
    # Count it.
    ndocs += 1
    # Read it and normalise its characters, keeping the original capitals for now.
    orig = f.read_text(encoding="utf-8")
    # (the same letter repair, before capitals are counted)
    for g, ch in GLYPHS.items(): orig = orig.replace(g, ch)
    orig = unicodedata.normalize("NFKC", orig)
    # Find capitalised words that follow a lowercase letter, comma or semicolon and a space
    # (so not at the start of a sentence), and tally them in lowercase.
    caps.update(m.lower() for m in re.findall(r"(?<=[a-z,;] )[A-Z][a-z]+", orig))
    # And capitalised words anywhere: a name is capitalised almost every time ("(Truax 1984)"), a word rarely.
    anycaps.update(m.lower() for m in re.findall(r"\b[A-Z][a-z]+[A-Za-z]*\b", orig))   # LaBelle, McLuhan too
    # Now the cleaned, lowercased text.
    raw = clean(orig)
    # Split it into words: runs of letters (accented ones included), optionally joined
    # by an apostrophe or hyphen, so "tam-tam" and "listener's" stay whole.
    toks = re.findall(r"[a-zà-ÿ]+(?:['’-][a-zà-ÿ]+)*", raw)
    # Add every word to the total tally, and each distinct word once to the texts tally.
    freq.update(toks); docs.update(set(toks))
    # Record how many times each word appears in this particular text.
    for t_, c_ in collections.Counter(toks).items(): occ[t_][f.stem] = c_
    # The number of words in this text.
    n = len(toks)
    # Go through the words with their positions:
    for i, t in enumerate(toks):
        # If this word is an anchor (sound, hear, listen…):
        if t in ANCHORS:
            # Count one more window.
            anchor_windows += 1
            # For each position up to 5 words before and after (stopping at the text's edges):
            for j in range(max(0, i-WIN), min(n, i+WIN+1)):
                # Every word there, except the anchor itself, gets one "near an anchor" count.
                if j != i: cooc[toks[j]] += 1
    # keep a few short contexts per word for labelling (from different books)
    # DOES NOTHING: this searches an empty string (raw[:0]) and so finds nothing.
    # Leftover from an earlier way of collecting contexts; harmless.
    for m in re.finditer(r"[^.!?\n]{0,70}\b([a-z]+(?:-[a-z]+)*)\b[^.!?\n]{0,70}", raw[:0]): pass
    # Words that already got a context from this text (one context per word per text).
    words_seen = set()
    # Go through the words by position:
    for i in range(0, n):
        # The word at this position.
        t = toks[i]
        # Skip it if it already has a context from this text, or already has 2 contexts overall.
        if t in words_seen or len(kwic[t]) >= 2: continue
        # Skip rare words (seen fewer than 3 times so far) unless they're seed words.
        if freq[t] < 3 and t not in seed_cat: continue
        # Mark it as done for this text.
        words_seen.add(t)
        # Save the 6 words before it, the word, and the 6 after, tagged with the text's id.
        kwic[t].append(f"[{f.stem}] " + " ".join(toks[max(0, i-6):i+7]))

# The total number of words in the corpus.
total = sum(freq.values())
# The share of all words that sit inside some anchor's window: the "chance" level.
# (Each window holds 10 neighbours; overlapping windows are counted separately.)
p_window = anchor_windows * 2 * WIN / total          # chance a token falls in an anchor window

# A small score for words shaped like onomatopoeia.
def onomatopoeic(w):
    # Start at zero.
    s = 0
    # A chunk of 2–4 letters said twice ("murmur"), or a chunk of 1–4 letters, hyphen,
    # the same chunk ("tam-tam"): reduplication, worth 2.
    if re.fullmatch(r"([a-z]{2,4})\1", w) or re.fullmatch(r"([a-z]{1,4})-\1", w): s += 2      # murmur, tick-tick
    # Same consonants and ending, different vowel, joined by a hyphen ("tick-tock"): worth 2.
    if re.fullmatch(r"([bcdfghjklmnpqrstvwxz]+)([aeiou]+)([a-z]*)-\1[aeiou]+\3", w): s += 2  # tick-tock
    # A sound-symbolic opening (cr, cl, sp, sn, sw, wh, sh, th…) followed by a vowel…
    if re.search(r"(?:[bcdfgkpstz][lr]|sp|sn|sw|wh|sh|th)[aeiou][a-z]*(?:le|er|ing)?$", w) and \
       re.search(r"(le|ter|tle|kle|ble|gle|sh|zz|ck|mp|ng|rr)(s|d|ing)?$", w): s += 1        # crackle, rustle
       # …and a "noisy" ending (-le, -ter, -zz, -ck, -mp…), as in crackle or clatter: worth 1.
    # Hand back the shape score (0 to 5).
    return s

# One row per candidate word.
rows = []
# For every distinct word and its count:
for w, c in freq.items():
    # Drop it if it is shorter than 3 letters, a common function word, used fewer than 4 times,
    # or found in only one text (seed words are allowed to be in just one text).
    if len(w) < 3 or w in STOP or c < 4 or docs[w] < 2 and w not in seed_cat: continue
    # Drop it if it is capitalised mid-sentence more than half the time (a name), unless a seed.
    # Or capitalised in 90% or more of all its uses (catches names mostly seen in citations, like Truax or Bregman).
    if (caps[w] > 0.5 * c or anycaps[w] >= 0.9 * c) and w not in seed_cat: continue      # proper noun (Schafer, Truax...)
    # Lift: times near an anchor ÷ times expected by chance. The 0.5s stop tiny counts
    # from producing extreme values.
    lift = (cooc[w] + 0.5) / (c * p_window + 0.5)
    # Collocation score: lift on a doubling scale (log2), damped for words seen near
    # anchors only a few times (full weight from about 99 times upward).
    colloc = math.log2(lift) * min(1.0, math.log10(cooc[w] + 1) / 2)
    # Its seed group, or empty if it isn't a seed word.
    seed = seed_cat.get(w, "")
    # The first sound root it contains (e.g. "phon"), cleaned of pattern symbols, or empty.
    root = next((r.strip("^").split("(")[0] for r in ROOTS if re.search(r, w)), "")
    # Its onomatopoeic shape score.
    ono = onomatopoeic(w)
    # The total: collocation + 3 for a seed + 1.5 for a sound root + 0.7 per shape point.
    score = colloc + (3 if seed else 0) + (1.5 if root else 0) + 0.7*ono
    # Keep everything needed for the output.
    rows.append((score, w, c, docs[w], round(lift, 2), seed, root, ono))
# Sort from highest score to lowest.
rows.sort(reverse=True)

# Make 03-lexicon/ if it doesn't exist.
LEX.mkdir(exist_ok=True)
# Write the ranked candidate list.
with open(LEX / "candidates.tsv", "w", encoding="utf-8") as f:
    # Header row.
    f.write("word\tscore\tfreq\tdocs\tlift\tseed_category\troot\tonomatopoeic\tcontext\n")
    # One line per word, with up to two contexts separated by " | ".
    for score, w, c, d, lift, seed, root, ono in rows:
        f.write(f"{w}\t{score:.2f}\t{c}\t{d}\t{lift}\t{seed}\t{root}\t{ono}\t{' | '.join(kwic[w][:2])}\n")
# Write the full vocabulary: every word used at least twice, with its counts.
# (Later steps use it to make sure a "new" word isn't already in the books.)
with open(LEX / "vocab.tsv", "w", encoding="utf-8") as f:
    # Most frequent first:
    for w, c in freq.most_common():
        # word, total uses, number of texts.
        if c >= 2: f.write(f"{w}\t{c}\t{docs[w]}\n")
# Write where each candidate comes from.
with open(LEX / "occurrences.tsv", "w", encoding="utf-8") as f:   # where each candidate comes from
    # Header row.
    f.write("word\ttexts (text id:count, most first)\n")
    # For each candidate, in score order:
    for score, w, *_ in rows:
        # the word, then "textid:count" for every text that uses it, most uses first.
        f.write(w + "\t" + " ".join(f"{d}:{c}" for d, c in occ[w].most_common()) + "\n")
# Your labelling sheet.
lab = LEX / "labels.tsv"
# A check: does the sheet exist and contain at least one label you've typed?
def has_labels(p):
    # True if any row after the header has something in its second column.
    return p.exists() and any(l.split("\t")[1:2] not in ([""], []) for l in p.read_text(encoding="utf-8").splitlines()[1:])
# Only (re)write the sheet if it holds no labels yet: your work is never overwritten.
# Since 1 Dec 2026 the sheet shows the automatic decision, so you only mark exceptions:
#   auto = in / out (would step 3 use it without your label?), why = seed / sound root / near sound talk.
# Order: first the words picked only for sitting near sound talk (where names and noise hide: check these for n),
# then the best-scoring words left out (mark y to rescue), then the seed and sound-root words (rarely wrong).
if not has_labels(lab):                                # never overwrite Justin's labels
    from autopick import auto_pick
    cand_rows = [[w, "", "", str(d), str(lift), seed, root] for score, w, c, d, lift, seed, root, ono in rows]
    auto = auto_pick(cand_rows)
    near = [r for r in rows if auto.get(r[1]) == "near sound talk"]
    out_ = [r for r in rows if r[1] not in auto][:max(0, 1500 - len(auto))]
    sure = [r for r in rows if auto.get(r[1]) in ("seed", "sound root")]
    with open(lab, "w", encoding="utf-8") as f:
        # Header row; you fill in the second column (and optionally a note).
        f.write("word\tlabel(y/n/?)\tcategory\tauto\twhy\tnote\tcontext\n")
        for group in (near, out_, sure):
            for score, w, *_ in group:
                f.write(f"{w}\t\t{seed_cat.get(w,'')}\t{'in' if w in auto else 'out'}\t{auto.get(w, '')}\t\t{kwic[w][0] if kwic[w] else ''}\n")
# Load the function that files a record of this run in 06-archive/.
from archive import record_run
# File the record: the step, every setting that shaped the result,
record_run("02_sound_words", params={"window": WIN, "anchors": sorted(ANCHORS), "weights": {"seed": 3, "root": 1.5, "shape": 0.7},
           "min_freq": 4, "min_texts": 2, "proper_noun_caps_share": 0.5, "proper_noun_any_caps_share": 0.9, "labels_rows": 1500},
           # fingerprints of the manifest and every text read,
           inputs=[CORPUS / "manifest.tsv"] + sorted(TEXTS),
           # fingerprints of the four files written,
           outputs=[LEX / n for n in ("candidates.tsv", "vocab.tsv", "occurrences.tsv", "labels.tsv")],
           # the counts,
           stats={"texts": ndocs, "tokens": total, "types": len(freq), "candidates": len(rows), "p_window": round(p_window, 4)},
           # and copies of your labels and the seed lists as they were.
           snapshot=[LEX / "labels.tsv", Path(__file__).parent / "seeds.py"])
# Print a one-line summary.
print(f"{ndocs} docs, {total:,} tokens, {len(freq):,} types, {len(rows):,} candidates")
