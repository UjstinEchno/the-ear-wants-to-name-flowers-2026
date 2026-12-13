#!/usr/bin/env python3
"""
02-printer-palette — The Ear Wants to Name Flowers
The chosen palette (25.11.2026), picked from the specimen sheet.
Every later script draws its styles from PALETTE below.

Usage (same connection options as the specimen script, which must sit in the same folder):
  python3 02-printer-palette-claude-25112026.py            # build + archive only
  python3 02-printer-palette-claude-25112026.py --usb      # print the palette sheet over USB
"""
import datetime
import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "specimen", HERE / "01-printer-specimen-claude-25112026.py")
sp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sp)

# name -> (switch on, switch off). Off always returns to plain 1x1, font A, no effects.
PALETTE = {
    "reverse":         (sp.reverse(1),       sp.reverse(0)),
    "underline-thick": (sp.underline(2),     sp.underline(0)),
    "size-1x2":        (sp.size(1, 2),       sp.size(1, 1)),
    "size-3x3":        (sp.size(3, 3),       sp.size(1, 1)),
    "size-1x4":        (sp.size(1, 4),       sp.size(1, 1)),
    "size-4x1":        (sp.size(4, 1),       sp.size(1, 1)),
    "upside-down":     (sp.upside_down(1),   sp.upside_down(0)),
    "spacing-0":       (sp.char_spacing(0),  sp.char_spacing(0)),   # the plain baseline
    "spacing-24":      (sp.char_spacing(24), sp.char_spacing(0)),
}


def styled(word, *styles):
    """Bytes for one line of `word` in one or more palette styles (styles can stack)."""
    on = b"".join(PALETTE[s][0] for s in styles)
    off = b"".join(PALETTE[s][1] for s in reversed(styles))
    return on + sp.text(word) + off


def build(word="hiss"):
    job = [("init", sp.init())]
    add = lambda label, b: job.append((label, b))
    add("header", sp.align(1) + sp.text("PALETTE " + datetime.date.today().strftime("%d.%m.%Y")) + sp.align(0))
    add("gap", sp.feed_lines(1))
    for name in PALETTE:
        add(f"label {name}", sp.font(True) + sp.text(name) + sp.font(False))   # small font B label
        add(name, styled(word, name))
    add("feed", sp.feed_lines(3))
    add("cut", sp.cut(3))
    return job


if __name__ == "__main__":
    sp.JOB_NAME = "palette"
    sp.build = build          # reuse the specimen script's archive + USB/Ethernet sending
    sys.argv[0] = "palette"
    sp.main()
