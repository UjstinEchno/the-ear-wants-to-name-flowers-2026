"""Step 28 (8 Dec 2026): the two tables the Oulipo constraints need that can't be worked out on the fly.

  03-lexicon/eye_rhymes.tsv     pairs of working-set words that end in the same letters but not the same
                                sound (they look as if they rhyme and don't), from the CMU Pronouncing
                                Dictionary. Needs `pip install cmudict` here; the printer only reads the table.
  03-lexicon/slender.tsv        slenderizing: for each letter, the working-set words that become another
                                real word when every copy of that letter is taken out (noise -> nose,
                                voice -> vice, hoarse -> horse, tinkling -> inkling).
  03-lexicon/perverb_halves.tsv short sentences from the training text that turn on "is", "are", "like" or
                                "as" (the hinge of a metaphor: "the voice is a river"), cut at the hinge. The
                                stream joins the first half of one to the second half of another (perverbs).

    python3 01-scripts/28_oulipo_tables.py
Rerun after the training text (step 14) or the working set (step 3) changes.
"""
import re, csv, collections
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LEX = BASE / "03-lexicon"

# The working set (step 3) and the remix pool (step 16/19 neighbours): the words the stream prints.
words = [l.split("\t")[0] for l in (LEX / "units.tsv").read_text(encoding="utf-8").splitlines()[1:]]
plain = sorted({w for w in words if re.fullmatch(r"[a-z]+", w)})
pool = {r["word"].lower() for r in csv.DictReader(open(LEX / "neighbours.tsv", encoding="utf-8"), delimiter="\t")}

# ---------- eye rhymes ----------
import cmudict
CMU = cmudict.dict()

def rhyme(pron):
    """The rhyme of a pronunciation: from its last stressed vowel to the end, stress marks dropped."""
    last = max((i for i, p in enumerate(pron) if p[-1] in "12"), default=None)
    if last is None: last = max((i for i, p in enumerate(pron) if p[-1].isdigit()), default=0)
    return tuple(re.sub(r"\d", "", p) for p in pron[last:])

def tail(w):
    """The spelled rhyme: from the last vowel group to the end, a final silent e set aside
    (tone -> one, cough -> ough, hear -> ear, blood -> ood)."""
    # Set plural -s and past -d aside first, so "waves" is read as wave+s and "veiled" as veile+d.
    b, suf = w, ""
    if b.endswith("s") and not b.endswith("ss"): b, suf = b[:-1], "s"
    if b.endswith("ed"): b, suf = b[:-1], "d" + suf
    core, e = (b[:-1], "e") if b.endswith("e") and len(b) > 3 and b[-2] not in "aeiouy" else (b, "")
    m = re.search(r"[aeiouy]+[^aeiouy]*$", core)
    return (m.group() + e + suf) if m else ""

known = [w for w in plain if w in CMU]
# Partners may also come from the wider corpus (common words, in 3+ books), so a sound word can be
# paired with the ordinary word it only looks like: tone / gone, hear / bear. Each pair keeps at
# least one word from the working set.
corpus = set()
for l in (LEX / "vocab.tsv").read_text(encoding="utf-8").splitlines():
    w, f, nb = (l.split("\t") + ["0", "0"])[:3]
    if re.fullmatch(r"[a-z]{3,}", w) and w in CMU and int(f) >= 30 and int(nb) >= 3: corpus.add(w)
# Leave out names (mostly written with a capital in the books): christine, hague, levine.
caps = {r["word"]: (int(r["uses"]), float(r["capitalised_share"]))
        for r in csv.DictReader(open(LEX / "capitals.tsv", encoding="utf-8"), delimiter="\t")}
corpus = {w for w in corpus if caps.get(w, (0, 1.0))[0] >= 10 and caps[w][1] < 0.3}
working = set(known)
by_tail = collections.defaultdict(list)
for w in sorted(working | corpus):
    t = tail(w)
    if len(t) >= 2: by_tail[t].append(w)
# Vowels most English speakers hear as the same or nearly (clear / hear): not eye rhymes.
NEAR = {frozenset(p) for p in [("IH", "IY"), ("AA", "AO"), ("AH", "AX"), ("ER", "UH")]}
def last_syllable(pron):
    """The pronunciation from its last vowel to the end, and whether that vowel is stressed."""
    i = max(i for i, p in enumerate(pron) if p[-1].isdigit())
    return tuple(re.sub(r"\d", "", p) for p in pron[i:]), pron[i][-1] in "12"

rows = []
for t, ws in by_tail.items():
    for i, a in enumerate(ws):
        for b in ws[i + 1:]:
            if a.endswith(b) or b.endswith(a): continue
            if a not in working and b not in working: continue
            la = [last_syllable(p) for p in CMU[a]]; lb = [last_syllable(p) for p in CMU[b]]
            # A rhyme falls on a stressed syllable: both words must end on one (cough, bough; tone, gone).
            if not (any(s for _, s in la) and any(s for _, s in lb)): continue
            # Spelled alike from the last vowel on, but the vowels sound different in every pronunciation.
            va, vb = {x[0] for x, _ in la}, {x[0] for x, _ in lb}
            if va & vb or any(frozenset((x, y)) in NEAR for x in va for y in vb): continue
            # Put the sound word first.
            if a not in working: a, b, la, lb = b, a, lb, la
            rows.append((a, b, t, " | ".join(sorted({" ".join(x) for x, _ in la})), " | ".join(sorted({" ".join(x) for x, _ in lb}))))
with open(LEX / "eye_rhymes.tsv", "w", encoding="utf-8") as f:
    f.write("a\tb\tending\tsound_a\tsound_b\n")
    rows = list({(r[0], r[1]): r for r in rows}.values())
    for r in sorted(rows): f.write("\t".join(r) + "\n")
print(f"eye rhymes: {len(rows)} pairs from {len(known)}/{len(plain)} words in the CMU dictionary")


# ---------- slenderizing ----------
rows = []
for L in "abcdefghiklmnoprstuvwy":
    for w in plain:
        if L not in w: continue
        r = w.replace(L, "")
        if len(r) < 3 or r not in corpus | working or r not in CMU: continue
        # A plural or past ending taken off is no new word (murmurs -> murmur, tuned -> tune).
        if L in "sd" and r == w[:-1]: continue
        if r in {"ing", "ed", "ers", "ion"}: continue
        rows.append((L, w, r))
with open(LEX / "slender.tsv", "w", encoding="utf-8") as f:
    f.write("letter\tword\tslender\n")
    for r in rows: f.write("\t".join(r) + "\n")
c = collections.Counter(r[0] for r in rows)
print("slender:", ", ".join(f"{k} {v}" for k, v in c.most_common()))

# ---------- perverb halves ----------
HINGES = ("is", "are", "like", "as")
halves = []
for p in sorted((BASE / "10-training-text" / "books").glob("*.txt")):
    for line in p.read_text(encoding="utf-8").splitlines():
        sid, _, s = line.partition("\t")
        if "<" in s or re.search(r"\d", s): continue
        t = s.split()
        if not (4 <= len(t) <= 11): continue
        hs = [i for i, x in enumerate(t) if x in HINGES and 1 <= i <= len(t) - 3]
        if len(hs) != 1: continue
        i = hs[0]
        first, second = t[:i], t[i + 1:]
        if len(first) > 5 or len(second) > 6: continue
        # Sound language on at least one side, and a first half that ends on a noun-ish word, not "it", "this".
        if not (set(first) | set(second)) & pool: continue
        if first[-1] in {"it", "this", "that", "there", "which", "what", "such", "so", "and", "but"}: continue
        halves.append((sid, p.stem, " ".join(first), t[i], " ".join(second),
                       "y" if set(first) & pool else "", "y" if set(second) & pool else ""))
with open(LEX / "perverb_halves.tsv", "w", encoding="utf-8") as f:
    f.write("sentence_id\tbook\tfirst\thinge\tsecond\tsound_first\tsound_second\n")
    for h in halves: f.write("\t".join(h) + "\n")
print(f"perverb halves: {len(halves)} sentences that turn on {', '.join(HINGES)}")
