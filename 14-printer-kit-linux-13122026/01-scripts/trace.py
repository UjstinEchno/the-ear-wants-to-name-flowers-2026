#!/usr/bin/env python3
"""Trace a word back to the books.

  python3 01-scripts/trace.py murmur              a corpus word: its evidence, texts and contexts
  python3 01-scripts/trace.py slamhear            a printed remix: found in the logs, then each parent traced
  python3 01-scripts/trace.py slamhear --log 05-print-logs/stream-20261125-160000.tsv
"""
# ─────────────────────────────────────────────────────────────────────────────
# TRACE — follow a word back to the books. Read-only: changes no files.
# ─────────────────────────────────────────────────────────────────────────────
#
# Built-in toolkits: the system, command-line options, text patterns.
import sys, argparse, re
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# The provenance look-ups.
from provenance import BASE, LEX, texts, occurrences, evidence

# A word's row from units.tsv (syllables, morphemes, sounds), or nothing if it isn't in the working set.
def units_row(word):
    # Read the table, skipping the header, line by line:
    for l in (LEX / "units.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        # split at tabs;
        c = l.split("\t")
        # found it: hand it back.
        if c[0] == word: return c
    # Not found.
    return None

# Print everything known about one corpus word, optionally indented.
def show_word(w, indent=""):
    # Its evidence from step 2, if it is a candidate.
    ev = evidence().get(w)
    # Its texts, most uses first.
    occ = occurrences().get(w, [])
    # Neither: say so and stop.
    if not ev and not occ:
        print(f"{indent}{w}: not in the candidate list (too rare, a proper noun, or not in the corpus)"); return
    # If there is evidence:
    if ev:
        # list its score, uses and texts, and lift;
        why = [f"score {ev['score']}", f"{ev['freq']} uses in {ev['docs']} texts", f"lift {ev['lift']}"]
        # its seed group, if any;
        if ev["seed_category"]: why.append(f"seed: {ev['seed_category']}")
        # its sound root, if any;
        if ev["root"]: why.append(f"root: {ev['root']}")
        # its onomatopoeic shape score, if not zero;
        if ev["onomatopoeic"] not in ("", "0"): why.append(f"shape {ev['onomatopoeic']}")
        # and print them on one line.
        print(f"{indent}{w} — " + ", ".join(why))
    # Its decomposition, if it is in the working set:
    u = units_row(w)
    # print syllables, morphemes, sounds, and whether the sounds came from the dictionary or the rules.
    if u: print(f"{indent}  syllables {u[2]} | morphemes {u[3]} | phonemes {u[4]} ({u[5]})")
    # Its top five texts:
    for d, c in occ[:5]:
        # look up the text,
        t = texts().get(d, {})
        # print count, short title, and library/file name.
        print(f"{indent}  {c:>5}×  {t.get('title', d)}   [{t.get('folder', '')}/{t.get('file', '')[:60]}]")
    # Say how many more texts there are.
    if len(occ) > 5: print(f"{indent}  … and {len(occ) - 5} more texts")
    # If it has example contexts:
    if ev and ev.get("context"):
        # for each of the first two,
        for ctx in ev["context"].split(" | ")[:2]:
            # separate the text id in [brackets] from the words,
            m = re.match(r"\[(.+?)\] (.*)", ctx)
            # print the words with the text's short title.
            if m: print(f"{indent}  “…{m.group(2)}…”  ({texts().get(m.group(1), {}).get('title', m.group(1))})")

# Find a printed word in the print logs (the newest first, or only the one you name).
def find_in_logs(word, log=None):
    # Which logs to search.
    logs = [Path(log)] if log else sorted((BASE / "05-print-logs").glob("stream-*.tsv"), reverse=True)
    # For each log:
    for p in logs:
        # read its lines;
        lines = p.read_text(encoding="utf-8").splitlines()
        # the column names;
        head = lines[0].split("\t")
        # for each printed word:
        for l in lines[1:]:
            # pair column names with values;
            row = dict(zip(head, l.split("\t")))
            # if it's the word we want, hand back the log and the row.
            if row.get("text") == word: return p, row
    # Not printed in any log.
    return None, None

# Set up the command-line options (shown by --help, with the notes at the top):
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
# the word to trace, and optionally --log to search one particular log.
ap.add_argument("word"); ap.add_argument("--log")
# Read them.
a = ap.parse_args()
# Lowercase the word, since everything is stored lowercase.
w = a.word.lower()
# Look for it in the logs.
logp, row = find_in_logs(w, a.log)
# If it was printed:
if row:
    # say where,
    print(f"“{w}” — printed as word {row['n']} in {logp.name}")
    # whether sampled or remixed, its mode and heat,
    print(f"  {row['kind']}, mode {row['mode']}, heat {row['heat']}")
    # its recipe, if it has one,
    if row.get("recipe"): print(f"  made by: {row['recipe']}")
    # the list of corpus words it came from,
    parents = [p for p in row.get("parents", "").split() if p]
    # how many,
    print(f"  built from {len(parents)} corpus word(s):\n")
    # and trace each of those in turn, with a blank line after each.
    for p in parents: show_word(p, indent="    "); print()
# Never printed:
else:
    # trace it as a corpus word.
    show_word(w)
