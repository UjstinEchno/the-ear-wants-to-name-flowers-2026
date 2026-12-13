#!/usr/bin/env python3
"""Read a PDF by OCR (Tesseract) instead of trusting its text layer, and cache the result.
Used by step 1 for scans with no text, and for books listed in ocr_list.tsv (a text layer that exists but is broken)."""
# ─────────────────────────────────────────────────────────────────────────────
# OCR HELPER (added 1 Dec 2026)
# Some PDFs carry a bad text layer: words split apart ("w orld", "m ight"), or
# letters missing ("ound" for "sound"). The printed page is fine, so this reads
# the page images again with Tesseract. Results are cached by the file's
# fingerprint (sha1), so a rename doesn't matter and a rerun takes seconds.
# Run ahead of step 1 (slow, about 1 s per page):
#        python3 01-scripts/ocr.py [--budget 150] <pdf> <pdf> …   (repeat until every book says done)
# ─────────────────────────────────────────────────────────────────────────────

# Built-in toolkits: files, fingerprints, running programs, temporary folders, parallel work, system.
import os, hashlib, subprocess, tempfile, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Where finished OCR texts are kept: 02-corpus/_ocr/<sha1>.txt (never read as corpus texts).
CACHE = Path(__file__).resolve().parent.parent / "02-corpus" / "_ocr"
# Image resolution for OCR. 300 dpi matches most book scans.
DPI = 300

# The file's fingerprint: the same file gives the same sha1 whatever it is called.
def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""): h.update(block)
    return h.hexdigest()

# How many pages the PDF has (from pdfinfo).
def pages(p):
    out = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith("Pages:"): return int(line.split()[1])
    return 0

# OCR one page: render it as a greyscale image, then read it with Tesseract.
def one_page(p, n, td):
    stem = f"{td}/p{n:05d}"
    subprocess.run(["pdftoppm", "-r", str(DPI), "-gray", "-f", str(n), "-l", str(n), "-singlefile", str(p), stem],
                   capture_output=True, timeout=300)
    # OMP_THREAD_LIMIT=1: one thread per page, several pages at once (much faster than Tesseract's own threading).
    env = dict(os.environ, OMP_THREAD_LIMIT="1")
    # "--psm 3" = find the page layout automatically.
    r = subprocess.run(["tesseract", stem + ".pgm", "-", "--psm", "3"], capture_output=True, env=env, timeout=600)
    Path(stem + ".pgm").unlink(missing_ok=True)
    return r.stdout.decode("utf-8", "ignore")

# The whole PDF as text, pages separated by form-feeds (as pdftotext gives). Uses the cache if it can.
# Each page is saved as soon as it is read (02-corpus/_ocr/<sha1>/p00001.txt …), so a long book can be
# done in several sittings: with a time budget, it stops after that many seconds and returns None.
def ocr_pdf(p, workers=4, budget=None):
    import time
    CACHE.mkdir(parents=True, exist_ok=True)
    key = sha1(p); out = CACHE / (key + ".txt")
    if out.exists(): return out.read_text(encoding="utf-8")
    pdir = CACHE / key; pdir.mkdir(exist_ok=True)
    n = pages(p); todo = [i for i in range(1, n + 1) if not (pdir / f"p{i:05d}.txt").exists()]
    start = time.time()
    def work(i, td):
        if budget and time.time() - start > budget: return
        t = one_page(p, i, td)
        tmp = pdir / f"p{i:05d}.part"; tmp.write_text(t, encoding="utf-8"); tmp.rename(pdir / f"p{i:05d}.txt")
    with tempfile.TemporaryDirectory() as td, ThreadPoolExecutor(workers) as ex:
        list(ex.map(lambda i: work(i, td), todo))
    done = [pdir / f"p{i:05d}.txt" for i in range(1, n + 1)]
    if not all(f.exists() for f in done): return None
    txt = "\f".join(f.read_text(encoding="utf-8") for f in done) + "\f"
    tmp = out.with_suffix(".part"); tmp.write_text(txt, encoding="utf-8"); tmp.rename(out)
    return txt

# Run directly: OCR every PDF named on the command line, filling the cache.
# "--budget 150" stops after about 150 seconds; run it again to carry on where it left off.
if __name__ == "__main__":
    import time
    args = sys.argv[1:]; budget = None
    if "--budget" in args:
        i = args.index("--budget"); budget = float(args[i + 1]); del args[i:i + 2]
    start = time.time()
    for a in args:
        left = None if budget is None else budget - (time.time() - start)
        if left is not None and left <= 0: print("time budget used; run again to continue"); break
        t = ocr_pdf(a, budget=left)
        key = sha1(a); got = len(list((CACHE / key).glob("p*.txt"))) if (CACHE / key).exists() else 0
        if t is None: print(f"{Path(a).name}: {got}/{pages(a)} pages so far (run again to continue)", flush=True)
        else: print(f"{Path(a).name}: done, {len(t.split())} words", flush=True)
