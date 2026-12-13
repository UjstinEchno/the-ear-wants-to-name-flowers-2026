#!/usr/bin/env python3
"""The automatic choice of working-set words, shared by step 2 (to show it in the word sheet) and step 3 (to use it)."""
# ─────────────────────────────────────────────────────────────────────────────
# AUTOMATIC PICK (moved here from step 3 on 1 Dec 2026, so both steps use the same rule)
# A candidate word is picked automatically if it is made only of letters (and hyphens) and
#   - it is a seed word (seeds.py),                        why = "seed"
#   - or it contains a sound root (phon-, aur-, acous-…),   why = "sound root"
#   - or it sits near sound talk 3+ times more often than chance, in 4+ texts,
#                                                           why = "near sound talk"
# The first `top` such words, in score order, are taken.
# ─────────────────────────────────────────────────────────────────────────────
import re

# Why a candidate qualifies, or "" if it doesn't. c is a row of candidates.tsv:
# c[0] word, c[3] number of texts, c[4] lift, c[5] seed group, c[6] root.
def why(c):
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", c[0]): return ""
    if c[5]: return "seed"
    if c[6]: return "sound root"
    if float(c[4]) >= 3 and int(c[3]) >= 4: return "near sound talk"
    return ""

# The automatic pick: a dict word -> why, for the first `top` qualifying candidates (rows already in score order).
def auto_pick(cands, top=1200):
    out = {}
    for c in cands:
        r = why(c)
        if r: out[c[0]] = r
        if len(out) >= top: break
    return out
