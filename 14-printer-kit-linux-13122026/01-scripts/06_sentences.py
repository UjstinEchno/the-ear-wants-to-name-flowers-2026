#!/usr/bin/env python3
"""Find sentences about sound in the corpus and draw a sample for hand labelling.
Outputs 04-classifier/sentences.tsv (every candidate sentence) and
04-classifier/sentence_labels.tsv (your labelling sheet). Existing labels are never overwritten."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 6 — SENTENCES FOR THE CLASSIFIER
# Splits every text into sentences, keeps the ones that mention sound, throws
# out OCR debris, and draws a sample for you to label: is this a sonic
# metaphor, which domain does it borrow from, which tetrad mode is it, would
# you print it. Your labels teach the classifier in step 7.
# Run:  python3 01-scripts/06_sentences.py              (first sheet, 400 rows)
#       python3 01-scripts/06_sentences.py --more 200   (add 200 rows you haven't seen)
# ─────────────────────────────────────────────────────────────────────────────

# Built-in toolkits: text patterns, accents/ligatures, fingerprints, randomness, options, system.
import re, unicodedata, hashlib, random, argparse, sys
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# The hand-made word lists from step 2.
from seeds import SEEDS, ANCHORS

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where the texts are, and where this step writes.
CORPUS, OUT = BASE / "02-corpus", BASE / "04-classifier"
# Make the output folder if it isn't there yet.
OUT.mkdir(exist_ok=True)

# Settings you can change from the command line.
ap = argparse.ArgumentParser()
# How many rows the first sheet gets.
ap.add_argument("--sample", type=int, default=400)
# Add this many new rows to an existing sheet (0 = leave the sheet alone).
ap.add_argument("--more", type=int, default=0)
# Shortest and longest sentence kept, in words.
ap.add_argument("--min-words", type=int, default=8)
ap.add_argument("--max-words", type=int, default=60)
# Shares of the sample drawn by each metaphor-hunting rule (see RULES below); the rest is random.
# Version 1 drew half the sheet from any sentence with an other-sense word anywhere in it, and
# almost none of those were metaphors (2026-11-25), so the rules are now much tighter.
ap.add_argument("--resonance-share", type=float, default=0.3)
ap.add_argument("--radiation-share", type=float, default=0.3)
ap.add_argument("--simile-share", type=float, default=0.15)
# "Next to": at most this many words apart.
ap.add_argument("--near", type=int, default=3)
# The random seed: same seed + same corpus = same sample.
ap.add_argument("--seed", type=int, default=1902)
# Read the settings.
A = ap.parse_args()

# AUDITORY words: a sentence must contain at least one to count as "about sound".
# The anchors from step 2, plus onomatopoeia, sound actions and the five technical groups from seeds.py
# (acoustics, music, signal mediation, body, listening situation; one "technical" group until 1 Dec 2026).
AUDITORY = set(ANCHORS) | set(SEEDS["onomatopoeia"].split()) | set(SEEDS["sound_action"].split()) \
    | set(" ".join(SEEDS[g] for g in ("acoustics", "music", "signal_mediation", "body", "listening_situation")).split())
# Words that are about sound only some of the time ("call a meeting", "note that", "a fundamental
# point", "on the record", "articulate an argument"). Taken out so they can't make a sentence a
# candidate on their own; a sentence that also has a clearer sound word still gets in.
POLYSEMOUS = set("""call calls called calling note notes noted fundamental fundamentals record records
  recorded articulate articulates articulated articulation speak speaks spoke play plays played playing
  signal signals signalled tape tapes key keys bar bars scale scales measure measures""".split())
AUDITORY -= POLYSEMOUS
# CUE words (the inbound "resonance" group from seeds.py, plus more): vocabulary from other senses and materials (liquid, space, texture, light, body,
# weather). A sound word next to one of these is more likely to be a metaphor. Used only to
# decide how half the sample is drawn; it is never shown to the classifier as a label.
CUES = set(SEEDS["resonance"].split()) | set("""
  flow flows flowing flood floods wash washes washing pour pours poured pouring stream streams
  wave waves tide drown drowned drowning ripple ripples liquid fluid flux melt melts
  wall walls room rooms chamber cathedral architecture building built floor ceiling surface depth
  fold folds folding crease edge edges field fields horizon landscape territory map
  grain grains texture fabric thread threads weave woven woven skin cloth tissue knot
  colour color colours colors light shadow shadows glow glows bright blaze flash flicker
  body bodies flesh bone bones breath breathe breathing blood heart pulse throat mouth tongue
  storm weather wind winds rain fog mist cloud clouds thunder snow fire burn burns burning
  cut cuts tear tears bleed bleeds pierce pierces swallow swallows dissolve dissolves
""".split())
# RADIATION words (outbound, from seeds.py): sound words that travel out into thought and feeling.
RADIATION = set(SEEDS["radiation"].split())
# Conventional pitch and space words: "high note", "low frequency", "sharp", "flat", "deep bass",
# "sound field". Arguably metaphors (pitch as height), but so common and so technical that they
# would fill the resonance draw with literal-feeling sentences. They are left out of the
# resonance rule only; they still turn up in the random rows, where you can judge them.
CONVENTIONAL = set("high higher highest low lower lowest flat sharp deep field fields full".split())
# Cleaning, sentence splitting, junk detection and ids are shared with step 8.
from textsplit import ABBREV, clean, sentences, junk, sid

# The texts to read: exactly those the latest extraction kept, as listed in its manifest.
TEXTS = []
# For each row of the manifest after the header:
for row in (CORPUS / "manifest.tsv").read_text(encoding="utf-8").splitlines()[1:]:
    # its columns: id, library, file, pages, words, note, error;
    c = row.split("\t")
    # skip duplicates and failed extractions,
    if c[5].startswith("duplicate") or c[6]: continue
    # and keep the text file if it exists.
    if (CORPUS / f"{c[0]}.txt").exists(): TEXTS.append(CORPUS / f"{c[0]}.txt")

# Every candidate sentence, and tallies of what was dropped and why.
cands, dropped, seen = [], {}, set()
# Total sentences read.
total = 0
# Read the texts in alphabetical order:
for f in sorted(TEXTS):
    # The text's id is its file name without ".txt".
    tid = f.stem
    # For each sentence in the cleaned text:
    for s in sentences(clean(f.read_text(encoding="utf-8"))):
        # count it;
        total += 1
        # its words, lowercased (letters and apostrophes only);
        words = re.findall(r"[a-zà-ÿ']+", s.lower())
        # too short or too long: skip (and tally why).
        if not (A.min_words <= len(words) <= A.max_words):
            dropped["length"] = dropped.get("length", 0) + 1; continue
        # No sound word and no radiation word in it: not a candidate. (Radiation words count on
        # their own, so "the idea resonates", with no other sound word, can be found.)
        hits = [w for w in words if w in AUDITORY or w in RADIATION]
        if not hits:
            dropped["no sound word"] = dropped.get("no sound word", 0) + 1; continue
        # OCR debris or references: skip.
        why = junk(s, words)
        if why:
            dropped[why] = dropped.get(why, 0) + 1; continue
        # The same sentence twice (running heads, repeated epigraphs): keep the first.
        key = s.lower()
        if key in seen:
            dropped["duplicate"] = dropped.get("duplicate", 0) + 1; continue
        seen.add(key)
        # Cue words present (other-sense vocabulary).
        cues = sorted({w for w in words if w in CUES})
        # RULES that make a sentence likelier to hold a sonic metaphor:
        # positions of sound words, and of other-sense words that aren't conventional pitch words;
        pa = [i for i, w in enumerate(words) if w in AUDITORY]
        pc = [i for i, w in enumerate(words) if w in CUES and w not in CONVENTIONAL]
        # resonance: an other-sense word right next to a sound word ("thick drone", "the voice was velvet");
        near = any(abs(a - c) <= A.near for a in pa for c in pc)
        # radiation: a radiation word with no other sound word in the sentence ("undertones of resentment");
        rad = any(w in RADIATION for w in words) and not any(w in AUDITORY and w not in RADIATION for w in words)
        # simile: a sound word within 4 words of "like", "as if" or "as though" ("a voice like gravel").
        pl = [i for i, w in enumerate(words) if w == "like" or (w in ("if", "though") and i and words[i - 1] == "as")]
        sim = any(abs(a - l) <= 4 for a in pa for l in pl)
        # Keep it: id, text, sound words found, cue words found, the sentence, and which rules it meets.
        cands.append({"id": sid(tid, s), "text": tid, "sound": " ".join(sorted(set(hits))),
                      "cues": " ".join(cues), "sentence": s,
                      "rules": {"resonance": near, "radiation": rad, "simile": sim}})

# Write every candidate, so the classifier can later score all of them, not just the labelled ones.
with open(OUT / "sentences.tsv", "w", encoding="utf-8") as fh:
    # Header row.
    fh.write("id\ttext\tsound_words\tcue_words\tsentence\n")
    # One row per candidate (tabs inside a sentence become spaces so the columns stay intact).
    for c in cands: fh.write(f"{c['id']}\t{c['text']}\t{c['sound']}\t{c['cues']}\t{c['sentence'].replace(chr(9), ' ')}\n")

# The labelling sheet's columns.
COLS = ["id", "metaphor(y/n/?/x)", "domain", "tetrad", "print(y/n)", "note", "text", "drawn_by", "sentence"]
# The sheet.
SHEET = OUT / "sentence_labels.tsv"
# Rows already on the sheet (with whatever you have typed in them), by id.
existing = {}
# If a sheet exists, read it back exactly as it is.
if SHEET.exists():
    # For each row after the header:
    for line in SHEET.read_text(encoding="utf-8").splitlines()[1:]:
        # split it into columns, padding short rows,
        r = (line.split("\t") + [""] * len(COLS))[:len(COLS)]
        # and remember it by id.
        existing[r[0]] = r

# How many new rows to draw: the full sample for a new sheet, --more for an existing one.
n_new = A.more if existing else A.sample
# Candidates not yet on the sheet.
pool = [c for c in cands if c["id"] not in existing]
# A random generator with a fixed seed (so the draw can be repeated exactly).
rng = random.Random(A.seed + len(existing))
# Draw evenly across texts, so the long books don't swamp the short essays.
def spread(items, k):
    # Group by text.
    by = {}
    # Each item goes into its text's group.
    for it in items: by.setdefault(it["text"], []).append(it)
    # Shuffle each group, and the order of the groups.
    for g in by.values(): rng.shuffle(g)
    groups = list(by.values()); rng.shuffle(groups)
    # Take one from each group in turn until k are taken or everything is used.
    out = []
    while len(out) < k and any(groups):
        for g in groups:
            if g and len(out) < k: out.append(g.pop())
    # Hand back the draw.
    return out
# Draw by each rule in turn (a sentence is drawn once, by the first rule that picks it),
# then fill the rest at random, so the classifier also sees how sound is usually written about.
draw, taken = [], set()
shares = {"resonance": A.resonance_share, "radiation": A.radiation_share, "simile": A.simile_share}
# How many sentences in the whole pool meet each rule (for the summary and the record).
eligible = {r: sum(c["rules"][r] for c in pool) for r in shares}
for rule, share in shares.items():
    # This rule's sentences not yet drawn,
    items = [c for c in pool if c["rules"][rule] and c["id"] not in taken]
    # spread across texts, labelled with the rule's name.
    got = spread(items, round(n_new * share))
    draw += [dict(c, drawn_by=rule) for c in got]; taken |= {c["id"] for c in got}
# The random rows.
draw += [dict(c, drawn_by="random") for c in spread([c for c in pool if c["id"] not in taken], n_new - len(draw))]
# Shuffle the new rows so the rules are mixed together on the sheet.
rng.shuffle(draw)

# Write the sheet: existing rows first, untouched, then the new rows with empty label columns.
with open(SHEET, "w", encoding="utf-8") as fh:
    # Header row.
    fh.write("\t".join(COLS) + "\n")
    # Your rows, exactly as they were.
    for r in existing.values(): fh.write("\t".join(r) + "\n")
    # The new rows.
    for c in draw: fh.write("\t".join([c["id"], "", "", "", "", "", c["text"], c["drawn_by"], c["sentence"].replace("\t", " ")]) + "\n")

# Summary on screen.
print(f"{len(TEXTS)} texts, {total:,} sentences read, {len(cands):,} candidate sentences about sound.")
print("dropped: " + ", ".join(f"{k} {v:,}" for k, v in sorted(dropped.items())))
print("sentences meeting each rule: " + ", ".join(f"{r} {k:,}" for r, k in eligible.items()))
print(f"sheet: {len(existing)} existing rows kept, {len(draw)} new rows (" +
      ", ".join(f"{r} {sum(d['drawn_by'] == r for d in draw)}" for r in [*shares, "random"]) + f") → {SHEET.relative_to(BASE)}")

# File a record of this run in the archive.
from archive import record_run
# The step, every setting that shaped the result,
record_run("06_sentences", params={"min_words": A.min_words, "max_words": A.max_words, "sample": A.sample, "more": A.more,
           "shares": shares, "near": A.near, "conventional": sorted(CONVENTIONAL), "seed": A.seed, "auditory_words": len(AUDITORY), "cue_words": len(CUES),
           "polysemous_excluded": sorted(POLYSEMOUS)},
           # fingerprints of the manifest and every text read,
           inputs=[CORPUS / "manifest.tsv"] + sorted(TEXTS),
           # fingerprints of the two files written,
           outputs=[OUT / "sentences.tsv", SHEET],
           # the counts,
           stats={"texts": len(TEXTS), "sentences": total, "candidates": len(cands), "dropped": dropped,
                  "sheet_existing": len(existing), "sheet_new": len(draw), "eligible": eligible},
           # and a copy of the sheet as it now stands.
           snapshot=[SHEET])
