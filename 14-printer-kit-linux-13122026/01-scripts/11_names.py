#!/usr/bin/env python3
"""Step 11: find person and place names in the corpus, for replacement before training (doc 04, §11, step 3)."""
# ─────────────────────────────────────────────────────────────────────────────
# NAMES (added 1 Dec 2026)
# Why: after lowercasing, a novel's hero swamps the ordinary word (Powys's Wolf Solent: "wolf" 1,582 times,
# 94% of them in that one book), and it drowns the animal and the acoustic term "wolf tone". Names also pile
# up inside single books (bursty), so they make the bootstrap unstable. Before training, person names become
# <person> and place names <place>.
#
# How: a name tagger (spaCy, the small English model) reads every book and marks people (PERSON) and places
# (GPE: countries and cities; LOC: other places). The results are pooled into one review sheet,
#   03-lexicon/names_review.tsv
# with one row per name as written ("John Cage", "Cage", "Paris"). Columns:
#   decision    replace / keep / check / expand. Fill in the "check" rows with replace or keep; you can change any row.
#               expand: an acronym the books spell out is swapped for its words ("SPL" → "sound pressure level"),
#               from 03-lexicon/acronyms.tsv (made by 13_acronyms.py).
#   kind        what it becomes. You can change it (NJ → <place>, WAV → <format>): a kind changed by hand is kept.
#   claude      Claude's suggestion for the "check" rows (first pass, 2 Dec 2026). Kept when the sheet is rebuilt.
#   name, kind  the name and what it becomes: <person>, <character> (names that live in the novels), <place>
#               (places, buildings, venues), <org> (organisations) or <event> (events and eras)
#   tagged      how many times the tagger marked it as a name
#   capitals    how many times it appears with this capitalisation at all (tagged or not)
#   lowercase   how many times its lowercase form appears ("wolf", "echo", "bloom", "cage")
#   books       the books that use it most
#   example     one place where it was tagged
# A name is marked "keep" when its lowercase form is more common than the capitalised one: the tagger was
# fooled by a heading or a capitalised concept (Sound, Being, Mind). It is marked "check" when its lowercase
# form is also a real word in the library (in the seeds, in your label sheet, or used 10+ times): Wolf, Cage,
# Pound, Bell. Fill those in with replace or keep. The tagger misses many uses of a name it knows (in Wolf Solent it marks
# "Christie" only 34 times out of 320), so once a name is found, every use with that capitalisation is
# replaced, not only the tagged ones. Names tagged fewer than 5 times are left out: the vocabulary cutoff (5–10) drops them anyway.
#
# Nothing in 02-corpus is changed. The corpus stays readable text, because other steps quote it (labels,
# examples, Zotero highlights). The replacement happens when step 4 builds the training text: it uses the
# replace rows of this sheet, longest names first, matching the capitalisation exactly.
# If the sheet already has decisions, a new run keeps them for names it lists again.
#
# Run:   python3 01-scripts/11_names.py
# The tagger's results for the current corpus are cached, so a rerun takes seconds and doesn't need spaCy.
# After the corpus changes it reads every book again (about 10 minutes), and needs spaCy, once:
#         pip3 install spacy && python3 -m spacy download en_core_web_sm
# ─────────────────────────────────────────────────────────────────────────────
import sys, re, collections, csv, argparse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--base", default=str(BASE), help="project folder (default: this script's project)")
ap.add_argument("--procs", type=int, default=2, help="processes for the tagger")
ap.add_argument("--only", default="", help="only books whose id contains this (for a test)")
A = ap.parse_args()
BASE = Path(A.base)
CORPUS, LEX = BASE / "02-corpus", BASE / "03-lexicon"
SHEET = LEX / "names_review.tsv"
sys.path.insert(0, str(BASE / "01-scripts"))

# Added 2 Dec 2026 (Justin: new words should come from sound language; organisations, events and eras, and named
# buildings and venues are the world's filing system, not that): ORG → <org>, EVENT → <event>, FAC → <place>.
KIND = {"PERSON": "<person>", "GPE": "<place>", "LOC": "<place>", "FAC": "<place>", "ORG": "<org>", "EVENT": "<event>"}
KINDS_V = 2   # bump when KIND changes, so the cached tagger results are rebuilt

# Rules agreed 2 Dec 2026 (Justin: "we are trying to be as specific as possible"). These stay words, not names:
#   myth figures   sound figures as much as names: Echo, Narcissus, Orpheus, the Sirens…
#   peoples        cultures whose listening the books describe: Kaluli (Feld), Kwakiutl, Navajo…
#   idea-adjectives  a thinker turned into an idea: Cartesian, Leibnizian, Homeric, Gibsonian…
#   instruments    named after their inventor: Theremin
# (Place-adjectives such as Atlantic and Mediterranean stay <place>.)
MYTH = set("""Echo Narcissus Orpheus Eurydice Sirens Siren Pan Hermes Apollo Dionysus Muses Muse Odysseus Ulysses Marsyas
              Orphic Orphism Prometheus Philomela Procne Tiresias Medusa Psyche Eros Zeus""".split())
PEOPLES = set("""Kaluli Ojibwa Eskimo Berber Berbers Yoruba Navajo Kwakiutl Zuni Pintupi Dogon Hopi Inuit Balinese Javanese
                 Iatmul Maori Māori Temiar Kpelle Tukano Nuer Dinka Azande Trobriand Trobrianders Walbiri Warlpiri Cree Sioux
                 Lakota Apache Mohawk Iroquois Bedouin Wolof Ashanti Igbo Hausa Zulu Xhosa Shona Mbuti""".split())
IDEA_ADJ = set("""Cartesian Apollonian Dionysian Leibnizian Machiavellian Gibsonian Homeric Miltonic Neolithic Neoplatonism
                  Judaism Hebraic Eurocentric Orthophonic Romantic Kantian Hegelian Freudian Deleuzian Cagean Pythagorean
                  Aristotelian Darwinian Husserlian Heideggerian Nietzschean Derridean Pavlovian Newtonian Emersonian
                  Schenkerian Wagnerian Platonic Socratic Spinozist Bergsonian Lacanian Marxian Saussurean""".split())
INSTRUMENTS = {"Theremin", "Dolby", "Moog", "Hammond", "Wurlitzer", "Steinway",
               # sound technologies known by a brand, which the books use as words for sound (added 2 Dec 2026)
               "Muzak", "Vitaphone", "Movietone", "Walkman", "Victrola", "Dictaphone", "Sensurround", "Vocoder",
               "Telharmonium", "Mellotron", "Ondes", "Sonovox", "Photophone", "Kinetophone", "Cinerama"}
def rule(n):
    if n in MYTH: return "myth figure: kept as a word"
    if n in PEOPLES: return "a people: kept as a word"
    if n in IDEA_ADJ: return "an idea made from a name: kept as a word"
    if n in INSTRUMENTS: return "an instrument or device named after its maker: kept as a word"
    return ""

# Fiction: a name whose tagged uses are mostly (80%+) in the novels becomes <character>, not <person>, so
# Powys's and Woolf's characters don't share a token with theorists. Genres come from 02-corpus/fields.tsv.
FICTION = set()
if (BASE / "02-corpus" / "fields.tsv").exists():
    FICTION = {r["id"] for r in csv.DictReader(open(BASE / "02-corpus" / "fields.tsv", encoding="utf-8"), delimiter="\t")
               if r.get("genre", "").lower() == "fiction"}
MIN_TAGGED = 5

# Same unwrapping as the rest of the pipeline: re-join words hyphenated across lines, keep paragraphs.
def paragraphs(t):
    t = t.replace("\f", "\n\n")
    t = re.sub(r"(\w)[-­]\s*\n\s*(\w)", r"\1\2", t)
    for p in re.split(r"\n\s*\n+", t):
        p = re.sub(r"\s*\n\s*", " ", p).strip()
        if p: yield p

# Batches of paragraphs of up to about 20,000 characters, labelled with their book.
def batches(texts):
    for book, t in texts:
        buf, n = [], 0
        for p in paragraphs(t):
            buf.append(p); n += len(p)
            if n > 20000: yield "\n\n".join(buf), book; buf, n = [], 0
        if buf: yield "\n\n".join(buf), book

books = sorted(p for p in CORPUS.glob("*.txt") if A.only in p.stem)
texts = [(p.stem, p.read_text(encoding="utf-8")) for p in books]
# The tagger's findings are cached (03-lexicon/_names_tagged.json), keyed by the corpus texts, so changing
# the review rules doesn't mean reading every book again.
import json, hashlib
stamp = hashlib.sha1("".join(t for _, t in texts).encode("utf-8")).hexdigest()
CACHE = LEX / "_names_tagged.json"
tagged = collections.Counter(); kinds = collections.defaultdict(collections.Counter)
per_book = collections.defaultdict(collections.Counter); example = {}
cached = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
if cached.get("stamp") == stamp and cached.get("kinds_v") == KINDS_V:
    tagged.update(cached["tagged"]); example = cached["example"]
    for n, d in cached["kinds"].items(): kinds[n].update(d)
    for n, d in cached["per_book"].items(): per_book[n].update(d)
if not (cached.get("stamp") == stamp and cached.get("kinds_v") == KINDS_V):
    # Only needed when the corpus has changed since the last run.
    import spacy
    nlp = spacy.load("en_core_web_sm", disable=["parser", "lemmatizer", "tagger", "attribute_ruler", "senter"])
for doc, book in ([] if (cached.get("stamp") == stamp and cached.get("kinds_v") == KINDS_V) else nlp.pipe(batches(texts), as_tuples=True, n_process=A.procs, batch_size=4)):
    for e in doc.ents:
        if e.label_ not in KIND: continue
        name = re.sub(r"[’']s$", "", e.text.strip(" .,;:“”\"'()[]")).strip()
        # Names only: starts with a capital, made of letters (with hyphens, apostrophes, dots, spaces).
        if not re.fullmatch(r"[A-ZÀ-Þ][\w’'.\- ]*", name) or len(name) < 2 or name.isupper() and len(name) > 3: continue
        tagged[name] += 1; kinds[name][e.label_] += 1; per_book[name][book] += 1
        if name not in example:
            s = doc.text[max(0, e.start_char - 70): e.end_char + 70].replace("\n", " ")
            example[name] = s.strip()
    print(f"\r{book[:50]:50}", end="", file=sys.stderr, flush=True)
print(file=sys.stderr)
if not (cached.get("stamp") == stamp and cached.get("kinds_v") == KINDS_V):
    LEX.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({"stamp": stamp, "kinds_v": KINDS_V, "tagged": tagged, "kinds": kinds, "per_book": per_book, "example": example},
                                ensure_ascii=False), encoding="utf-8")

# Counts of each name with exactly this capitalisation, and of its lowercase form, across the corpus.
keep = [n for n, c in tagged.items() if c >= MIN_TAGGED]
full = " ".join(" ".join(paragraphs(t)) for _, t in texts)
words = collections.Counter(re.findall(r"[A-Za-zÀ-ÿ]+(?:['’-][A-Za-zÀ-ÿ]+)*", full))
multi = sorted((n for n in keep if " " in n or n not in words), key=len, reverse=True)
mcount = collections.Counter()
for i in range(0, len(multi), 300):
    pat = re.compile(r"(?<![\w’'-])(" + "|".join(re.escape(n) for n in multi[i:i+300]) + r")(?![\w’'-])")
    for m in pat.finditer(full): mcount[m.group(1)] += 1
def count_exact(n):
    return words[n] if " " not in n and n in words else mcount[n]

# Words the project cares about: seeds and the label sheet.
known = set()
try:
    import seeds
    for v in seeds.SEEDS.values(): known |= set(v.split() if isinstance(v, str) else v)
except Exception: pass
if (LEX / "labels.tsv").exists():
    known |= {r["word"] for r in csv.DictReader(open(LEX / "labels.tsv", encoding="utf-8"), delimiter="\t")}

old = {}
if SHEET.exists():
    # QUOTE_NONE: a straight quote mark in an example must not join rows together.
    prev = list(csv.DictReader(open(SHEET, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    old = {r["name"]: r["decision"] for r in prev}
    old_note = {r["name"]: r.get("claude", "") for r in prev}
    old_kind = {r["name"]: r["kind"] for r in prev}
else: old_note, old_kind = {}, {}
# Kinds set by hand (Justin, 2 Dec 2026: NJ, CT, CA → <place>, WAV → <format>) are kept: a kind in the sheet that
# differs from what this script computed last time was changed by a person.
AUTO = LEX / "_names_kinds_auto.json"
auto_before = json.loads(AUTO.read_text(encoding="utf-8")) if AUTO.exists() else {}
auto_now = {}

# Person or place. The small model often calls an unfamiliar surname a place (Gerda: 415 "place" tags, 165
# "person"), so the vote is helped by stronger clues, in this order:
#   a title in the name ("Mr Valley", "Mrs Otter")                         → person
#   the last word of full names tagged as people or titled, often enough (a tenth of its own uses or more):
#   "John Cage" → Cage, "Wallace Sabine" → Sabine, "Mr Valley" → Valley      → person
#   tagged as a place 85%+ of the time (Paris, Bali, Berlin)                 → place
#   at least a quarter of its own tags say person                          → person
#   otherwise the majority of its tags
HON = re.compile(r"^(?:Mr|Mrs|Ms|Miss|Dr|Professor|Prof|Sir|Lord|Lady|Madame|Mme|Monsieur|Saint|St)\.?\s")
surname = collections.Counter()
for m, c in tagged.items():
    # full names tagged as people, and anything with a title ("Mr Valley" makes Valley a surname)
    if " " in m and (kinds[m]["PERSON"] >= 0.5 * c or HON.match(m)): surname[m.split()[-1]] += c
# Corrections where the clues still get it wrong (add to these by hand).
KIND_FIX = {"Java": "<place>", "Weymouth": "<place>", "Ramsgard": "<place>", "Blacksod": "<place>", "Dorset": "<place>",
            "Pythagoras": "<person>"}
def person_or_place(n):
    if n in KIND_FIX: return KIND_FIX[n]
    k = kinds[n]; total = sum(k.values())
    if HON.match(n): return "<person>"
    if surname[n] >= max(3, 0.1 * total): return "<person>"                # Sabine (Wallace Sabine), Cage, Valley
    if k["GPE"] + k["LOC"] + k["FAC"] >= 0.85 * total: return "<place>"     # Paris, Bali, Berlin, Carnegie Hall
    if k["PERSON"] >= 0.25 * total: return "<person>"
    if k["ORG"] + k["EVENT"] == 0:
        return "<place>" if k["GPE"] + k["LOC"] + k["FAC"] >= k["PERSON"] else "<person>"
    top = k.most_common(1)[0][0]
    # Organisations: the tagger files many people as organisations (Duchamp, Heraclitus, Saussure). A single word with
    # no organisation word in it, and not an acronym, is taken as a person.
    if top == "ORG" and " " not in n and not ORG_WORD.search(n) and not re.fullmatch(r"[A-Z][A-Z&]{1,6}s?", n):
        return "<person>"
    return KIND[top]
ORG_WORD = re.compile(r"\b(?:Congress|Senate|Parliament|Court|Press|Universit\w*|Society|Laborator\w*|Labs?|Institut\w*|Company|Co|Corporation|Corp|Inc|Ltd|Records|"
                      r"Bros|Brothers|Studios?|Museum|Orchestra|Philharmonic|Cent(?:er|re)|College|School|Association|Council|"
                      r"Foundation|Group|Radio|Broadcasting|Times|News|Electric|Telephone|Telegraph|Publish\w*|Books|Editions|"
                      r"Agency|Department|Ministry|Office|Bureau|Commission|Committee|Union|League|Academy|Library|Archives?|"
                      r"Gallery|Network|Pictures|Films|Productions|Records|Phonograph|Gramophone|Talking Machine)\b")
VENUE_WORD = re.compile(r"\b(?:Hall|Cent(?:er|re)|Street|St|Square|Avenue|Road|Lane|Park|Theat(?:er|re)|Museum|Church|Cathedral|Chapel|"
                        r"Abbey|Bowl|Opera|House|Studio|Gallery|Tower|Building|Bridge|Station|Manor|Palace|Garden|Gardens|"
                        r"Cottage|Mill|Arena|Stadium|Club|Hotel|Airport|Market|Mall|Plaza|Pavilion)\b")

rows = []
for n in keep:
    kind = person_or_place(n)
    auto_now[n] = kind
    if kind == "<person>" and FICTION and sum(c for b, c in per_book[n].items() if b in FICTION) >= 0.8 * tagged[n]:
        kind = "<character>"
    caps = max(count_exact(n), tagged[n])
    # For a name of several words, the lowercase count is that of its rarest word ("Sonic Art": art is
    # common, so is sonic → a title, not a name; "New York": york is rare → a name).
    parts = n.split()
    low = min(words[w.lower()] for w in parts)
    why, decision = [], "replace"
    if low > caps and len(parts) == 1:
        why.append(f"usually lowercase ({low} uses): a capitalised word or title, not a name"); decision = "keep"
    elif low > caps:
        # Several common words: a title ("Sonic Art") or a name made of words ("Muddy Waters", "Man Ray").
        why.append("made of common words: a title or a name?"); decision = "check"
    elif any(w.lower() in known for w in parts) or low >= 10:
        why.append(f"also a word ({low} lowercase uses)"); decision = "check"
    # An acronym tagged as an organisation may be a theory or a term (CMT, NMT, ASMR): never swapped unasked.
    if kind == "<org>" and re.fullmatch(r"[A-Z][A-Z&]{1,6}s?", n) and decision == "replace":
        why.append("an acronym: an organisation, or a theory or term (CMT, NMT)?"); decision = "check"
    # Institutions named in ordinary words say what they are (Carnegie Hall, Bell Laboratories, Western Electric).
    if kind in ("<org>", "<place>") and len(parts) > 1 and decision == "check" and (ORG_WORD.search(n) or VENUE_WORD.search(n)):
        why, decision = ["an institution or venue, named as one"], "replace"
    # Events and eras go, even when made of common words (World War II).
    if kind == "<event>" and len(parts) > 1 and decision == "check":
        why, decision = ["an event or era: not sound language"], "replace"
    # Buildings and venues: replaced when the name says what it is (Carnegie Hall, Chequers Street). The tagger also
    # files titles of works here (Presque Rien, La Dolce Vita), so a name without a venue word is checked.
    if kinds[n].most_common(1)[0][0] == "FAC" and not VENUE_WORD.search(n) and decision == "replace":
        why.append("tagged as a building or venue, but may be a title of a work"); decision = "check"
    if rule(n): why, decision = [rule(n)], "keep"
    decision = old.get(n) or decision
    if n in old_kind and n in auto_before and old_kind[n] != auto_before[n]: kind = old_kind[n]
    top = ", ".join(f"{b.split('-', 1)[-1][:28]} {c}" for b, c in per_book[n].most_common(3))
    rows.append([decision, old_note.get(n, ""), n, kind, str(tagged[n]), str(caps), str(low), "; ".join(why), top, example.get(n, "")])

AUTO.write_text(json.dumps(auto_now, ensure_ascii=False), encoding="utf-8")
order = {"check": 0, "replace": 1, "expand": 2, "keep": 3}
rows.sort(key=lambda r: (order.get(r[0], 3), -int(r[4])))
LEX.mkdir(exist_ok=True)
with open(SHEET, "w", encoding="utf-8") as f:
    f.write("decision\tclaude\tname\tkind\ttagged\tcapitals\tlowercase\twhy_check\tbooks\texample\n")
    # Straight double quotes become curly ones, so spreadsheet apps (Numbers, LibreOffice) don't merge rows.
    for r in rows: f.write("\t".join(re.sub(r'"(\S)', r'“\1', x).replace('"', '”').replace("\t", " ") for x in r) + "\n")
c = collections.Counter(r[0] for r in rows)
print(f"{len(rows)} names tagged {MIN_TAGGED}+ times: {c['replace']} replace, {c['expand']} expand, {c['check']} to check, {c['keep']} keep "
      "(" + ", ".join(f"{n} {k}" for k, n in collections.Counter(r[3] for r in rows).most_common()) + f"). → {SHEET.relative_to(BASE)}")
