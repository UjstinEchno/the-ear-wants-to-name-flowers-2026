"""The seven poles on the receipt (13 Dec 2026, Justin: "we really need to do that").
Each pole is an idea of what sound is (step 24, 03-lexicon/sound_poles.tsv): SOUND IS AN EVENT, A WAVE, A SENSATION,
AN OBJECT, A FLUX, MUSIC, A VOICE. 03-lexicon/sound_profiles.tsv gives every word's distance to each pole.
Here every pool word gets a rank per pole among the pool words (0 = nearest that pole, 1 = farthest), so that,
whatever the pole, each print style gets an equal share of the words, as with the onomatopoeia centre before.
pull(): how strongly the current pole draws a word into the stream: exp(-PULL x rank), so the nearest words
come about 20 times as often as the farthest (PULL = 3)."""
import csv, math
from pathlib import Path
LEX = Path(__file__).resolve().parent.parent / "03-lexicon"
POLES = ["event", "wave", "sensation", "object", "flux", "music", "voice"]
PULL = 3.0
_cache = {}

def ranks(key=None):
    """{pole: {word: rank 0..1}} over the pool words (neighbours.tsv). Each word is listed both as written and in
    the one spelling of the training text (colour -> color), so either spelling finds it. key is ignored (kept for callers)."""
    if "r" in _cache: return _cache["r"]
    import spellings
    SP = spellings.load()
    norm = lambda w: SP.get(w.lower().replace("\u2019", "'"), w.lower().replace("\u2019", "'"))
    raw = [r["word"] for r in csv.DictReader(open(LEX / "neighbours.tsv", encoding="utf-8"), delimiter="\t")]
    pool = {norm(w) for w in raw}
    d = {p: {} for p in POLES}
    for r in csv.DictReader(open(LEX / "sound_profiles.tsv", encoding="utf-8"), delimiter="\t"):
        w = norm(r["word"])
        if w not in pool: continue
        for p in POLES:
            try: d[p][w] = float(r[p])
            except (ValueError, KeyError): pass
    out = {}
    for p in POLES:
        order = sorted(d[p], key=d[p].get); n = max(1, len(order) - 1)
        rk = {w: k / n for k, w in enumerate(order)}
        for w in raw:
            if norm(w) in rk: rk.setdefault(w.lower(), rk[norm(w)])
        out[p] = rk
    _cache["r"] = out
    return out

def pull(pole):
    """{word: weight} for the stream's word choice under this pole; words with no measure get the median weight."""
    r = ranks()[pole]
    return {w: math.exp(-PULL * x) for w, x in r.items()}, math.exp(-PULL * 0.5)
