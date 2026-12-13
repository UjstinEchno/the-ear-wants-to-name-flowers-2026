"""Read multi-column PDF pages in the right order (2 Dec 2026).
pdftotext's normal mode interleaves the lines of side-by-side columns in some PDFs (journal articles,
exhibition catalogues), so sentences come out braided: "the implemendo they work how can they…".
With -layout, pdftotext keeps each column at its own place on the line. This module finds the empty
vertical strips between columns (gutters) on each page and reads column 1 top to bottom, then column 2…
Used by 01_extract.py for PDFs listed in ocr_list.tsv with the action "columns"."""
import re, subprocess

def split_page(page, min_gap=2):
    lines = page.split("\n")
    body = [l for l in lines if l.strip()]
    if len(body) < 8: return "\n".join(l.strip() for l in lines)
    width = max(len(l) for l in lines)
    occ = [0] * width
    for l in body:
        for i, ch in enumerate(l):
            if ch != " ": occ[i] += 1
    low = max(1, int(0.12 * len(body)))        # a strip crossed by at most 12% of lines (headings, footnotes)
    filled = [i for i in range(width) if occ[i] > low]
    if not filled: return page
    cuts, i, end = [], filled[0], filled[-1]
    while i < end:
        if occ[i] <= low:
            j = i
            while j < end and occ[j] <= low: j += 1
            left, right = sum(occ[:i]), sum(occ[j:])
            # a real gutter: wide enough, with plenty of text on both sides
            if j - i >= min_gap and left > 0.15 * sum(occ) and right > 0.15 * sum(occ):
                cuts.append((i + j) // 2)
            i = j
        else: i += 1
    if not cuts: return "\n".join(l.strip() for l in lines)
    bounds = [0] + cuts + [width + 1]
    cols = [[] for _ in range(len(bounds) - 1)]
    for l in lines:
        for k in range(len(cols)):
            cols[k].append(l[bounds[k]:bounds[k + 1]].strip())
    out = "\n\n".join("\n".join(c) for c in cols)
    return re.sub(r"\n{3,}", "\n\n", out)

def pdf_text(path):
    """The PDF's text, columns read in order; pages separated by form feeds like pdftotext."""
    r = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(path), "-"], capture_output=True, timeout=170)
    t = r.stdout.decode("utf-8", "ignore")
    return "\f".join(split_page(p) for p in t.split("\f"))
