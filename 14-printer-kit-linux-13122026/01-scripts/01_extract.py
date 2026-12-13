#!/usr/bin/env python3
"""Extract plain text from PDFs (pdftotext) and EPUBs (stdlib) into 02-corpus/.
Writes 02-corpus/manifest.tsv with one row per source document."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — EXTRACTION
# Reads every PDF and EPUB in the folders you name, turns each into a plain-text
# file in 02-corpus/, skips duplicates, and writes a list of what it found.
# Run:  python3 01-scripts/01_extract.py <folder> <folder> <folder>
# Methods shelf (kept apart, never trained on):
#        python3 01-scripts/01_extract.py --out 09-methods <methods folder>
# Lines starting with # are comments: notes for people, ignored by Python.
# ─────────────────────────────────────────────────────────────────────────────

# Load Python's built-in toolkits: files and folders (os), text patterns (re),
# command-line arguments (sys), zip archives (an EPUB is a zip), decoding web
# addresses, fingerprints (hashlib), running other programs (subprocess),
# HTML entities like &amp; (html), and accent/ligature handling (unicodedata).
import os, re, sys, zipfile, urllib.parse, hashlib, subprocess, html, unicodedata
# A ready-made reader that walks through HTML tag by tag (EPUB chapters are HTML).
from html.parser import HTMLParser
# Lets several books be read at the same time, which makes the step faster.
from concurrent.futures import ThreadPoolExecutor
# A convenient way to work with file paths.
from pathlib import Path

# The folders to read, taken from the command line (everything after the script name).
ARGS = sys.argv[1:]
# Where the text files go: the 02-corpus/ folder next to the 01-scripts/ folder,
# unless "--out <folder>" names another one (09-methods for the methods shelf; added 1 Dec 2026).
OUT_NAME = "02-corpus"
if "--out" in ARGS:
    i = ARGS.index("--out"); OUT_NAME = ARGS[i + 1]; del ARGS[i:i + 2]
ROOTS = ARGS
OUT = Path(__file__).resolve().parent.parent / OUT_NAME
# The OCR helper (ocr.py) and the list of PDFs whose text layer is broken (ocr_list.tsv; added 1 Dec 2026).
sys.path.insert(0, str(Path(__file__).parent))
import ocr
OCR_LIST = {}
_ol = Path(__file__).parent / "ocr_list.tsv"
if _ol.exists():
    for _line in _ol.read_text(encoding="utf-8").splitlines()[1:]:
        _c = _line.split("\t")
        if len(_c) >= 4: OCR_LIST[_c[0]] = (_c[2], _c[3])
# What ocr_list.tsv says to do with a file: "ocr", "skip" or "" (nothing). Unzipped-EPUB folders are never listed.
def listed(p):
    return OCR_LIST.get(ocr.sha1(p), ("", ""))[0] if Path(p).is_file() else ""
# Create 02-corpus/ if it doesn't exist yet (and don't complain if it does).
OUT.mkdir(exist_ok=True)

# Make a short, safe, unique ID for a book from its file name.
def slug(p):
    # Turn accented letters into plain ones (é → e) and drop anything that isn't plain ASCII.
    s = unicodedata.normalize("NFKD", Path(p).stem).encode("ascii", "ignore").decode()
    # Replace every run of non-letters/digits with a hyphen, trim hyphens at the ends, keep 60 characters.
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:60]
    # The book's path relative to the folder holding your libraries ("06-SonicMetaphor/x.pdf"),
    # so the same book gets the same id on any computer. (Version 0.1 used the full path,
    # which changes between computers and gave each book a new id: see the decision log.)
    rel = os.path.relpath(str(p), str(Path(ROOTS[0]).parent)).replace("\\", "/")
    # Add 6 characters of a fingerprint of that path, so two similar names never collide.
    return s + "-" + hashlib.md5(rel.encode()).hexdigest()[:6]

# A small HTML reader that keeps the words and throws away the tags.
class Text(HTMLParser):
    # Tags whose contents are never text you'd read (code, styling, page header, title bar).
    SKIP = {"script", "style", "head", "title"}
    # Tags that mark a new block of text (paragraph, heading, list item…): each gets a line break.
    BLOCK = {"p","div","br","li","h1","h2","h3","h4","h5","h6","blockquote","tr","section"}
    # When a reader is made: set up the HTML machinery, an empty list for collected text,
    # and a counter of how deep we are inside tags we're skipping.
    def __init__(self): super().__init__(); self.out=[]; self.skip=0
    # Called at every opening tag, e.g. <p>.
    def handle_starttag(self, t, a):
        # Entering a tag to skip: count one level deeper.
        if t in self.SKIP: self.skip += 1
        # Entering a block: start a new line.
        if t in self.BLOCK: self.out.append("\n")
    # Called at every closing tag, e.g. </p>.
    def handle_endtag(self, t):
        # Leaving a skipped tag: count one level back out.
        if t in self.SKIP and self.skip: self.skip -= 1
        # Leaving a block: end the line.
        if t in self.BLOCK: self.out.append("\n")
    # Called for the text between tags.
    def handle_data(self, d):
        # Keep the text only if we're not inside a skipped tag.
        if not self.skip: self.out.append(d)

# Get the whole text of an EPUB in reading order.
# `read` is a function that returns a file inside the book; `names` lists those files.
def epub_text(read, names):
    # The "package file" (.opf) lists the chapters in order; we haven't found it yet.
    opf = None
    # Every EPUB should have META-INF/container.xml, which says where the package file is.
    if "META-INF/container.xml" in names:
        # Look for full-path="…" in that file to get the package file's location.
        m = re.search(r'full-path="([^"]+)"', read("META-INF/container.xml").decode("utf-8", "ignore"))
        # Use it only if that file really exists in the book.
        if m and m.group(1) in names: opf = m.group(1)
    # If that didn't work, take any .opf file, preferring the shortest path (the least nested).
    if not opf:
        opf = next((n for n in sorted(names, key=len) if n.endswith(".opf")), None)
    # The list of chapter files in reading order, filled in below.
    order = []
    # If we found a package file:
    if opf:
        # Read it as text.
        x = read(opf).decode("utf-8", "ignore")
        # Chapter paths are written relative to the package file's own folder.
        base = os.path.dirname(opf)
        # Build a lookup from each item's id to its file (when id is written before href)…
        man = dict(re.findall(r'<item\b[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', x))
        # …and add the items where href is written before id.
        man.update({i: h for h, i in re.findall(r'<item\b[^>]*?href="([^"]+)"[^>]*?id="([^"]+)"', x)})
        # The "spine" lists item ids in reading order; go through them one by one.
        for idref in re.findall(r'<itemref\b[^>]*?idref="([^"]+)"', x):
            # If the id is in our lookup:
            if idref in man:
                # Turn it into a full path inside the book: undo &amp;-style and %20-style
                # encoding, join it to the package file's folder, tidy it, use forward slashes.
                order.append(os.path.normpath(os.path.join(base, urllib.parse.unquote(html.unescape(man[idref])))).replace("\\", "/"))
    # No reading order found: just take every HTML file in alphabetical order.
    if not order:
        order = sorted(n for n in names if re.search(r"\.x?html?$", n))
    # A helper that reads a list of chapter files and joins their text.
    def collect(order):
        # The text of each chapter.
        parts = []
        # For each chapter file in order:
        for n in order:
            # Skip it if it isn't actually in the book.
            if n not in names: continue
            # Make an HTML reader, feed it the chapter, and keep the text it collected.
            t = Text(); t.feed(read(n).decode("utf-8", "ignore")); parts.append("".join(t.out))
        # Join the chapters with line breaks.
        return "\n".join(parts)
    # Read the book in the order found.
    txt = collect(order)
    # Fewer than 5,000 words means the reading order was probably broken…
    if len(txt.split()) < 5000:            # broken spine: fall back to every html file
        # …so try every HTML file instead, ignoring stray copies in .tmp/ folders.
        alt = collect(sorted(n for n in names if re.search(r"\.x?html?$", n) and ".tmp/" not in n))
        # Keep whichever version found more words.
        if len(alt.split()) > len(txt.split()): txt = alt
    # Hand back the book's text.
    return txt
    # UNREACHABLE: the five lines below come after `return`, so they never run.
    # They are left over from the first version of this function and do nothing.
    parts = []
    for n in order:
        if n not in names: continue
        t = Text(); t.feed(read(n).decode("utf-8", "ignore")); parts.append("".join(t.out))
    return "\n".join(parts)

# Extract one file. Returns (path, text, number of pages, error message).
def extract(p):
    # Treat the name as a path.
    p = Path(p)
    # Anything that goes wrong inside this block is caught below instead of stopping the run.
    try:
        # PDF files:
        if p.suffix.lower() == ".pdf":
            # Listed in ocr_list.tsv (found by its fingerprint, so renaming doesn't matter)?
            action = listed(p)
            # "skip": a second copy of a book read elsewhere; leave it out.
            if action == "skip": return (p, "", 0, "")
            # Run the pdftotext program; "-" means "give me the text directly"; give up after 170 s.
            r = subprocess.run(["pdftotext", "-enc", "UTF-8", str(p), "-"], capture_output=True, timeout=170)
            # Its output as text (any unreadable bytes are ignored).
            txt = r.stdout.decode("utf-8", "ignore")
            # "ocr": the text layer is broken, so read the page images instead (cached by ocr.py).
            if action == "ocr": txt = ocr.ocr_pdf(p)
            # "columns": side-by-side columns come out braided, so read them one at a time (columns.py, 2 Dec 2026).
            if action == "columns":
                import columns; txt = columns.pdf_text(p)
            # pdftotext puts a form-feed character (\f) at each page end, so counting them counts pages.
            pages = txt.count("\f") or 1
            # A toolkit for checking whether a program is installed.
            import shutil
            # Fewer than 40 words per page means a scan with no text layer; if OCR is installed, read it by OCR.
            if len(re.findall(r"[A-Za-z]+", txt)) / pages < 40 and shutil.which("tesseract"):
                txt = ocr.ocr_pdf(p)
        # A folder ending in .epub is an EPUB that has been unzipped:
        elif p.is_dir():                      # unpacked .epub folder
            # List every file inside it, as paths relative to the folder.
            names = {str(f.relative_to(p)).replace("\\", "/") for f in p.rglob("*") if f.is_file()}
            # Read it as an EPUB (files are read straight from disk); EPUBs have no pages.
            txt = epub_text(lambda n: (p / n).read_bytes(), names); pages = 0
        # Anything else is a normal (zipped) EPUB:
        else:
            # Open the zip and list the files inside.
            z = zipfile.ZipFile(p); names = set(z.namelist())
            # Read it as an EPUB (files are read from the zip); EPUBs have no pages.
            txt = epub_text(z.read, names); pages = 0
        # Remove typesetting slug lines that some PDFs print in every page footer,
        # e.g. "Acoustic Territories.indb 23" (an InDesign file name and page number). Page breaks are kept.
        txt = re.sub(r"(?m)^(\f?)[^\n\f]{0,120}\.indb\s+\d+[^\n]*$", r"\1", txt)
    # If anything failed, report the error instead of the text.
    except Exception as e:
        return (p, None, 0, f"error: {e}")
    # Success: the path, its text, its page count, and no error.
    return (p, txt, pages, "")

# A fingerprint of a text's content, used to spot the same book held twice.
def norm_key(txt):
    # All words of 4 or more letters, lowercased.
    w = re.findall(r"[a-z]{4,}", txt.lower())
    # Long texts: use words 2,000–6,000 (past the front matter). Short ones: everything after word 200.
    w = w[2000:6000] if len(w) > 6000 else w[200:]
    # Fingerprint those words; too few words (≤ 500) to be sure → no fingerprint.
    return hashlib.md5(" ".join(w).encode()).hexdigest() if len(w) > 500 else None

# Find all the books.
docs = []
# For each folder you named:
for root in ROOTS:
    # Walk through it and all its subfolders.
    for dp, dn, fn in os.walk(root):
        # Never look inside this project's own folder (its archive and outputs are not books).
        dn[:] = [d for d in dn if Path(dp, d).resolve() != OUT.parent]
        # A folder whose name ends in .epub is an unzipped book:
        if dp.endswith(".epub"):              # unpacked epub dir: take whole thing, don't descend
            # Add it as one book, and don't look inside it for more files.
            docs.append(dp); dn[:] = []; continue
        # For each file in this folder:
        for f in fn:
            # Keep PDFs and EPUBs.
            if f.lower().endswith((".pdf", ".epub")): docs.append(os.path.join(dp, f))

# Fingerprints seen so far, each pointing at the first book that had it.
seen = {}
# One row per book for the manifest.
rows = []
# The ids of the text files this run writes.
written = set()
# Use 8 workers to extract books in parallel…
with ThreadPoolExecutor(8) as ex:
    # …and go through the results in alphabetical order of path.
    for p, txt, pages, err in ex.map(extract, sorted(docs)):
        # Which of your libraries the book is in (its top folder).
        folder = Path(p).relative_to(Path(ROOTS[0]).parent).parts[0]
        # Skipped by ocr_list.tsv: listed as a duplicate, with no text file.
        if txt == "" and listed(p) == "skip":
            rows.append((slug(p), folder, Path(p).name, 0, 0, "duplicate: second copy, skipped by ocr_list.tsv", "")); continue
        # Extraction failed: record the error and move on.
        if txt is None:
            rows.append((slug(p), folder, Path(p).name, 0, 0, "", err)); continue
        # Count words (runs of letters).
        words = len(re.findall(r"[A-Za-z]+", txt))
        # A note for the manifest, empty unless something is worth saying.
        note = ""
        # Still under 40 words per page (e.g. OCR not installed): flag as a likely scan.
        if pages and words / pages < 40: note = "likely scanned (little text)"
        # Read by OCR because ocr_list.tsv says its text layer is broken.
        elif listed(p) == "ocr": note = "re-OCR'd: broken text layer (ocr_list.tsv)"
        # DOES NOTHING: "and False" means this condition can never be true. Leftover; harmless.
        elif pages and "\f" in txt and False: pass
        # Fingerprint this book.
        k = norm_key(txt)
        # Seen that fingerprint before: it's a duplicate of an earlier book.
        if k and k in seen: note = f"duplicate of {seen[k]}"
        # New fingerprint: remember which book has it.
        elif k: seen[k] = slug(p)
        # Duplicates are listed in the manifest but get no text file.
        if not note.startswith("duplicate"):
            # Save the text as 02-corpus/<id>.txt.
            (OUT / (slug(p) + ".txt")).write_text(txt, encoding="utf-8")
            # Remember that this run wrote it.
            written.add(slug(p))
        # Add the book's row: id, library, file name, pages, words, note, error.
        rows.append((slug(p), folder, Path(p).name, pages, words, note, err))

# Write the manifest: a tab-separated table you can open in any spreadsheet.
with open(OUT / "manifest.tsv", "w", encoding="utf-8") as f:
    # The header row.
    f.write("id\tfolder\tfile\tpages\twords\tnote\terror\n")
    # One line per book, values separated by tabs.
    for r in rows: f.write("\t".join(map(str, r)) + "\n")
# Text files left by earlier runs that this run did not write (old ids, books since removed)
# would be read twice by step 2. Move them aside into 02-corpus/_superseded/. Nothing is deleted.
moved = 0
# For each text file in 02-corpus/:
for f in sorted(OUT.glob("*.txt")):
    # Written by this run: keep it.
    if f.stem in written: continue
    # Otherwise make the _superseded folder if needed,
    (OUT / "_superseded").mkdir(exist_ok=True)
    # pick a name there that isn't taken (adding -2, -3… if necessary),
    dest, k = OUT / "_superseded" / f.name, 2
    while dest.exists(): dest = OUT / "_superseded" / f"{f.stem}-{k}.txt"; k += 1
    # move the file, and count it.
    f.rename(dest); moved += 1
# Say how many books were found.
print(len(rows), "documents")
# Say how many stray files were moved aside, if any.
if moved: print(moved, f"text files from earlier runs moved to {OUT_NAME}/_superseded/")
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# Load the function that files a record of this run in 06-archive/.
from archive import record_run
# File the record: the step's name, which folders were read,
record_run("01_extract", params={"roots": ROOTS, "out": OUT_NAME},
           # fingerprints of every book read (unzipped-EPUB folders are skipped here),
           inputs=[d for d in docs if Path(d).is_file()],
           # fingerprints of the manifest and every text file written,
           outputs=[OUT / "manifest.tsv"] + sorted(OUT.glob("*.txt")),
           # counts: books found, books kept,
           stats={"documents": len(rows), "kept": sum(1 for r in rows if not str(r[5]).startswith("duplicate")),
                  # files moved aside to 02-corpus/_superseded/,
                  "superseded_moved": moved,
                  # and duplicates skipped,
                  "duplicates": sum(1 for r in rows if str(r[5]).startswith("duplicate"))},
           # and a copy of the manifest itself.
           snapshot=[OUT / "manifest.tsv"])
