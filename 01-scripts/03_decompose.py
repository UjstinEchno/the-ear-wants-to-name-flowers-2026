#!/usr/bin/env python3
"""Decompose the working set of sound words into syllables, morphemes and phonemes.
Working set = the automatic pick (autopick.py), minus words you marked n, plus words you marked y in 03-lexicon/labels.tsv.
Writes 03-lexicon/units.tsv plus unit inventories (syllables.tsv, morphemes.tsv, phonemes.tsv)."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — DECOMPOSITION
# Chooses the working set (your 'y' labels, or an automatic choice until you've
# labelled), splits each word with the rules in units.py, and writes the results
# plus a count of every syllable, morpheme and phoneme.
# Run:  python3 01-scripts/03_decompose.py   (optional: --top 1500)
# ─────────────────────────────────────────────────────────────────────────────
#
# Built-in toolkits: the system, text patterns, counting helpers, command-line options.
import sys, re, collections, argparse
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# Load the three splitting functions from units.py.
from units import syllabify, morphemes, phonemes

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where the word lists live.
LEX = BASE / "03-lexicon"
# Set up the command-line options…
ap = argparse.ArgumentParser()
# …--top: how many words to take when you haven't labelled any yet (default 1,200).
ap.add_argument("--top", type=int, default=1200, help="unlabelled fallback: top-N candidates")
# …--ear: build the working set from your attention (steps 8–9) instead: the words your highlights
# favour, plus the sound words above that actually occur in sentences you highlighted.
ap.add_argument("--ear", action="store_true", help="working set from your Zotero highlights")
# …--only-labelled: use exactly your y words (the rule before 1 Dec 2026), ignoring the automatic pick.
ap.add_argument("--only-labelled", action="store_true", help="working set = your y labels only")
# …--ear-z: how strong a preference a word needs to get in (z from 03-lexicon/attention.tsv).
# Giving --ear-z on its own also switches ear mode on (default 1.0 when only --ear is given).
ap.add_argument("--ear-z", type=float, default=None)
# Read the options you typed.
a = ap.parse_args()
# --ear-z implies --ear; without a value, the threshold is 1.0.
if a.ear_z is not None: a.ear = True
if a.ear_z is None: a.ear_z = 1.0

# Decide which words to work with. Returns the words and a note saying how they were chosen.
# Since 1 Dec 2026 your labels are EXCEPTIONS to the automatic pick (autopick.py):
#   y = always in, n = always out, p = out as a single word (sonic only in a phrase), blank or ? = the automatic rule decides.
# So you only mark what you disagree with. --only-labelled restores the old rule
# (once any word is marked y, use exactly your y words and nothing else).
def working_set():
    from autopick import auto_pick
    # Your labelling sheet: read its rows (skipping the header), split at the tabs; none if the file is missing.
    lab = LEX / "labels.tsv"
    rows = [l.split("\t") for l in lab.read_text(encoding="utf-8").splitlines()[1:]] if lab.exists() else []
    # Each row's decision, the same rule the models use for the pool (16_vocabulary.py, since 4 Dec 2026):
    # your mark (column 2) if there is one; otherwise Claude's first-pass mark (the `claude` column, column 8,
    # which starts with y: or n:); otherwise blank, and the automatic rule decides.
    def mark(r):
        # Your mark, in any capitals, ignoring spaces.
        own = r[1].strip().lower() if len(r) > 1 else ""
        # If you marked it, that wins.
        if own: return own
        # Claude's first-pass note, if the row has one.
        cl = r[7].strip().lower() if len(r) > 7 else ""
        # "y: …" counts as y, "n: …" as n; anything else as no mark.
        return cl[0] if cl[:2] in ("y:", "n:") else ""
    # The words marked y (yes, 1) and n (no, 0).
    yes = [r[0] for r in rows if mark(r) in ("y", "yes", "1")]
    # p = "phrase only" (sonic only as part of a pair, noted in the sheet): the single word stays out, like n.
    no = {r[0] for r in rows if mark(r) in ("n", "no", "0", "p")}
    # The old rule, on request: your y words exactly.
    if a.only_labelled and yes: return yes, "labels (only y)"
    # The automatic pick, from the ranked candidate list (skipping the header).
    cands = [l.split("\t") for l in (LEX / "candidates.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    auto = auto_pick(cands, a.top)
    # Automatic words minus your n's, plus your y's that the rule didn't pick.
    words = [w for w in auto if w not in no] + [w for w in yes if w not in auto]
    note = f"{len(auto)} auto-selected candidates"
    if yes or no: note += f", minus {len([w for w in auto if w in no])} marked n, plus {len([w for w in yes if w not in auto])} marked y"
    return words, note

# Each word's total number of uses in the corpus.
freq = {}
# Read the vocabulary list line by line…
for l in (LEX / "vocab.tsv").read_text(encoding="utf-8").splitlines():
    # …each line is word, uses, texts; keep the uses.
    w, c, d = l.split("\t"); freq[w] = int(c)

# Choose the working set.
words, source = working_set()
# Attention score per word (blank when the word has none), from step 9.
att = {}
if (LEX / "attention.tsv").exists():
    for l in (LEX / "attention.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        c = l.split("\t"); att[c[0]] = float(c[1])
# Ear mode: replace the working set with the language of your highlights.
if a.ear:
    # Every word that occurs in a sentence you highlighted (step 8's sheet).
    sheet = BASE / "04-classifier" / "highlights" / "highlight_labels.tsv"
    hl_words = set()
    for l in sheet.read_text(encoding="utf-8").splitlines()[1:]:
        c = l.split("\t")
        if c[1] == "y": hl_words |= set(re.findall(r"[a-z]+", c[-1].lower()))
    # Sound words from the usual working set that you highlighted somewhere…
    heard = [w for w in words if w in hl_words]
    # …plus the words your highlights favour (z at or above --ear-z, letters only, 4+ letters).
    favoured = [w for w, z in sorted(att.items(), key=lambda kv: -kv[1]) if z >= a.ear_z and len(w) >= 4 and w.isalpha()]
    words = list(dict.fromkeys(favoured + heard))
    source = f"ear: {len(favoured)} words your highlights favour (z ≥ {a.ear_z}) + {len(heard)} sound words found in your highlights ({source})"
# Three tallies: how often each syllable, morpheme and phoneme occurs across the working set.
syl_inv, mor_inv, pho_inv = collections.Counter(), collections.Counter(), collections.Counter()
# For each syllable, how often it comes first, in the middle, or last in a word.
syl_pos = collections.defaultdict(collections.Counter)     # syllable -> {initial, medial, final}
# How many words got their sounds from the CMU dictionary (rather than the rough rules).
n_cmu = 0
# Write the main table.
with open(LEX / "units.tsv", "w", encoding="utf-8") as f:
    # Header row.
    f.write("word\tfreq\tsyllables\tmorphemes\tphonemes\tphoneme_source\tattention\n")
    # For each word in the working set:
    for w in words:
        # split it into syllables and morphemes;
        sy, mo = syllabify(w), morphemes(w)
        # get its sounds and where they came from; count dictionary hits (True counts as 1).
        ph, src = phonemes(w); n_cmu += src == "cmu"
        # Write: word, uses, syllables joined by ·, morphemes by spaces, sounds by spaces, source.
        f.write(f"{w}\t{freq.get(w,0)}\t{'·'.join(sy)}\t{' '.join(mo)}\t{' '.join(ph)}\t{src}\t{att.get(w, '')}\n")
        # For each syllable with its position in the word:
        for i, s in enumerate(sy):
            # count it,
            syl_inv[s] += 1
            # and count where it sits: first, last, or in between.
            syl_pos[s]["initial" if i == 0 else "final" if i == len(sy)-1 else "medial"] += 1
        # Count each morpheme.
        mor_inv.update(mo)
        # Count each sound, with its stress digit removed (AE1 → AE).
        pho_inv.update(re.sub(r"\d", "", p) for p in ph)

# Write a tally to a file, most common first. `extra` optionally adds a third column.
def dump(name, inv, extra=None):
    # Open the file for writing.
    with open(LEX / name, "w", encoding="utf-8") as f:
        # For each unit and its count, most common first:
        for u, c in inv.most_common():
            # write unit, count, and the extra column if there is one.
            f.write(f"{u}\t{c}" + (f"\t{extra(u)}" if extra else "") + "\n")
# Syllables, with a third column such as 'initial:12 final:3'.
dump("syllables.tsv", syl_inv, lambda s: " ".join(f"{k}:{v}" for k, v in syl_pos[s].items()))
# Morphemes.
dump("morphemes.tsv", mor_inv)
# Phonemes.
dump("phonemes.tsv", pho_inv)
# Load the function that files a record of this run in 06-archive/.
from archive import record_run
# File the record: the step, the settings and how the working set was chosen,
record_run("03_decompose", params={"top": a.top, "ear": a.ear, "ear_z": a.ear_z, "working_set": source},
           # fingerprints of the files read,
           inputs=[LEX / "candidates.tsv", LEX / "labels.tsv", LEX / "vocab.tsv"],
           # fingerprints of the four files written,
           outputs=[LEX / n for n in ("units.tsv", "syllables.tsv", "morphemes.tsv", "phonemes.tsv")],
           # the counts,
           stats={"words": len(words), "syllables": len(syl_inv), "morphemes": len(mor_inv),
                  "phonemes": len(pho_inv), "cmu_pronunciations": n_cmu},
           # and copies of the word table and your labels as they were.
           snapshot=[LEX / "units.tsv", LEX / "labels.tsv"])
# Print a one-line summary.
print(f"{len(words)} words from {source}; {len(syl_inv)} syllables, {len(mor_inv)} morphemes, "
      f"{len(pho_inv)} phonemes; CMU pronunciations for {n_cmu}/{len(words)}")
