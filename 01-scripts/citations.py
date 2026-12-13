# Citations, bibliography lines, index entries and contents lines: sentences that are about books, not about sound.
# Two tiers (since 4 Dec 2026):
#   strict(s) -> a reason when the pattern is safe enough to remove without asking (checked by hand on a sample);
#   loose(s)  -> a reason when it only might be a citation; these go to a review sheet and stay in unless marked.
# Your own corrections list (99-items-to-remove/00-corrections-running-list-*.tsv) always has the last word.
import re
SMALL = set("a an the and or nor but of in on to for from with by as at vs via into over under about between through upon within without".split())
YEAR = r"(?:1[5-9]|20)\d\d[a-z]?"
R_PUBLISHER = re.compile(r"\([A-Z][A-Za-z .'’&-]+(?:, [A-Z]{2,})?: [^()]{2,90}?,? " + YEAR + r"\)")          # (New York: Dover, 1954)
R_JOURNAL   = re.compile(r"\b\d{1,3} \((?:[A-Z][a-z]+\.? )?(?:\d{1,2} )?(?:[A-Z][a-z]+\.? )?" + YEAR + r"\): ?\d")  # 48 (28 March 1914): 696
R_EDITOR    = re.compile(r"(?:^|[,.;] |\bin )(?:eds?\.|trans\.|ed\. and trans\.) [A-Z]", re.I)              # eds. Brenda…, trans. Alexander…
R_BIBLIO    = re.compile(r"^[A-Z][a-zà-ž'’-]+(?:-[A-Z][a-zà-ž]+)?, [A-Z][a-zà-ž]*\.?(?: [A-Z]\.)*(?:,? and [^,.]{2,40})?\.? (?:[\"“]|\(?" + YEAR + r"\b)")  # Swan, Clifford M. "…
R_SEE       = re.compile(r"^(?:See also\b|Cf\.\s)|^See [A-Z][\w'’-]+,.*\d")
R_TRAIL_NUM = re.compile(r"\s\d{1,4}$")
R_PAGES     = re.compile(r"\b\d{1,4}\s?[–—-]\s?\d{1,4}\.$")
R_YEARBR    = re.compile(r"\(" + YEAR + r"(?:, ?\d+)?\)")
R_EDITEDBY  = re.compile(r"\b(?:edited|translated) by [A-Z]")
R_INITIAL   = re.compile(r"(?:\(\s*|\b)[A-Z]\.$")
R_SURNAME   = re.compile(r"^[A-Z][a-zà-ž'’-]+, [A-Z]")
R_IN_PAGES  = re.compile(r"^In [A-Z].*\b\d{1,4}\s?[–—-]\s?\d{1,4}\.$")                       # In The Glenn Gould Reader, edited by…, 313–28.
R_VOL_PAGES = re.compile(r"\b\d{1,3}(?:\s?\(\d+\))?:\s?\d{1,4}\s?[–—-]\s?\d{1,4}\.$")              # Ecological Informatics 25:14–21.
R_CAPTION   = re.compile(r"\(\d+(?:\.\d+)? x \d+(?:\.\d+)? cm\)|^(?:Reprinted|Courtesy|Photograph|Photo:|Image courtesy)\b")

def _words(s): return re.findall(r"[A-Za-zÀ-ž][\w'’-]*", s)
def title_share(s):
    # Share of the content words (not "of", "the"…) that start with a capital, after the first word.
    ws = [w for w in _words(s)[1:] if w.lower() not in SMALL]
    return (sum(w[0].isupper() for w in ws) / len(ws), len(ws)) if ws else (0.0, 0)
def caps_share(s):
    letters = [c for c in s if c.isalpha()]
    return sum(c.isupper() for c in letters) / len(letters) if letters else 0.0

def strict(s, fiction=False):
    # fiction=True: only the bibliographic patterns; quoted Title-Case lines in novels are dialogue, letters, telegrams.
    s = s.strip()
    if R_PUBLISHER.search(s): return "publisher and year"
    if R_JOURNAL.search(s): return "journal volume and pages"
    if R_EDITOR.search(s): return "eds. / trans."
    if R_BIBLIO.match(s): return "bibliography entry (Surname, First)"
    if R_SEE.match(s): return "see also / cf."
    nums = re.findall(r"(?<![\w.])\d{1,4}(?:[–—-]\d{1,4})?n?\d*\b", s); ws = s.split()
    if len(nums) >= 6 and len(nums) >= 0.2 * len(ws): return "index or contents page"
    if R_IN_PAGES.search(s) or R_VOL_PAGES.search(s): return "pages of a chapter or article"
    if R_CAPTION.search(s): return "caption or credit line"
    if R_SURNAME.match(s) and len(_words(s)) <= 7 and (s.endswith(".") or R_TRAIL_NUM.search(s)): return "index or bibliography fragment"
    if fiction: return ""
    if caps_share(s) > 0.6 and R_TRAIL_NUM.search(s): return "contents line"
    inner = s.strip("\"“”'‘’ .")
    ts, n = title_share(inner)
    quoted = s[:1] in "\"“'‘" and s.rstrip(".")[-1:] in "\"”'’"
    if quoted and n >= 2 and ts >= 0.75 and len(_words(s)) <= 30: return "title in quotes"
    if ":" in s and n >= 3 and ts >= 0.85 and len(_words(s)) <= 22: return "title on its own"
    return ""

def loose(s):
    s = s.strip()
    if R_PAGES.search(s): return "ends in a page range"
    if R_EDITEDBY.search(s): return "edited / translated by"
    if R_INITIAL.search(s): return "cut at an initial"
    if R_SURNAME.match(s): return "starts Surname, Capital"
    ts, n = title_share(s.strip("\"“”'‘’ ."))
    if n >= 3 and ts >= 0.75 and len(_words(s)) <= 25: return "mostly capitalised words"
    return ""
