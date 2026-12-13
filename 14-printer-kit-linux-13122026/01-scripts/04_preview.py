#!/usr/bin/env python3
"""Print the word stream to the terminal (no printer needed).
  python3 01-scripts/04_preview.py -n 80 --seed 1 --annotate"""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 (preview) — shows the word stream in the Terminal, without a printer.
# The stream itself is made in remix.py; this only displays it.
# ─────────────────────────────────────────────────────────────────────────────
#
# Built-in toolkits: the system and command-line options.
import sys, argparse
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# Load the word stream. (MODE_WORD is loaded but not used here; harmless.)
from remix import Stream, MODE_WORD
# Set up the command-line options:
ap = argparse.ArgumentParser()
# -n: how many words to show (default 60);
ap.add_argument("-n", type=int, default=60)
# --seed: a number that fixes every random choice, so the same seed gives the same stream;
ap.add_argument("--seed", type=int)
# --cycle: words per heat cycle (default 400);
ap.add_argument("--cycle", type=int, default=400, help="words per heat cycle")
# --phase: words per tetrad mode (default 40);
ap.add_argument("--phase", type=int, default=40, help="words per tetrad mode")
# --annotate: also show how each word was made.
ap.add_argument("--annotate", action="store_true")
# --walk: chance the next word is a neighbour of the last (0 = off).
ap.add_argument("--walk", type=float, default=0.6, help="chance the next word is a neighbour of the last (0 = off)")
# Read the options you typed.
a = ap.parse_args()
# Start a stream with those settings.
s = Stream(seed=a.seed, cycle=a.cycle, phase=a.phase, walk=a.walk)
# Repeat n times:
for _ in range(a.n):
    # get the next word;
    t = next(s)
    # if annotating,
    if a.annotate:
        # show the word, sampled/remixed, mode, heat, and its recipe, in aligned columns;
        print(f"{t.text:28} {t.kind:8} {t.mode:10} heat {t.heat:.2f}  {t.recipe}")
    # otherwise
    else:
        # show just the word.
        print(t.text)
