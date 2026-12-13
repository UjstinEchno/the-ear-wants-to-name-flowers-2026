"""The morpheme combiner (8 Dec 2026): brand-new words smashed together from the morphemes of the sound words.

The remixer's splice and root pile already join pieces, but at random and often unpronounceably
(ducerdingsigner's). This builds words the way English builds them, so they read as words that could exist:

    prefix?  +  first stem (as a combining form)  +  second stem?  +  ending?

  stems        the root of each working-set word (step 3's morphemes), cleaned: phon (phonic), son (sonorous),
               velvet (velvety), hum, glitter (glittering), hollow, grain (grainy) …
  combining    a Greek or Latin stem joins the next one with -o- (phon -> phono-, acoust -> acousto-,
               son -> sono-); a plain English stem joins as a compound (hum + glitter -> humglitter)
  endings      word-making endings only: -ance -ence -ity -ure -ism -scape -graph -phone -phony -ology -ation
               -ous -ic -al -ant -ent -ive -y -ine -oid -ate -ize -ify -ing -er; vowels meet cleanly
               (velvet + ous -> velvetous, sono + ance -> sonance)
  prefixes     re- de- dis- un- sub- super- inter- trans- para- infra- ultra- hyper- proto- meta- a- ana- sym-

How the two stems are chosen (each word, at random):
  neighbours   the second stem comes from a neighbour of the first word in one of the five models: words
               the books use alike (grain + hiss, hollow + drone)
  crossing     across your word groups: a resonance word (from another sense) with an onomatopoeic one
               or a voice word: velvet + hum, glass + whisper
  free         any two stems

Every coinage keeps its pieces and source words in the recipe, so trace.py follows it to the books.

    python3 01-scripts/morphemes.py -n 60 --seed 11        # print a batch with recipes
    python3 01-scripts/05_print_stream.py --oulipo morphemes # a stretch of coinages on the printer
"""
import re, random, argparse, collections
from remix import Corpus, Token

PREFIXES = ["re", "de", "dis", "un", "sub", "super", "inter", "trans", "para", "infra", "ultra",
            "hyper", "proto", "meta", "a", "ana", "sym"]
ENDINGS = {
    "noun": ["ance", "ence", "ity", "ure", "ism", "scape", "graph", "phone", "phony", "ology", "ation", "ment", "ness", "ery"],
    "adjective": ["ous", "ic", "al", "ant", "ent", "ive", "y", "ine", "oid", "ish"],
    "verb": ["ate", "ize", "ify", "ing", "er"],
}
# Stems that join the next with -o- : Greek and Latin roots (they rarely stand alone in English).
CLASSICAL = re.compile(r"^(phon|son|soni|sonor|audi|aur|acoust|acous|echo|reson|verber|ton|voc|vox|cant|harmon|"
                       r"melod|rhythm|tympan|cochle|susurr|spectr|chrom|lumin|vibr|puls|frequ|dynam|morph|"
                       r"graph|chron|psych|top|cardi|pneum|hydr|aer|geo|bio|electr|magnet|kinet|stere|"
                       r"lith|crystall|plasm|phys|sens|tact|vis|opt|ocul|lingu|gloss|phras|phem|log|morph)")
VOWEL = "aeiouy"
CLUSTER = lambda w: re.search(r"[^aeiouy\-]{4,}", w.replace("th", "T").replace("sh", "S").replace("ch", "C").replace("ph", "F").replace("ck", "K"))
GROUP_A = ["resonance", "descriptor", "feeling_affect", "body"]          # from other senses, qualities
GROUP_B = ["onomatopoeia", "voice_speech", "sound_action", "music"]       # sound doing something


def clean_stem(word, morphs, real):
    """The stem to build with, or None. A stem must be a word in its own right in the books (hum, boom,
    velvet, smooth, object) or a known Greek or Latin root (phon, son, voc, harmon, lumin, verber), so no
    scraps of a bad split get through (tbeat, alis, nson). Tried: the word itself if short, then each of
    its roots, longest first, also with a doubled last letter undone (mudd -> mud) or an e put back."""
    w = re.sub(r"[^a-z]", "", word.lower())
    roots = sorted({re.sub(r"[^a-z]", "", m) for m in morphs if "+" not in m}, key=len, reverse=True)
    cands = ([w] if len(w) <= 7 else []) + roots
    for c in cands:
        for v in (c, c[:-1] if len(c) > 3 and c[-1] == c[-2] else None, c + "e"):
            if not v or not (3 <= len(v) <= 9) or not re.search(f"[{VOWEL}]", v): continue
            if CLUSTER(v) or re.search(r"(.)\1\1", v): continue
            if v in real or CLASSICAL.fullmatch(v):
                # Take an ordinary ending off if a word is left (humming -> hum, velvety -> velvet, clicks -> click).
                for e in ("ing", "ed", "es", "s", "ly", "y", "er"):
                    if v.endswith(e) and len(v) - len(e) >= 3:
                        b = v[:-len(e)]
                        for bb in (b, b[:-1] if b[-1:] == b[-2:-1] else None, b + "e"):
                            if bb and bb in real: return bb
                return v
    return None


class Combiner:
    def __init__(self, corpus=None, rng=None):
        self.c = corpus or Corpus()
        self.rng = rng or random.Random()
        # Words in their own right: common enough in the books (10+ uses), and not mostly capitalised.
        from remix import LEX
        real = set()
        for l in (LEX / "vocab.tsv").read_text(encoding="utf-8").splitlines():
            x = l.split("\t")
            if len(x) > 1 and x[1].isdigit() and int(x[1]) >= 10 and re.fullmatch(r"[a-z]{3,}", x[0]): real.add(x[0])
        self.stem = {}
        for w in self.c.words:
            if not re.fullmatch(r"[a-z\-']+", w): continue
            s = clean_stem(w, self.c.mor.get(w, [w]), real)
            if s: self.stem[w] = s
        self.words = sorted(self.stem)
        self.groups = {g: [w for w in self.words if g in self.c.groups.get(w, ())] for g in GROUP_A + GROUP_B}
        self.real = self.c.real
        # Optional stem weights (13 Dec 2026, the poles): {word: weight}; None = every stem equally likely, as before.
        self.wt, self.wt_missing = None, 1.0

    def pick(self, seq):
        """One word from seq: weighted by the current pole when weights are set, otherwise evenly (as before).
        The running totals of the weights are kept per list (and per pole), so a pick stays fast."""
        if not self.wt: return self.rng.choice(seq)
        # Short lists (a word's neighbours) are weighted directly; only the long fixed lists keep their totals.
        if len(seq) < 200 or not (seq is self.words or seq in getattr(self, "_AB", ())):
            return self.rng.choices(seq, [self.wt.get(w, self.wt_missing) for w in seq])[0]
        key = (id(seq), id(self.wt))
        cache = self.__dict__.setdefault("_cum", {})
        cum = cache.get(key)
        if cum is None:
            if len(cache) > 5000: cache.clear()
            cum, t = [], 0.0
            for w in seq:
                t += self.wt.get(w, self.wt_missing); cum.append(t)
            cache[key] = cum
        return self.rng.choices(seq, cum_weights=cum)[0]

    # ---------- joints ----------
    def join(self, a, b):
        """Two pieces, with the seam smoothed: a vowel meeting a vowel loses the first (sono + ance -> sonance),
        a doubled letter at the seam becomes one (hum + mur -> humur)."""
        if not a: return b
        if a[-1] in VOWEL and b[0] in VOWEL and len(a) > 2: a = a[:-1]
        if a[-1] == b[0]: b = b[1:]
        return a + b

    def combining(self, s):
        """The stem as a first element: phon -> phono, acoust -> acousto; a plain English stem stays as it is."""
        if CLASSICAL.fullmatch(s) and s[-1] not in VOWEL: return s + "o"
        return s

    # ---------- choosing ----------
    def pair(self, first=None):
        how = self.rng.choices(["neighbours", "crossing", "free"], [0.45, 0.35, 0.2])[0]
        if first in self.stem:
            # A given first word: a neighbour of it, or any partner.
            ears = self.c.nb.get(first) or {}
            cands = [n for e in ears.values() for n, _ in e if n in self.stem and self.stem[n] != self.stem[first]]
            if cands and how != "free": return first, self.pick(cands), "neighbours"
            return first, self.pick(self.words), "free"
        if how == "neighbours":
            a = self.pick(self.words)
            ears = self.c.nb.get(a) or {}
            cands = [n for e in ears.values() for n, _ in e if n in self.stem and self.stem[n] != self.stem[a]]
            if cands: return a, self.pick(cands), "neighbours"
            how = "free"
        if how == "crossing":
            if not hasattr(self, "_AB"):
                self._AB = ([w for g in GROUP_A for w in self.groups.get(g, [])], [w for g in GROUP_B for w in self.groups.get(g, [])])
            A, B = self._AB
            if A and B:
                a, b = self.pick(A), self.pick(B)
                if self.rng.random() < 0.5: a, b = b, a
                return a, b, "crossing"
        if not self.wt: a, b = self.rng.sample(self.words, 2)
        else:
            a = self.pick(self.words); b = self.pick(self.words)
        return a, b, "free"

    def make(self, flip=False, first=None):
        """One brand-new word: (text, pieces, source words, how the stems were chosen). first: build from this
        word's stem; flip: the two stems in reverse order (the tetrad's reverses)."""
        for _ in range(60):
            a, b, how = self.pair(first)
            if flip: a, b = b, a
            sa, sb = self.stem[a], self.stem[b]
            if sa == sb: continue
            shape = self.rng.choices(["compound", "prefixed", "both", "single"], [0.4, 0.2, 0.25, 0.15])[0]
            pieces, srcs = [], []
            if shape in ("prefixed", "both"):
                p = self.rng.choice(PREFIXES)
                if p == "a" and sa[0] in VOWEL: p = "an"
                pieces.append(p + "-")
            if shape == "single":
                pieces.append(sa); srcs = [a]
            else:
                pieces += [self.combining(sa), sb]; srcs = [a, b]
            # An ending most of the time; always one on a single stem.
            end = None
            if shape == "single" or self.rng.random() < 0.7:
                pos = self.rng.choices(list(ENDINGS), [0.45, 0.4, 0.15])[0]
                end = self.rng.choice(ENDINGS[pos]); pieces.append("+" + end)
            text = ""
            for piece in pieces:
                text = self.join(text, piece.strip("-+"))
            if not self.ok(text, srcs): continue
            return text, pieces, srcs, how
        return None

    def ok(self, w, srcs):
        if not (5 <= len(w) <= 15) or not re.search(f"[{VOWEL}]", w): return False
        if w in self.real or CLUSTER(w) or re.search(r"(.)\1\1", w): return False
        # Not just a source word with an ordinary ending on it (velvety, hums).
        if any(w.startswith(s) and len(w) - len(s) <= 2 for s in srcs): return False
        # Pronounceable: no more than 3 vowels in a row.
        if re.search(f"[{VOWEL}]{{4,}}", w): return False
        return True

    def token(self, mode="morphemes", heat=0.0):
        r = self.make()
        if not r: return None
        text, pieces, srcs, how = r
        recipe = f"morphemes ({how}): " + " + ".join(pieces) + "  (" + " / ".join(srcs) + ")"
        return Token(text, "remixed", mode, heat, recipe, srcs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Print a batch of coinages from the morpheme combiner.")
    ap.add_argument("-n", type=int, default=60); ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    cb = Combiner(rng=random.Random(a.seed))
    print(f"{len(cb.words)} stems")
    for _ in range(a.n):
        t = cb.token()
        if t: print(f"{t.text:<20} {t.recipe}")
