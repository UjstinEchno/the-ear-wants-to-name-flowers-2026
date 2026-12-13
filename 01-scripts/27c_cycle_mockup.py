"""Mockup of one staged cycle (9 Dec 2026): runs the staged stream (cycle.py) through the printer's own
Receipt code and writes the bytes in four parts, one per stretch of the cycle (0-80, 80-200, 200-320,
320-400), plus a table of every word with its source and constraint, for 27_receipt_mockup.py to draw.

    python3 01-scripts/27c_cycle_mockup.py --seed 11 --out 12-visuals/receipt-mockup/cycle
"""
import sys, random, argparse, importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("ps", HERE / "05_print_stream.py")
ps = importlib.util.module_from_spec(spec); spec.loader.exec_module(ps)
from cycle import Cycle

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=11); ap.add_argument("--out", default="cycle")
ap.add_argument("--gap", type=int, default=3); ap.add_argument("--air", type=int, default=64)
a = ap.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
SETUP = ps.INIT + ps.LEFT + ps.FONT_A + ps.ESC + b"3" + bytes([30])
cuts = [0, 80, 200, 320, 400]
stream = Cycle(seed=a.seed)
rec = None
rows = ["n\ttext\tsource\tconstraint\tstyle\trecipe"]
for part in range(4):
    f = ps.File(str(out / f"part{part + 1}.bin"))
    if rec is None:
        rec = ps.Receipt(f, "stream", 48, random.Random(f"styles-{a.seed}"), "meaning", ps.Meaning(), gap=a.gap, air=a.air)
    else:
        rec.out = f
    rec.send(SETUP)
    for n in range(cuts[part], cuts[part + 1]):
        t = next(stream)
        style = rec.add(t)
        if getattr(t, "end", False): rec.flush()
        rows.append(f"{n + 1}\t{t.text}\t{getattr(t, 'source', '')}\t{getattr(t, 'constraint', '') or ''}\t{style}\t{t.recipe}")
    rec.flush(); rec.send(ps.FEED(2)); f.close()
(out / "words.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
print("runs:", stream.runs)
