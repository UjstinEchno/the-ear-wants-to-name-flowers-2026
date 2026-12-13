"""The word stream: sampled sound words and remixed ones, moving through the four modes
of the tetrad. Heat rises over each cycle, so the stream drifts from mostly sampled
language toward mostly remixed language, then starts again.

Provenance: every unit used in a remix (a syllable, a phoneme transition, a prefix, root
or suffix, a whole word) is recorded with the corpus word it was taken from. A Token's
`parents` lists those words, so any printed word can be traced back to the books."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — THE REMIX. Used by 04_preview.py and 05_print_stream.py.
# Corpus loads the working set and builds the pools of units; Stream produces
# one word at a time, forever.
# ─────────────────────────────────────────────────────────────────────────────
#
# Built-in toolkits: random choices, text patterns, maths, counting helpers.
import random, re, math, collections
# A compact way to define a record with named fields (used for Token).
from dataclasses import dataclass, field
# A convenient way to work with file paths.
from pathlib import Path
# From units.py: turn sounds into letters, and get a word's sounds.
from units import respell, phonemes

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where the word lists live.
LEX = BASE / "03-lexicon"
# The four modes, in the order your statement gives them.
MODES = ["enhances", "reverses", "retrieves", "obsolesces"]   # the order in the statement
# Your pairing of each mode with a quality (kept for reference; not used in the logic).
MODE_WORD = {"enhances": "excess", "reverses": "complexity", "retrieves": "magic", "obsolesces": "confusion"}

# Token: one word in the stream, with everything needed to explain it.
@dataclass
class Token:
    # The word as printed.
    text: str
    # Whether it came straight from the books or was made.
    kind: str              # "sampled" or "remixed"
    # The tetrad mode active when it was made.
    mode: str
    # The heat at that moment (0.15 to 1.0).
    heat: float
    # A short description of how it was made (empty for sampled words).
    recipe: str = ""       # how it was made, e.g. "splice: reson + ance"
    # The corpus words its pieces came from (for a sampled word, just itself).
    parents: list = field(default_factory=list)   # corpus words it was built from

# Corpus: the working set and everything the remix draws on, loaded once.
class Corpus:
    # Runs when the corpus is loaded:
    def __init__(self):
        # read units.tsv (the output of step 3), skipping the header, splitting each line at tabs;
        rows = [l.split("\t") for l in (LEX / "units.tsv").read_text(encoding="utf-8").splitlines()[1:]]
        # the words, in order;
        self.words = [r[0] for r in rows]
        # each word's number of uses;
        self.freq = {r[0]: int(r[1]) for r in rows}
        # each word's attention score from your highlights (step 9), where units.tsv has one;
        self.att = {r[0]: float(r[6]) for r in rows if len(r) > 6 and r[6]}
        # each word's syllables (split at ·);
        self.syl = {r[0]: r[2].split("·") for r in rows}
        # each word's morphemes (split at spaces);
        self.mor = {r[0]: r[3].split() for r in rows}
        # each word's sounds;
        self.pho = {r[0]: r[4].split() for r in rows}
        # every word in the corpus vocabulary, used to reject 'new' words that already exist.
        self.real = set(l.split("\t")[0] for l in (LEX / "vocab.tsv").read_text(encoding="utf-8").splitlines())
        # YOUR WORD GROUPS (since 4 Dec 2026; before, the seed lists in candidates.tsv): from 03-lexicon/labels.tsv,
        # `category` (the main group) and `also` (other groups, separated by "; "). A word can be in several.
        self.groups = {}
        # Read the word sheet (skipping the header); columns: word 0, category 2, also 8.
        for l in (LEX / "labels.tsv").read_text(encoding="utf-8").splitlines()[1:]:
            c = l.split("\t")
            # The main group and the others, as one set (empty strings dropped).
            g = {c[2].strip()} | {x.strip() for x in (c[8] if len(c) > 8 else "").split(";")}
            self.groups[c[0]] = {x for x in g if x}
        # Main group for each working-set word (empty if the sheet has none).
        self.cat = {w: next(iter(sorted(self.groups.get(w, {""}))), "") for w in self.words}
        # Words in a group, main or also.
        self.in_group = lambda name: [w for w in self.words if name in self.groups.get(w, ())]
        # unit pools, each unit paired with the word it came from
        # Every prefix in the working set, paired with the word it came from (duplicates kept, so common ones are likelier).
        self.prefixes = [(m, w) for w in self.words for m in self.mor[w] if m.endswith("+")]
        # Every suffix, likewise.
        self.suffixes = [(m, w) for w in self.words for m in self.mor[w] if m.startswith("+")]
        # Every root or core of 3+ letters, likewise.
        self.roots = [(m, w) for w in self.words for m in self.mor[w] if "+" not in m and len(m) >= 3]
        # Your onomatopoeia group (used by 'retrieves' for charms and chants); if none, the first 50 words instead.
        self.ono = self.in_group("onomatopoeia") or self.words[:50]
        # Your radiation group (sound that has gone out into thought and faded: tone, absurd, obey), used by
        # 'obsolesces' as the words it erodes; if none, the whole working set.
        self.radiation = self.in_group("radiation") or self.words
        # NEIGHBOURS (since 4 Dec 2026), for the walk: from 03-lexicon/pool_neighbours.tsv (step 26), each word's
        # 10 nearest pool words in each of the five ears (sgns, fasttext, glove, ppmi, lsa), with their cosine.
        # Only neighbours that are in the working set are kept (the walk has to be able to remix them).
        self.nb = collections.defaultdict(dict)
        npath = LEX / "pool_neighbours.tsv"
        if npath.exists():
            # The working set by lowercase spelling, to match the sheet's words.
            known = {w.lower(): w for w in self.words}
            for l in npath.read_text(encoding="utf-8").splitlines()[1:]:
                w, ear, lst = l.split("\t")
                # The word itself must be in the working set.
                if w.lower() not in known: continue
                # Its neighbours as (word, cosine), working-set words only, cosine above 0.
                pairs = [(known[n.lower()], float(c)) for n, c in (x.rsplit(":", 1) for x in lst.split(", "))
                         if n.lower() in known and float(c) > 0]
                if pairs: self.nb[known[w.lower()]][ear] = pairs
        # syllable Markov chain (order 1) and phoneme trigram model, with source words per transition
        # Syllable chain: for each syllable, which syllables follow it and how often.
        self.syl_next = collections.defaultdict(collections.Counter)
        # For each such pair, the words in which it occurs (for provenance).
        self.syl_src = collections.defaultdict(list)
        # Phoneme chain: for each pair of sounds, which sound follows and how often.
        self.pho_next = collections.defaultdict(collections.Counter)
        # For each such triple, the words in which it occurs.
        self.pho_src = collections.defaultdict(list)
        # For each word in the working set:
        for w in self.words:
            # its syllables with a start marker < and an end marker >;
            s = ["<"] + self.syl[w] + [">"]
            # for each neighbouring pair (including start→first and last→end):
            for a, b in zip(s, s[1:]):
                # count it, and note this word as a source.
                self.syl_next[a][b] += 1; self.syl_src[(a, b)].append(w)
            # its sounds, stress digits removed, with two start markers and one end marker;
            p = ["<", "<"] + [re.sub(r"\d", "", x) for x in self.pho[w]] + [">"]
            # for each run of three (two sounds and the one that follows):
            for a, b, c in zip(p, p[1:], p[2:]):
                # count it, and note this word as a source.
                self.pho_next[(a, b)][c] += 1; self.pho_src[(a, b, c)].append(w)

# Choose one item from a tally, each with a chance proportional to its count.
def pick(rng, counter):
    # Separate the items from their counts.
    items, weights = zip(*counter.items())
    # Make the weighted random choice.
    return rng.choices(items, weights)[0]

# Remove repeats from a list while keeping the original order.
def uniq(xs):
    # Keep each item the first time it appears (seen.add returns nothing, so the test reads as 'new').
    seen = set(); return [x for x in xs if not (x in seen or seen.add(x))]

# Stream: produces the words, one per call, indefinitely.
class Stream:
    # Set up a stream with a seed and the cycle settings.
    def __init__(self, seed=None, cycle=400, phase=40, start_heat=0.15, walk=0.6):
        # Load the corpus.
        self.c = Corpus()
        # A random-number generator; the same seed always gives the same sequence of choices.
        self.rng = random.Random(seed)
        # Store the settings: words per heat cycle, words per mode, starting heat.
        self.cycle, self.phase, self.start_heat = cycle, phase, start_heat
        # Words produced so far.
        self.n = 0
        # The neighbour walk: the chance that the next word is a neighbour of the last one (0 = off, every word
        # an independent pick as before 4 Dec 2026), and the last real word the stream used.
        self.walk, self.prev = walk, None
        # Sampling weight for each word: log(uses + 2), so common words are favoured gently.
        self.weights = [math.log(self.c.freq.get(w, 1) + 2) for w in self.c.words]
        # Ear: words your highlights favour are picked more often: weight × (1 + z) for z above 0.
        self.weights = [wt * (1 + max(0.0, self.c.att.get(w, 0.0))) for wt, w in zip(self.weights, self.c.words)]

    # ---------- helpers ----------
    # Pick a word: from a given list at equal odds, or from the working set by weight.
    def sample_word(self, pool=None):
        # A list was given: any item, equally likely.
        if pool: return self.rng.choice(pool)
        # Otherwise one word from the working set, weighted.
        return self.rng.choices(self.c.words, self.weights)[0]

    # A neighbour of word w: one of the five ears at random, then one of its neighbours, likelier the closer it is.
    # Returns (neighbour, ear), or (None, None) if w has no neighbours.
    def neighbour(self, w):
        ears = self.c.nb.get(w)
        if not ears: return None, None
        ear = self.rng.choice(sorted(ears))
        words, cos = zip(*ears[ear])
        return self.rng.choices(words, cos)[0], ear

    # THE WALK: the next word. With chance `walk`, a neighbour of the last word; otherwise a weighted pick from
    # the whole working set (a jump). Returns (word, how), where how describes the step for the log.
    def next_word(self):
        if self.prev and self.rng.random() < self.walk:
            w, ear = self.neighbour(self.prev)
            if w:
                how = f"walk: {self.prev} → {w} ({ear})"; self.prev = w; return w, how
        w = self.sample_word(); self.prev = w
        return w, ""

    # The filter: is this a usable new word?
    def ok(self, w, allow_runs=False):
        # Reject if shorter than 3 or longer than 22 letters, or if it has no vowel.
        if not (3 <= len(w) <= 22) or not re.search(r"[aeiouy]", w): return False
        # Reject if it already exists in the corpus, with or without its hyphens.
        if w in self.c.real or w.replace("-", "") in self.c.real: return False
        # Reject a run of 4+ consonants. th, sh, ch, ph are first replaced by single
        # capital letters so they count as one consonant each.
        if re.search(r"[^aeiouy\-]{4,}", w.replace("th", "T").replace("sh", "S").replace("ch", "C").replace("ph", "F")): return False
        # Reject any letter three times in a row, unless the mode allows it.
        if not allow_runs and re.search(r"(.)\1\1", w): return False
        # Passed every test.
        return True

    # ---------- recombination: each returns (text, recipe, parents) ----------
    # Syllable chain: walk from syllable to syllable using the pairs seen in real words.
    def syllable_chain(self):
        # The syllables so far, their source words, and the current position (the start marker).
        out, src, s = [], [], "<"
        # Up to 5 syllables:
        while len(out) < 5:
            # choose what follows the current syllable, by how often it followed in real words;
            nxt = pick(self.rng, self.c.syl_next[s])
            # the end marker: the word is finished;
            if nxt == ">": break
            # credit one word, at random, that contains this exact pair;
            src.append(self.rng.choice(self.c.syl_src[(s, nxt)]))
            # add the syllable and move to it.
            out.append(nxt); s = nxt
        # Hand back: the joined word, its recipe, its source words.
        return "".join(out), "syllable chain: " + "·".join(out), src

    # Phoneme chain: the same walk, but through sounds, choosing each from the two before it.
    def phoneme_chain(self):
        # The two previous sounds (both start markers at first), the sounds so far, their sources.
        a, b, ph, src = "<", "<", [], []
        # Up to 10 sounds:
        while len(ph) < 10:
            # choose the next sound given the previous two;
            nxt = pick(self.rng, self.c.pho_next[(a, b)])
            # the end marker: finished;
            if nxt == ">": break
            # credit one word containing this exact sequence of three;
            src.append(self.rng.choice(self.c.pho_src[(a, b, nxt)]))
            # add the sound and shift the window along.
            ph.append(nxt); a, b = b, nxt
        # Hand back: the sounds respelled as letters, the recipe (in sounds), the sources.
        return respell(ph), "phoneme chain: " + " ".join(ph), src

    # Splice: a root from one word, optional prefix and suffixes from others.
    def splice(self):
        # A random root and the word it came from.
        r, rw = self.rng.choice(self.c.roots)
        # The pieces and their source words.
        parts, src = [], []
        # 35% of the time:
        if self.rng.random() < 0.35:
            # add a random prefix (without its +) and note its word.
            p, pw = self.rng.choice(self.c.prefixes); parts.append(p.rstrip("+")); src.append(pw)
        # Add the root and its word.
        parts.append(r); src.append(rw)
        # Then one suffix (two-thirds of the time) or two (one-third):
        for _ in range(self.rng.choice([1, 1, 2])):
            # each random, without its +, noting its word.
            s, sw = self.rng.choice(self.c.suffixes); parts.append(s.lstrip("+")); src.append(sw)
        # Hand back: the joined word, the recipe, the sources.
        return "".join(parts), "splice: " + " + ".join(parts), src

    # Blend: the start of one word joined to the end of another.
    def blend(self):
        # The next word on the walk, and one of its neighbours (since 4 Dec 2026); if it has none, another pick.
        a, _ = self.next_word()
        b, ear = self.neighbour(a) if self.walk else (None, None)
        if not b: b = self.sample_word()
        # Their syllables.
        sa, sb = self.c.syl[a], self.c.syl[b]
        # How many of the first word's syllables to keep: at least 1, never all if it has several.
        i = self.rng.randint(1, max(1, len(sa) - 1)) if len(sa) > 1 else 1
        # Where to start in the second word's syllables.
        j = self.rng.randint(0, max(0, len(sb) - 1))
        # Hand back: the blend, the recipe naming both words, both as sources.
        return "".join(sa[:i] + sb[j:]), f"blend: {a} / {b}" + (f" (neighbours, {ear})" if ear else ""), [a, b]

    # Morpheme combiner (since 8 Dec 2026, in place of the splice): a brand-new word built from the stems of two
    # sound words, the way English builds words (morphemes.py). flip=True puts the stems in reverse order.
    def combine(self, flip=False, first=None):
        if not hasattr(self, "combiner"):
            from morphemes import Combiner
            self.combiner = Combiner(self.c, self.rng)
        r = self.combiner.make(flip=flip, first=first)
        if not r: return self.splice()
        text, pieces, srcs, how = r
        return text, f"morphemes ({how}): " + " + ".join(pieces), srcs
    # Pick one of the four recombinations at equal odds and run it.
    def recombine(self):
        return self.rng.choice([self.syllable_chain, self.phoneme_chain, self.combine, self.blend])()

    # ---------- the four modes: each returns (text, operation, extra parents) ----------
    # ENHANCES (excess). Returns the new text, the operation, and any extra source words.
    def enhances(self, w):          # excess: stretch, repeat, stack
        # A random number from 0 to 1 decides which operation.
        r = self.rng.random()
        # Under 0.4 (40%): stretch.
        if r < 0.4:
            # Find the longest vowel run, or an m/n/s/z/r (the first if tied).
            m = max(re.finditer(r"[aeiou]+|m|n|s|z|r", w), key=lambda m: len(m.group()), default=None)
            # If found, repeat its last letter 3–7 more times (visuaaaaalize).
            if m: return w[:m.end()] + m.group()[-1] * self.rng.randint(3, 7) + w[m.end():], "stretch", []
        # Under 0.7 (30%, or when there was nothing to stretch): repeat.
        if r < 0.7:
            # The word's first syllable (or its first 3 letters if unknown).
            first = (self.c.syl.get(w) or [w[:3]])[0]
            # Put it 2–4 extra times in front (auauauaurally).
            return first * self.rng.randint(2, 4) + w, "repeat", []
        # Otherwise (30%): pick three random suffixes…
        sufs = [self.rng.choice(self.c.suffixes) for _ in range(3)]
        # …and stack them on the end, crediting their words.
        return w + "".join(s.lstrip("+") for s, _ in sufs), "stack: " + " + ".join(s for s, _ in sufs), [sw for _, sw in sufs]

    def reverses(self, w):          # complexity: flip order, pile up
        # REVERSES (complexity). A random number decides.
        r = self.rng.random()
        # The word's syllables (or the whole word if unknown).
        sy = self.c.syl.get(w) or [w]
        # Under 0.4 (40%), if there are 2+ syllables: reverse their order.
        if r < 0.4 and len(sy) > 1: return "".join(reversed(sy)), "syllables reversed", []
        # Under 0.7 (30%, or a one-syllable word):
        if r < 0.7:
            # the word's sounds (from step 3, or worked out now),
            ph = self.c.pho.get(w) or phonemes(w)[0]
            # reversed, then respelled as letters.
            return respell(list(reversed(ph))), "phonemes reversed", []
        # Otherwise (30%): a morpheme compound built back to front (since 8 Dec 2026, in place of the root pile:
        # three random roots and a suffix, mostly unpronounceable). The word's own stem comes last.
        text, recipe, srcs = self.combine(flip=True, first=w)
        return text, "reversed compound: " + recipe, srcs

    def retrieves(self, w):         # magic: roots and echoes
        # RETRIEVES (magic). A random number decides.
        r = self.rng.random()
        # The word's roots/cores (pieces without +), or the whole word.
        roots = [m for m in self.c.mor.get(w, []) if "+" not in m] or [w]
        # The longest of them.
        root = max(roots, key=len)
        # Under 0.4 (40%): the root doubled with a hyphen (click-click).
        if r < 0.4: return f"{root}-{root}", "root doubled", []
        # Otherwise choose an onomatopoeic word…
        o = self.sample_word(self.c.ono)
        # …under 0.75 (35%): a charm, its first syllable + the root (slamhear);
        if r < 0.75: return self.c.syl[o][0] + root, f"charm: {self.c.syl[o][0]} ({o}) + {root}", [o]
        # …otherwise (25%): a chant, that syllable three times (gur-gur-gur).
        return "-".join([self.c.syl[o][0]] * 3), f"chant: {self.c.syl[o][0]} ({o})", [o]

    def obsolesces(self, w):        # confusion: erosion, gaps, decay
        # OBSOLESCES (confusion). A random number decides.
        r = self.rng.random()
        # Under 0.5 (50%): erosion.
        if r < 0.5:
            # Each letter survives with a 65% chance (at least the first letter survives).
            keep = [ch for ch in w if self.rng.random() > 0.35] or [w[0]]
            # Hand back what's left.
            return "".join(keep), "eroded", []
        # Under 0.8 (30%): cut off.
        if r < 0.8:
            # Keep the first 2 or more letters (always leaving 2+ off when possible) and end with a hyphen.
            k = self.rng.randint(2, max(2, len(w) - 2)); return w[:k] + "-", "cut off", []
        # Otherwise (20%): each letter has a 40% chance of becoming a dot (.istort.o.).
        return "".join(ch if self.rng.random() > 0.4 else "." for ch in w), "worn away", []

    # ---------- stream ----------
    # Lets the stream be used in a loop ('for word in stream').
    def __iter__(self): return self
    # Make the next word.
    def __next__(self):
        # Count it.
        self.n += 1
        # Heat: rises in a straight line from 0.15 to 1.0 across each cycle, then drops back.
        # (n % cycle) is the position within the current cycle.
        heat = self.start_heat + (1 - self.start_heat) * ((self.n % self.cycle) / self.cycle)
        # Mode: changes every `phase` words, cycling through the four in order.
        mode = MODES[(self.n // self.phase) % 4]
        # With probability 1 − heat, the word is sampled:
        if self.rng.random() > heat:                       # sampled: original language
            # the next word on the walk (a neighbour of the last word, or a jump),
            w, how = self.next_word()
            # handed back as itself, with itself as its only source and the step in the recipe.
            return Token(w, "sampled", mode, heat, how, [w])
        # Otherwise, up to 40 attempts at a remix:
        for _ in range(40):                                # remixed
            # half the time,
            if self.rng.random() < 0.5:
                # start from a recombination;
                base, how, parents = self.recombine()
            # otherwise,
            else:
                # start from a real word: in 'obsolesces', one of your radiation words (sound faded into
                # thought, now eroding further), and the walk carries on from it; otherwise the next word on the walk.
                if mode == "obsolesces":
                    base = self.sample_word(self.c.radiation); self.prev = base; how = "from " + base + " (radiation)"
                else:
                    base, step = self.next_word(); how = (step if step else "from " + base)
                parents = [base]
            # With probability heat,
            if self.rng.random() < heat:
                # transform it with the current mode's operation;
                out, op, extra = getattr(self, mode)(base)
            # otherwise,
            else:
                # leave it as it is.
                out, op, extra = base, "", []
            # Remove hyphens at the ends, except a final one marking a cut-off word.
            text = out if out.endswith("-") else out.strip("-")
            # Keep it if it passes the filter (dots count as vowels for the test; triple letters
            # allowed in enhances and retrieves), or if it is a cut-off/worn-away word that isn't a real word.
            if self.ok(text.replace(".", "a"), allow_runs=(mode in ("enhances", "retrieves"))) or \
               (op in ("cut off", "worn away") and text.strip("-.") not in self.c.real):
                # Hand it back as a remix, with its recipe and all its source words (no repeats).
                return Token(text, "remixed", mode, heat, f"{how} → {op}" if op else how, uniq(parents + extra))
        # All 40 attempts failed: fall back to a sampled word…
        w = self.sample_word()
        # …handed back as itself.
        return Token(w, "sampled", mode, heat, "", [w])
