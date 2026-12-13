"""Oulipo constraints for the word stream (8 Dec 2026).

A constrained stretch of the stream still walks, remixes and moves through the tetrad as usual; the
constraint either keeps out what breaks its rule (a filter), changes each word (a transform), or
writes the stretch itself (pairs, phrases). Nine constraints:

  filter      univocalism   only words with one vowel (a, e, i, o or u, chosen per stretch)
              lipogram      one letter never appears (chosen per stretch: e, a, o, s or t)
              prisoner      no letter that rises above or drops below the line (b d f g h j k l p q t y)
              beau-present  only the letters of THE EAR WANTS TO NAME FLOWERS
              measures      a snowball: each word one letter longer than the last, 3 up to 16, then again
  transform   n+7           each real word replaced by the 7th after it: in the alphabetical word set
                            (dictionary) or among its nearest neighbours in one of the five models (meaning)
              slenderizing  one letter taken out of every word; a real word is printed with the real word
                            it slims down to (noise nose, voice vice, hoarse horse); remixes just lose it
  writes      eye-rhymes    pairs that are spelled alike at the end but sound different (rough / though)
              morphemes     (not Oulipo) a stretch of brand-new words from the morpheme combiner, morphemes.py
              perverbs      the first half of one sentence from the books joined to the second half of
                            another, at their hinge: is, are, like, as ("this silence is a real idol")

Filters, slenderizing and perverbs read 03-lexicon/slender.tsv, eye_rhymes.tsv and perverb_halves.tsv
(step 28). Every token keeps its recipe and parents, so trace.py still follows it to the books.
"""
import re, collections
from remix import Stream, Token, LEX

CONSTRAINTS = ["univocalism", "lipogram", "prisoner", "beau-present", "measures",
               "n+7", "slenderizing", "eye-rhymes", "perverbs", "morphemes"]
TITLE = set("theearwantstonameflowers")
TALL = set("bdfghjklpqty")

def letters(t):
    """Only the letters of a word (dots, hyphens and apostrophes dropped), lower case."""
    return re.sub(r"[^a-z]", "", t.lower())

def table(name):
    p = LEX / name
    if not p.exists(): return []
    rows = p.read_text(encoding="utf-8").splitlines()
    head = rows[0].split("\t")
    return [dict(zip(head, r.split("\t"))) for r in rows[1:]]


class Oulipo(Stream):
    """The stream under one constraint at a time. `constraints` is a list of names from CONSTRAINTS;
    with more than one, each gets `stretch` words in turn. `variant` fixes a constraint's choice
    (the vowel, the letter, or dictionary/meaning for N+7); otherwise it changes each stretch."""

    def __init__(self, constraints, stretch=40, variant=None, **kw):
        super().__init__(**kw)
        self.cons, self.stretch, self.variant = list(constraints), stretch, variant
        self.queue = []            # tokens already written (pairs, phrases) waiting to go out
        self.count = 0             # words handed out so far
        self.cur, self.choice = None, None
        self.allow = lambda t: True
        # Tables from step 28.
        self.slender = collections.defaultdict(dict)
        for r in table("slender.tsv"): self.slender[r["letter"]][r["word"]] = r["slender"]
        self.eye = [(r["a"], r["b"]) for r in table("eye_rhymes.tsv")]
        self.halves = table("perverb_halves.tsv")
        self.alpha = sorted(w for w in self.c.words if re.fullmatch(r"[a-z]+", w))
        self.all_words, self.all_weights = self.c.words, self.weights
        self.next_stretch()

    # ---------- choosing the constraint ----------
    def next_stretch(self):
        k = (self.count // self.stretch) % len(self.cons)
        self.use(self.cons[k])

    def use(self, name):
        """Put one constraint in force (None: no constraint): its rule, its choice, and the words it allows."""
        self.cur = name
        self.queue = []
        self.choice = None
        v, rng = self.variant, self.rng
        self.allow = lambda t: True
        if self.cur == "univocalism":
            self.choice = v or rng.choice("aeiou")
            self.allow = lambda t, x=self.choice: set(c for c in letters(t) if c in "aeiou") == {x}
        elif self.cur == "lipogram":
            self.choice = v or rng.choice("eaost")
            self.allow = lambda t, x=self.choice: x not in letters(t)
        elif self.cur == "prisoner":
            self.allow = lambda t: bool(letters(t)) and not set(letters(t)) & TALL
        elif self.cur == "beau-present":
            self.allow = lambda t: bool(letters(t)) and set(letters(t)) <= TITLE
        elif self.cur == "measures":
            self.choice = 3
            self.allow = lambda t: len(letters(t)) == self.choice
        elif self.cur == "slenderizing":
            # A letter with enough words that slenderize into real words.
            ok = [L for L, d in self.slender.items() if len(d) >= 7]
            self.choice = v or (rng.choice(sorted(ok)) if ok else "s")
            self.allow = lambda t: True
        elif self.cur == "n+7":
            self.choice = v or rng.choice(["dictionary", "meaning"])
        self.restrict()

    def restrict(self):
        """Sampling and the walk stay inside the words that pass the rule."""
        if self.cur == "slenderizing" and self.slender.get(self.choice):
            keep = set(self.slender[self.choice])
            ok = lambda w: w in keep
        else:
            ok = self.allow
        pairs = [(w, wt) for w, wt in zip(self.all_words, self.all_weights) if ok(w)]
        # Few words to choose from (slenderizing): equal odds, or the commonest (space -> pace) takes over.
        if self.cur == "slenderizing": pairs = [(w, 1.0) for w, _ in pairs]
        self.words_ok = [w for w, _ in pairs] or self.all_words
        self.weights_ok = [wt for _, wt in pairs] or self.all_weights
        self.ok_set = set(self.words_ok)

    # ---------- the Stream's helpers, kept inside the rule ----------
    def sample_word(self, pool=None):
        if pool:
            p = [w for w in pool if w in self.ok_set]
            return self.rng.choice(p or pool)
        return self.rng.choices(self.words_ok, self.weights_ok)[0]

    def neighbour(self, w):
        ears = self.c.nb.get(w)
        if not ears: return None, None
        ear = self.rng.choice(sorted(ears))
        pairs = [(n, c) for n, c in ears[ear] if n in self.ok_set]
        if not pairs: return None, None
        words, cos = zip(*pairs)
        return self.rng.choices(words, cos)[0], ear

    def ok(self, w, allow_runs=False):
        return super().ok(w, allow_runs) and self.allow(w)

    # ---------- transforms ----------
    def n_plus_7(self, t):
        if t.kind != "sampled": return t
        w = t.text
        if self.choice == "dictionary":
            if w not in self.alpha: return t
            n = self.alpha[(self.alpha.index(w) + 7) % len(self.alpha)]
            how = f"N+7 (dictionary): {w} → {n}"
        else:
            ears = self.c.nb.get(w)
            if not ears: return t
            ear = self.rng.choice(sorted(ears))
            lst = ears[ear]
            if len(lst) < 7: return t
            n = lst[6][0]
            how = f"N+7 (meaning, {ear}): {w} → {n}"
        self.prev = n
        return Token(n, "sampled", t.mode, t.heat, (t.recipe + " · " if t.recipe else "") + how, [n, w])

    def slenderize(self, t):
        L = self.choice
        if t.kind == "sampled" and t.text in self.slender.get(L, {}):
            # The word, then the word it slims down to, on one line: voice vice, hoarse horse.
            s = self.slender[L][t.text]
            thin = Token(s, "sampled", t.mode, t.heat, f"slenderized (-{L}): {t.text} → {s}", [t.text, s])
            thin.end = True
            self.queue = [thin]
            return t
        if t.kind == "remixed" and L in t.text:
            s = t.text.replace(L, "")
            if len(letters(s)) >= 2:
                return Token(s, "remixed", t.mode, t.heat, t.recipe + f" → slenderized (-{L})", t.parents)
        return t if L not in t.text else None

    # ---------- writers ----------
    def eye_pair(self):
        # A sound word first, at equal odds, then one of its partners (so libraries doesn't take over).
        a = self.rng.choice(sorted({x for x, _ in self.eye}))
        b = self.rng.choice([y for x, y in self.eye if x == a])
        heat = self.heat_now()
        toks = [Token(a, "sampled", "eye rhyme", heat, f"eye rhyme: {a} / {b}", [a]),
                Token(b, "sampled", "eye rhyme", heat, f"eye rhyme: {a} / {b}", [b])]
        toks[-1].end = True
        return toks

    def perverb(self):
        firsts = [h for h in self.halves if h["sound_first"] == "y"] or self.halves
        A = self.rng.choice(firsts)
        B = self.rng.choice([h for h in self.halves if h["book"] != A["book"]] or self.halves)
        words = A["first"].split() + [A["hinge"]] + B["second"].split()
        heat = self.heat_now()
        recipe = f"perverb: {A['first']} {A['hinge']} | {B['second']} ({A['sentence_id']} + {B['sentence_id']})"
        toks = [Token(w, "sampled", "perverb", heat, recipe, [w]) for w in words]
        toks[-1].end = True        # the printer starts a new line after each perverb
        return toks

    def heat_now(self):
        return self.start_heat + (1 - self.start_heat) * ((self.n % self.cycle) / self.cycle)

    # ---------- the stream ----------
    def __next__(self):
        if self.count and self.count % self.stretch == 0 and not self.queue and len(self.cons) > 1:
            self.next_stretch()
        self.count += 1
        if self.queue: return self.queue.pop(0)
        if self.cur == "eye-rhymes" and self.eye:
            self.n += 1; self.queue = self.eye_pair(); return self.queue.pop(0)
        if self.cur == "morphemes":
            # Not an Oulipo constraint: the morpheme combiner (morphemes.py), a stretch of brand-new words.
            if not hasattr(self, "combiner"):
                from morphemes import Combiner
                self.combiner = Combiner(self.c, self.rng)
            self.n += 1
            t = self.combiner.token(heat=self.heat_now())
            if t: self.last = t.text; return t
        if self.cur == "perverbs" and self.halves:
            self.n += 1; self.queue = self.perverb(); return self.queue.pop(0)
        for _ in range(30):
            n0 = self.n
            t = super().__next__()
            if self.cur == "n+7": t = self.n_plus_7(t)
            elif self.cur == "slenderizing": t = self.slenderize(t)
            # Keep it if it obeys the rule and isn't the word just printed.
            if t is not None and self.allow(t.text) and t.text != getattr(self, "last", None): break
            self.n = n0                         # a refused word doesn't move the cycle on
        else:
            w = self.sample_word(); t = Token(w, "sampled", MODE_FALLBACK, self.heat_now(), "", [w])
        t.recipe = f"[{self.cur}{' ' + str(self.choice) if self.choice and self.cur not in ('measures',) else ''}] " + t.recipe
        self.last = t.text
        if self.cur == "measures":
            # Snowball: next word one letter longer; past 16, or when no word is that long, start again at 3.
            self.choice += 1
            if self.choice > 16 or not any(len(letters(w)) == self.choice for w in self.all_words): self.choice = 3
            self.restrict()
        return t

MODE_FALLBACK = "enhances"
