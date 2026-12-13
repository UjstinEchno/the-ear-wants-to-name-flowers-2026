"""The staged cycle (9 Dec 2026, from Justin's whiteboard "one word, step by step").

A cycle is 400 words. Each word comes from one of three sources, in a mix that changes as the cycle goes on:

    words into the cycle   library   morphemes   tetrad
    0-80                     100%        0%        0%
    80-200                    75%       25%        0%
    200-320                   60%       32%        8%
    320-400                   35%       50%       15%

  library     a word from the books, by the neighbour walk (60%) or a jump (40%)
  morphemes   a brand-new word from the morpheme combiner (morphemes.py)
  tetrad      a library or morpheme word changed by the mode of the moment (every 40 words:
              enhances, reverses, retrieves, obsolesces), as in remix.py

On top runs the Oulipo layer: from word 80 on, each of the last three stretches holds one run of 24 words
under a constraint (oulipo.py), placed at random in its stretch, a different constraint each time. Inside
a run the sources are mixed 50 / 40 / 10, and only what obeys the constraint prints (the writers, eye rhymes
and perverbs, write their own). So the layer's share grows as the cycle heats: 20%, 20%, then 30%.

    python3 01-scripts/05_print_stream.py --mix staged            # on the printer
"""
from oulipo import Oulipo, CONSTRAINTS, letters
from remix import Token, MODES

MIX = [(0, 80, (1.0, 0.0, 0.0)), (80, 200, (0.75, 0.25, 0.0)),
       (200, 320, (0.60, 0.32, 0.08)), (320, 400, (0.35, 0.50, 0.15))]
RUN_MIX = (0.50, 0.40, 0.10)
RUN_STRETCHES = [(80, 200), (200, 320), (320, 400)]
SOURCES = ["library", "morphemes", "tetrad"]


class Cycle(Oulipo):
    def __init__(self, run=24, cycle=400, **kw):
        super().__init__([None], stretch=10 ** 9, cycle=cycle, **kw)
        self.run, self.k, self.runs, self.last = run, 0, [], None
        self.pool = [c for c in CONSTRAINTS if c != "morphemes"]

    def plan(self):
        """At the start of each cycle: where the three constraint runs fall, and which constraints they are."""
        names = self.pool[:]
        self.rng.shuffle(names)
        scale = self.cycle / 400
        self.runs = []
        for a, b in RUN_STRETCHES:
            a, b = int(a * scale), int(b * scale)
            self.runs.append((self.rng.randint(a, max(a, b - self.run)), names.pop()))

    def mix_at(self, p):
        q = p * 400 / self.cycle
        return next(m for a, b, m in MIX if a <= q < b)

    def comb(self):
        if not hasattr(self, "combiner"):
            from morphemes import Combiner
            self.combiner = Combiner(self.c, self.rng)
        return self.combiner

    def make(self, src, mode, heat):
        if src == "library":
            w, how = self.next_word()
            return Token(w, "sampled", mode, heat, how, [w])
        if src == "morphemes":
            return self.comb().token(mode=mode, heat=heat)
        # tetrad: a library word or a morpheme word, changed by the mode
        if self.rng.random() < 0.5:
            base, how = self.next_word(); parents = [base]
        else:
            m = self.comb().token(mode=mode, heat=heat)
            if not m: return None
            base, how, parents = m.text, m.recipe, m.parents
        out, op, extra = getattr(self, mode)(base)
        text = out if out.endswith("-") else out.strip("-")
        if self.ok(text.replace(".", "a"), allow_runs=(mode in ("enhances", "retrieves"))) or \
           (op in ("cut off", "worn away") and text.strip("-.") not in self.c.real):
            return Token(text, "remixed", mode, heat, f"{how} → {op}" if how else op, list(dict.fromkeys(parents + extra)))
        return None

    def tag(self, t, name):
        t.pole = getattr(self, "pole", None)
        t.source, t.constraint = getattr(t, "source", "library"), name
        self.last = t.text
        return t

    def __next__(self):
        p = self.k % self.cycle
        if p == 0: self.plan()
        self.k += 1
        run = next((r for r in self.runs if r[0] <= p < r[0] + self.run), None)
        name = run[1] if run else None
        if name != self.cur: self.use(name)
        if self.queue: return self.tag(self.queue.pop(0), name)
        heat = p / self.cycle
        mode = MODES[(p // self.phase) % 4]
        if name == "eye-rhymes" and self.eye:
            self.queue = self.eye_pair(); return self.tag(self.queue.pop(0), name)
        if name == "perverbs" and self.halves:
            self.queue = self.perverb(); return self.tag(self.queue.pop(0), name)
        mix = RUN_MIX if name else self.mix_at(p)
        t = None
        for _ in range(40):
            src = self.rng.choices(SOURCES, mix)[0]
            t = self.make(src, mode, heat)
            if t is None: continue
            if name == "n+7": t = self.n_plus_7(t)
            elif name == "slenderizing": t = self.slenderize(t)
            if t is not None and self.allow(t.text) and t.text != self.last: break
            t = None
        if t is None:
            src = "library"; w = self.sample_word(); t = Token(w, "sampled", mode, heat, "", [w])
        label = src + (f" · {name}" + (f" {self.choice}" if self.choice and name != "measures" else "") if name else "")
        t.recipe = f"[{label}] " + t.recipe
        t.source, t.constraint = src, name
        self.last = t.text
        if name == "measures":
            self.choice += 1
            if self.choice > 16 or not any(len(letters(w)) == self.choice for w in self.all_words): self.choice = 3
            self.restrict()
        return t


# ---------------------------------------------------------------------------------------------------------
# The ramp (13 Dec 2026, Justin at ARKA: "100% morpheme coinages and 100% oulipo constraints by the end of
# the cycle"). Everything climbs together with q, which goes from 0 at the start of a cycle to 1 at 80% of it
# and stays there: the last fifth of every cycle is the hot end, all coinages, all under constraints.
#     library words      1 - q                 (all library at the start, none in the hot end)
#     tetrad words       0.6 q (1 - q)         (a bump in the middle, 15% at its top, none in the hot end)
#     morpheme coinages  the rest              (none at the start, all of them in the hot end)
#     Oulipo constraint  in force with chance q, in runs of --run words laid back to back; from q = 0.9 always
# When coinages are the larger share, the runs use only the constraints a brand-new word can obey: one vowel,
# a missing letter, no tall letters, only the title's letters, exact lengths (5 to 15) and slenderizing (the
# letter taken out of the coinage). N+7, eye rhymes and perverbs need real words, so they come earlier.
# The poles (13 Dec 2026, Justin: a random pole per cycle, pulling the words): at the start of every cycle one of the
# seven ideas of sound (event, wave, sensation, object, flux, music, voice; never the same twice running) becomes
# "sound" for that cycle. It pulls the library words, the walk and the coinage stems toward it (poles.py), and the
# printer's styles show nearness to it instead of to the onomatopoeia centre (05_print_stream.py).
#     python3 01-scripts/05_print_stream.py --mix ramp
# ---------------------------------------------------------------------------------------------------------
import re as _re
COIN_FRIENDLY = ["univocalism", "lipogram", "prisoner", "beau-present", "measures", "slenderizing"]
NEEDS_WORDS = {"n+7", "eye-rhymes", "perverbs"}

class Ramp(Cycle):
    pole = None

    def set_pole(self, name):
        """Make this pole 'sound' for the cycle: weights for sampling, the walk and the coinage stems."""
        import poles
        self.pole = name
        self.pull, self.pull_missing = poles.pull(name)
        if not hasattr(self, "base_weights"): self.base_weights = list(self.all_weights)
        self.all_weights = [b * self.pull.get(w, self.pull_missing) for w, b in zip(self.all_words, self.base_weights)]
        c = self.comb(); c.wt, c.wt_missing = self.pull, self.pull_missing
        self.restrict()

    def neighbour(self, w):
        """The walk, as before, but a neighbour near the cycle's pole is likelier."""
        ears = self.c.nb.get(w)
        if not ears: return None, None
        ear = self.rng.choice(sorted(ears))
        pairs = [(n, c * self.pull.get(n, self.pull_missing)) for n, c in ears[ear] if n in self.ok_set]
        if not pairs: return None, None
        words, cos = zip(*pairs)
        return self.rng.choices(words, cos)[0], ear

    HOT = 0.8   # the share of the cycle it takes to reach 100%

    def q(self, p):
        """How far up the ramp, 0 to 1, at position p (0 to 1) in the cycle."""
        return min(1.0, p / self.HOT)

    def share(self, p):
        """(library, morphemes, tetrad) at position p in the cycle."""
        q = self.q(p)
        lib, tet = max(0.0, 1 - q), 0.6 * q * (1 - q)
        return lib, max(0.0, 1 - lib - tet), tet

    def plan(self):
        """At the start of each cycle: which blocks of --run words are constraint runs, and which constraint each is."""
        import poles
        self.set_pole(self.rng.choice([x for x in poles.POLES if x != self.pole]))
        self.runs, prev = [], None
        for b in range(0, self.cycle, self.run):
            mid = (b + self.run / 2) / self.cycle
            q = self.q(mid)
            if not (q >= 0.9 or self.rng.random() < q): continue
            pool = COIN_FRIENDLY if self.share(mid)[1] >= 0.5 else self.pool
            name = self.rng.choice([c for c in pool if c != prev] or pool)
            self.runs.append((b, name, min(self.run, self.cycle - b))); prev = name

    def coin(self, name, mode, heat):
        """A morpheme coinage that obeys the constraint in force (slenderizing: the letter taken out of it)."""
        # Coinages are 5 to 15 letters: a measure outside that can't be met, so don't search for one.
        if name == "measures" and not 5 <= (self.choice or 0) <= 15: return None
        for _ in range(20000):
            m = self.comb().token(mode=mode, heat=heat)
            if not m: continue
            if name == "slenderizing":
                x = self.choice
                if x not in m.text: continue
                s = m.text.replace(x, "")
                if len(s) < 4 or not _re.search("[aeiouy]", s) or s in self.c.real: continue
                m.recipe += f" -> slenderized (-{x}): {m.text}"; m.text = s
                return m
            if self.allow(m.text): return m
        return None

    def __next__(self):
        p = self.k % self.cycle
        if p == 0: self.plan()
        self.k += 1
        run = next((r for r in self.runs if r[0] <= p < r[0] + r[2]), None)
        name = run[1] if run else None
        hot = run is not None and self.share(run[0] / self.cycle)[1] >= 0.5
        if name != self.cur:
            self.use(name)
            # Coinages are 5 to 15 letters, so the measures start at 5 when coinages lead.
            if name == "measures" and hot: self.choice = 5; self.restrict()
        if self.queue: return self.tag(self.queue.pop(0), name)
        heat = p / self.cycle
        mode = MODES[(p // self.phase) % 4]
        if name == "eye-rhymes" and self.eye:
            self.queue = self.eye_pair(); return self.tag(self.queue.pop(0), name)
        if name == "perverbs" and self.halves:
            self.queue = self.perverb(); return self.tag(self.queue.pop(0), name)
        mix = self.share(heat)
        t = None
        for _ in range(40):
            src = self.rng.choices(SOURCES, mix)[0]
            if src == "morphemes" and name in NEEDS_WORDS: src = "library"
            if src == "morphemes" and name:
                t = self.coin(name, mode, heat)
            else:
                t = self.make(src, mode, heat)
                if t is None: continue
                if name == "n+7": t = self.n_plus_7(t)
                elif name == "slenderizing": t = self.slenderize(t)
            if t is not None and self.allow(t.text) and t.text != self.last: break
            t = None
        if t is None:
            # Nothing obeyed in 40 tries: at the hot end a coinage anyway, earlier a library word.
            if mix[1] >= 0.5 and (t := self.comb().token(mode=mode, heat=heat)): src = "morphemes"
            else:
                src = "library"; w = self.sample_word(); t = Token(w, "sampled", mode, heat, "", [w])
        label = src + (f" · {name}" + (f" {self.choice}" if self.choice and name != "measures" else "") if name else "")
        t.recipe = f"[{label}] " + t.recipe
        t.source, t.constraint, t.pole = src, name, self.pole
        self.last = t.text
        if name == "measures":
            self.choice += 1
            lo, hi = (5, 15) if hot else (3, 16)
            if self.choice > hi or (not hot and not any(len(letters(w)) == self.choice for w in self.all_words)): self.choice = lo
            self.restrict()
        return t
