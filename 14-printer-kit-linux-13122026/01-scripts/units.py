"""Word -> syllables, morphemes, phonemes. Pure standard-library Python.
Phonemes use the CMU Pronouncing Dictionary when available (a cmudict.dict file in
the project folder, or `pip3 install cmudict`); otherwise a rough letter-to-sound fallback."""
# ─────────────────────────────────────────────────────────────────────────────
# DECOMPOSITION RULES, used by step 3 (03_decompose.py) and by the remixer.
# Three functions split a word: syllabify() into syllables, morphemes() into
# prefixes/roots/suffixes, phonemes() into sounds. respell() turns sounds back
# into letters. No outside libraries: plain Python only.
# ─────────────────────────────────────────────────────────────────────────────
#
# Text patterns (regular expressions).
import re
# A convenient way to work with file paths.
from pathlib import Path

# The letters treated as vowels when finding syllables (y included).
VOWELS = "aeiouy"
# Consonant clusters that can start an English syllable (b, bl, str, squ…).
# The list continues on the next line; .split() turns it into separate items.
ONSETS = set("""b c d f g h j k l m n p qu r s t v w x y z bl br ch cl cr dr dw fl fr gl gn gr kl kn kr ph pl
 pr sc sch scr sh shr sk sl sm sn sp sph spl spr squ st str sw th thr tr tw wh wr""".split())

# The same list minus clusters beginning with s (sp, st, str…), except sh/shr.
# Inside a word these s-clusters are split, so "whisper" is whis·per, not whi·sper.
MEDIAL_ONSETS = {o for o in ONSETS if not (o.startswith("s") and len(o) > 1 and o not in ("sh", "shr"))}

# SYLLABLES. Split a word into syllables by its spelling. Returns a list.
def syllabify(word):
    """Heuristic orthographic syllables: vowel nuclei + maximal-onset consonant split."""
    # The syllables found so far.
    out = []
    # Hyphenated words (tam-tam) are split into parts and each part is handled alone.
    for part in word.split("-"):
        # The part being worked on.
        w = part
        # Skip empty parts (e.g. from a double hyphen).
        if not w: continue
        # A plural s set aside, if the word ends in a silent -es.
        plural = ""
        # Vowel + consonant + "es" at the end (tones, phones), or ng/nc + "es" (ranges):
        # the e is silent…
        if re.search(r"[aeiou][^aeiousxzhgcy]es$", w) or re.search(r"[^aeiou](?:ng|nc)es$", w):
            # …so set the s aside and work on the word without it.
            plural, w = "s", w[:-1]                       # tones -> tone + s
        # Find each vowel group (the core of a syllable): a run of a/e/i/o/u, or a y that
        # acts as a vowel (after a consonant and not before a vowel, or at the very end).
        # Each is recorded as its start and end position.
        nuc = [m.span() for m in re.finditer(r"[aeiou]+|(?<=[^aeiou])y(?![aeiou])|y$", w)]
        # split hiatus like i+o (audio), e+o (stereo), u+a (actual)
        # The vowel groups after splitting pairs that are said separately.
        spans = []
        # For each vowel group's start (s) and end (e):
        for s, e in nuc:
            # its letters,
            seg = w[s:e]
            # look for i before a/o/u, e before o, or u before a (au·di·o, ste·re·o, ac·tu·al).
            m = re.search(r"(i)(?=[aou])|(e)(?=o)|(u)(?=a)", seg)
            # If found in a group of 2+ vowels, and not after q or g (qu, gu are one sound),
            # and, for i, not after t/s/c/x (so -tion, -sion, -cious stay whole):
            if m and len(seg) > 1 and not (s > 0 and w[s-1] in "qg") \
               and not (m.group(1) and s > 0 and w[s-1] in "tscx"):
                # split the group in two at that point;
                k = s + m.end(); spans += [(s, k), (k, e)]
            # otherwise keep the vowel group whole.
            else: spans.append((s, e))
        # silent final e (rustle keeps 'le' as a syllable; tone/drone do not)
        # If the word has more than one vowel group, ends in a single e after a consonant,
        # and doesn't end in consonant + le, that final e is silent (drone, tone)…
        if len(spans) > 1 and spans[-1] == (len(w)-1, len(w)) and w.endswith("e") \
           and w[-2] not in VOWELS and not re.search(r"[^aeiou]le$", w):
            # …so it doesn't count as a syllable. (rustle keeps -le: rus·tle.)
            spans.pop()
        # No vowel at all (e.g. 'hm'): the whole part is one syllable.
        if not spans: out.append(w + plural); continue
        # Where each syllable starts; the first starts at position 0.
        cuts = [0]
        # Look at each pair of neighbouring vowel groups:
        for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
            # the consonants between them (the cluster),
            cl = w[e1:s2]
            # how many of those consonants stay with the earlier syllable (none, so far).
            k = 0
            # Try giving the next syllable all the consonants, then all but the first, and so on;
            # the first ending that is a legal syllable start wins (the "maximal onset" rule).
            for i in range(len(cl)+1):                 # longest legal onset
                if cl[i:] == "" or cl[i:] in MEDIAL_ONSETS: k = i; break
            # The next syllable starts there.
            cuts.append(e1 + k)
        # Cut the word at those points into syllables (dropping any empty piece).
        syl = [w[a:b] for a, b in zip(cuts, cuts[1:] + [len(w)]) if w[a:b]]
        # Put the set-aside plural s back on the last syllable (to·ne + s → tones).
        syl[-1] += plural
        # Add this part's syllables to the result.
        out += syl
    # Hand back all the syllables.
    return out

# MORPHEMES. Three lists, each sorted longest first so the longest match wins
# ("electro" is tried before "e…"). PREFIXES: 51 word beginnings.
PREFIXES = sorted("""un in im il ir non re de dis pre post sub super inter trans electro psycho bio
 geo micro macro multi poly mono stereo tele radio phono audio aero hyper infra ultra over under
 out en em co counter anti proto para meta extra intra homo hetero sym syn quadra""".split(), key=len, reverse=True)
# SUFFIXES: 59 word endings, from plurals (s) to word-forming endings (-phone, -scape).
SUFFIXES = sorted("""s es ed ing ings er ers est ly ness ment ments tion tions sion ation ations ity ities
 ive ous ious al ally ical ic ics ism ist ists able ible ance ence ant ent ize ise ization isation
 ology ography graph graphy phone phones phonic phonics phony scape scapes sphere ure y le les
 ful less ish""".split(), key=len, reverse=True)
# ROOTS: 41 roots, mostly about sound, looked for inside what remains.
ROOTS = sorted("""phon sono soni sonor audi aur acous acoust echo reson verber reverb ton voc voic vox
 cant chant harmon melod rhythm tympan cochle murmur susurr whisp rumbl rustl crackl clang hum buzz
 drone noise loud sound hear listen ear head micro""".split(), key=len, reverse=True)

# Split a word into prefixes, a core (possibly split around a root) and suffixes.
def morphemes(word):
    """Affix stripping around a root; known sound roots split compounds (head+phone+s)."""
    # The pieces found.
    parts = []
    # Each part of a hyphenated word is handled separately.
    for w in word.split("-"):
        # The prefixes and suffixes found for this part.
        pre, suf = [], []
        # Up to two prefixes:
        for _ in range(2):
            # the longest listed prefix the word starts with, if at least 4 letters would remain;
            p = next((p for p in PREFIXES if w.startswith(p) and len(w) - len(p) >= 4), None)
            # none found: stop looking.
            if not p: break
            # Record it and remove it from the word.
            pre.append(p); w = w[len(p):]
        # A word ending in a silent -es (not after s/x/z, not -ies, more than 4 letters)…
        if re.search(r"[^sxz]es$", w) and len(w) > 4 and not w.endswith("ies"):
            # …loses only its s: tones → tone +s, noises → noise +s.
            suf.insert(0, "s"); w = w[:-1]                 # tones -> tone +s, noises -> noise +s
        # Up to three suffixes, from the end inwards:
        for _ in range(3):
            # the longest listed suffix the word ends with, if at least 3 letters would remain,
            # and never a second plural if one was already removed;
            s = next((s for s in SUFFIXES if w.endswith(s) and len(w) - len(s) >= 3
                      and not (suf and s in ("s", "es"))), None)
            # none found: stop looking.
            if not s: break
            # Record it (in front of any found earlier) and remove it from the word.
            suf.insert(0, s); w = w[:-len(s)]
        # What's left is the core.
        core = [w]
        # If the core is itself a listed root, leave it whole. Otherwise look for the
        # longest listed root inside it.
        r = None if w in ROOTS else next((r for r in ROOTS if r in w and r != w), None)
        # If one is found:
        if r:
            # where it starts,
            i = w.index(r)
            # split the core into before-root, root, after-root (dropping empty pieces).
            core = [x for x in (w[:i], r, w[i+len(r):]) if x]
        # Prefixes print with a trailing +, suffixes with a leading +.
        parts += [p + "+" for p in pre] + core + ["+" + s for s in suf]
    # Hand back all the pieces in order.
    return parts

# PHONEMES. Sounds are written in ARPAbet, the CMU Pronouncing Dictionary's code:
# one or two capital letters per sound (SH, AE…); a digit after a vowel marks stress
# (1 main, 2 secondary, 0 none).
# ---------------- phonemes ----------------
# The dictionary, loaded once on first use and then kept in memory.
_CMU = None
# Load the CMU dictionary if it can be found.
def _load_cmu():
    # Use the shared dictionary variable above, not a new local one.
    global _CMU
    # Already loaded (even if empty): reuse it.
    if _CMU is not None: return _CMU
    # Start with an empty dictionary.
    _CMU = {}
    # A toolkit for reading environment settings.
    import os
    # Where to look: the CMUDICT setting if you've set one, otherwise cmudict.dict
    # in the project folder.
    here = Path(os.environ.get("CMUDICT", Path(__file__).resolve().parent.parent / "cmudict.dict"))
    # If anything below fails, carry on with what we have.
    try:
        # If the dictionary file exists:
        if here.exists():
            # read it line by line;
            for line in here.read_text(encoding="utf-8", errors="ignore").splitlines():
                # each line is a word followed by its sounds; anything after # is a comment;
                w, *ph = line.split("#")[0].split()
                # keep each word's first pronunciation (alternatives are listed as word(2) and skipped).
                if "(" not in w: _CMU.setdefault(w, ph)
        # No file: try the installed Python package instead.
        else:
            # (Only present if you've run pip3 install cmudict.)
            import cmudict                                   # pip3 install cmudict
            # Keep each word's first pronunciation.
            for w, prons in cmudict.dict().items(): _CMU[w] = prons[0]
    # Neither available:
    except Exception:
        # do nothing; the rough rules below will be used.
        pass
    # Hand back the dictionary (possibly empty).
    return _CMU

# Fallback spelling-to-sound rules, used only when a word isn't in the dictionary.
# Each pair is a spelling and the sounds it usually makes, e.g. "tion" → SH AH0 N.
# Multi-letter spellings are listed first; single letters last.
G2P = [("tion","SH AH0 N"),("sion","ZH AH0 N"),("ough","AO1"),("igh","AY1"),("tch","CH"),("dge","JH"),
 ("ch","CH"),("sh","SH"),("th","TH"),("ph","F"),("wh","W"),("ck","K"),("ng","NG"),("qu","K W"),
 ("ee","IY1"),("ea","IY1"),("oo","UW1"),("ou","AW1"),("ow","OW1"),("oi","OY1"),("oy","OY1"),
 ("ai","EY1"),("ay","EY1"),("au","AO1"),("aw","AO1"),("er","ER0"),("ir","ER1"),("ur","ER1"),
 ("ar","AA1 R"),("or","AO1 R"),("le","AH0 L"),("x","K S"),("a","AE1"),("e","EH1"),("i","IH1"),
 ("o","AA1"),("u","AH1"),("y","IY0"),("b","B"),("d","D"),("f","F"),("h","HH"),("j","JH"),("k","K"),
 ("l","L"),("m","M"),("n","N"),("p","P"),("r","R"),("s","S"),("t","T"),("v","V"),("w","W"),("z","Z")]

# The long sound each vowel letter makes before a silent e (a in 'tape' → EY).
LONG = {"a": "EY1", "e": "IY1", "i": "AY1", "o": "OW1", "u": "UW1"}
# Guess a word's sounds from its spelling with the rules above. Rough, by design.
def _rules(word):
    # Collapse doubled consonants (ll → l, ss → s) and drop hyphens.
    w = re.sub(r"([bdfgklmnprstz])\1", r"\1", word.replace("-", ""))
    # Position of a vowel made long by a silent final e; -1 means none.
    long_at = -1
    # Vowel + one consonant + e (+ optional s) at the end, as in drone, tones.
    m = re.search(r"([aeiou])[^aeiouy]e(s?)$", w)
    # If found in a word of 4+ letters, and not a consonant + le ending:
    if len(w) > 3 and m and not re.search(r"[^aeiou]le$", w):
        # remember the vowel's position and remove the silent e (keeping any final s).
        long_at = m.start(1); w = w[:m.end(1)+1] + m.group(2)
    # The sounds found, and our position in the word.
    ph, i = [], 0
    # Walk through the word from left to right:
    while i < len(w):
        # the vowel marked long: use its long sound and move on one letter;
        if i == long_at: ph.append(LONG[w[i]]); i += 1; continue
        # otherwise try every rule of 2+ letters that matches here ("le" only at the
        # very end of the word, or before a final s);
        hit = next(((g, p) for g, p in G2P if len(g) > 1 and w.startswith(g, i)
                    and (g != "le" or w[i+2:] in ("", "s"))), None)
        # a match: add its sounds and skip past those letters;
        if hit: ph += hit[1].split(); i += len(hit[0]); continue
        # c before e/i/y sounds like S (voice), otherwise like K (click);
        if w[i] == "c": ph.append("S" if w[i+1:i+2] in ("e","i","y") else "K"); i += 1; continue
        # g before e/i/y sounds like JH (gentle), except at the start; otherwise G;
        if w[i] == "g": ph.append("JH" if w[i+1:i+2] in ("e","i","y") and i else "G"); i += 1; continue
        # otherwise look up the single letter;
        hit = next(((g, p) for g, p in G2P if len(g) == 1 and w[i] == g), None)
        # add its sounds if it has a rule (letters without one are silent);
        if hit: ph += hit[1].split()
        # move on one letter.
        i += 1
    # Hand back the guessed sounds.
    return ph

# Get a word's sounds, from the dictionary if possible.
def phonemes(word):
    """Return (phoneme list in ARPAbet, source) where source is 'cmu' or 'rules'."""
    # Load the dictionary (once).
    cmu = _load_cmu()
    # If there is one:
    if cmu:
        # hyphenated words are looked up part by part;
        parts = word.split("-")
        # if every part is in the dictionary,
        if all(p in cmu for p in parts):
            # join their sounds and say they came from the dictionary.
            return [x for p in parts for x in cmu[p]], "cmu"
    # Otherwise use the rough rules, and say so.
    return _rules(word), "rules"

# Respelling: each sound turned back into ordinary letters, so a word built from
# sounds can be printed (AY → igh, SH → sh, AE → a…).
# ARPAbet -> a plain, readable spelling for printing phoneme-built words
RESPELL = {"AA":"ah","AE":"a","AH":"u","AO":"aw","AW":"ow","AY":"igh","EH":"e","ER":"er","EY":"ay",
 "IH":"i","IY":"ee","OW":"oh","OY":"oy","UH":"oo","UW":"oo","B":"b","CH":"ch","D":"d","DH":"th",
 "F":"f","G":"g","HH":"h","JH":"j","K":"k","L":"l","M":"m","N":"n","NG":"ng","P":"p","R":"r","S":"s",
 "SH":"sh","T":"t","TH":"th","V":"v","W":"w","Y":"y","Z":"z","ZH":"zh"}
# Turn a list of sounds into printable letters.
def respell(ph):
    # For each sound, drop its stress digit, look up its letters (nothing if unknown),
    # and join them into one word.
    return "".join(RESPELL.get(re.sub(r"\d", "", p), "") for p in ph)
