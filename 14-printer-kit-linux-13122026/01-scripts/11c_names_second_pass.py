#!/usr/bin/env python3
"""Names, second pass (3 Dec 2026). Found in the 3D viewer: bray's neighbours were Imogen, Abdul, Markus, Larissa…,
rare names the first tagging pass never caught. This lists every vocabulary word the books capitalise mid-sentence at
least 80% of the time that isn't already decided in names_review.tsv, with a first-pass decision, in
03-lexicon/names_second_pass.tsv (word, forms, uses, capitalised, decision, kind, why, tags, example):
  replace   swapped for its kind (<person>, <place>, <org>, <event>), like the first sheet
  remove    taken out: titles left without a name (Dr, Mrs, Mr)
  keep      stays a word: peoples, languages and religions (French, Cree, Zen), idea-adjectives (Hegelian), sound
            terms (Doppler, Dolby), German nouns (Welt, Menschen), titles of works, and anything the tagger calls a
            nationality, language or work
The kind comes from spaCy (en_core_web_sm) voting over up to 6 sentences per word. Edit decision and kind by hand;
a rebuild keeps them. names_apply.py reads it. Months are not listed: numwords.py turns them into <num>."""
import csv, re, sys, json, collections
from pathlib import Path
BASE = Path(__file__).resolve().parent.parent; LEX, CORPUS = BASE / "03-lexicon", BASE / "02-corpus"
OUT = LEX / "names_second_pass.tsv"
rd = lambda n, q=csv.QUOTE_MINIMAL: list(csv.DictReader(open(LEX / n, encoding="utf-8"), delimiter="\t", quoting=q))
V = {r["word"]: int(r["uses"]) for r in rd("vocabulary.tsv")}
C = {r["word"]: float(r["capitalised_share"]) for r in rd("capitals.tsv")}
first = {r["name"].lower().replace("’", "'") for r in rd("names_review.tsv", csv.QUOTE_NONE)}
old = {r["word"]: r for r in rd("names_second_pass.tsv", csv.QUOTE_NONE)} if OUT.exists() else {}
MONTHS = set("january february march april may june july august september october november december".split())
cand = {w for w, u in V.items() if not w.startswith("<") and C.get(w, 0) >= 0.8 and w not in first and w not in MONTHS}

forms, ctx = collections.defaultdict(collections.Counter), collections.defaultdict(list)
CAP = re.compile(r"(?<![\w’'-])([A-ZÀ-ÖØ-Þ][\w’'-]*)")
for p in sorted(CORPUS.glob("*.txt")):
    t = re.sub(r"\s+", " ", p.read_text(encoding="utf-8"))
    for m in CAP.finditer(t):
        w = m.group(1).lower().replace("’", "'").rstrip("'s") if m.group(1).lower().endswith(("’s", "'s")) else m.group(1).lower().replace("’", "'")
        if w in cand:
            forms[w][m.group(1)] += 1
            if len(ctx[w]) < 6 and m.start() > 120: ctx[w].append(t[m.start() - 120: m.end() + 100])

import spacy
nlp = spacy.load("en_core_web_sm", disable=["parser", "lemmatizer"])
KIND = {"PERSON": "<person>", "GPE": "<place>", "LOC": "<place>", "FAC": "<place>", "ORG": "<org>", "EVENT": "<event>"}
tags = collections.defaultdict(collections.Counter)
items = [(w, c) for w in sorted(cand) for c in ctx[w]]
for (w, c), doc in zip(items, nlp.pipe([c for _, c in items], batch_size=64)):
    lab = next((e.label_ for e in doc.ents if w in e.text.lower().replace("’", "'")), "none")
    tags[w][lab] += 1

TITLES = {"dr", "mrs", "mr", "ms", "prof", "mme", "messrs", "mlle", "esq"}
ADJ = re.compile(r"(?:ian|ians|ean|eans|ese|ish|ic|ics|ist|ists|ism|isms|ite|ites)$")
PEOPLES = set("""french greek latin dutch czech arab arabs jew jews hebrew zen hindu hindus muslim muslims moslem moslems sufi
 cree inuit ojibwa soviet soviets nazi nazis afghan thai swiss maori yoruba zulu bantu sanskrit yiddish urdu hindi swahili
 kaluli dogon hopi navajo zuni sioux iroquois cherokee bedouin roma basque catalan quaker quakers protestant protestants
 jesuit jesuits buddha buddhism dao tao taoist hasidic sephardic ashkenazi pakistani iraqi israeli saudi kurd kurds""".split())
TERMS = set("""doppler fourier dolby moviola x-ray bible testament christmas easter god god's oedipal platonism grammatology
 americana dionysus apollo orpheus muzak theremin walkman technicolor cinemascope vitaphone foley eurydice psyche eros
 logos ego id superego dasein""".split())
DAYS = set("monday tuesday wednesday thursday friday saturday sunday sundays week-day".split())
PEOPLE_MAN = re.compile(r"^(?:english|french|irish|dutch|scots|welsh|country|towns|clans|kins|church|states|noble)(?:man|men|woman|women)$")
ACRO = re.compile(r"(?:[A-Z][a-z]?){1,}[A-Z][A-Za-z]*s?|[A-Z]{2,}s?")
KEY = re.compile(r"-(?:major|minor|flat|sharp)$")
GERMAN = re.compile(r"\b(?:der|die|das|und|ist|nicht|des|den|dem|ein|eine|zu|mit|von|sich|als|auch|wie)\b")
rows = []
for w in sorted(cand, key=lambda w: -V[w]):
    t = tags[w]; top, n = (t.most_common(1)[0] if t else ("none", 0)); ex = ctx[w][0] if ctx[w] else ""
    german = sum(len(GERMAN.findall(c)) for c in ctx[w]) >= 4
    if w in TITLES: dec, kind, why = "remove", "", "title left without a name"
    elif w in PEOPLES or PEOPLE_MAN.search(w) or (ADJ.search(w) and top != "PERSON"): dec, kind, why = "keep", "", "people, language or idea-adjective"
    elif w in DAYS: dec, kind, why = "keep", "", "a day of the week"
    elif ACRO.fullmatch(forms[w].most_common(1)[0][0] if forms[w] else ""): dec, kind, why = "keep", "", "acronym or abbreviation (left as a word, like the first sheet's)"
    elif KEY.search(w): dec, kind, why = "keep", "", "a key or a note"
    elif w in TERMS: dec, kind, why = "keep", "", "a term, a myth figure or a sound technology"
    elif german: dec, kind, why = "keep", "", "German noun (German capitalises nouns)"
    elif top in ("NORP", "LANGUAGE", "WORK_OF_ART", "PRODUCT", "LAW"): dec, kind, why = "keep", "", f"tagged {top}"
    elif top in KIND: dec, kind, why = "replace", KIND[top], f"tagged {top} {n} of {sum(t.values())}"
    else: dec, kind, why = "replace", "<person>", "no tag; capitalised, so most likely a name"
    if w in old and old[w]["decision"] != old[w].get("auto", ""):     # a hand edit survives a rebuild
        dec, kind = old[w]["decision"], old[w]["kind"]
    fs = " ".join(f for f, _ in forms[w].most_common(4)) or w.capitalize()
    rows.append([w, fs, V[w], f"{C.get(w, 0):.2f}", dec, kind, why, " ".join(f"{k}:{v}" for k, v in t.most_common(3)), dec,
                 re.sub(r"[\t\"]", " ", ex).replace("“", "‘").replace("”", "’")])
with open(OUT, "w", encoding="utf-8") as f:
    f.write("word\tforms\tuses\tcapitalised\tdecision\tkind\twhy\ttags\tauto\texample\n")
    for r in rows: f.write("\t".join(map(str, r)) + "\n")
cnt = collections.Counter(r[4] for r in rows)
print(f"{len(rows)} words: {dict(cnt)}; uses replaced: {sum(r[2] for r in rows if r[4] == 'replace'):,}")
for d in ("replace", "keep", "remove"):
    print(f"  {d}: " + ", ".join(r[1].split()[0] for r in rows if r[4] == d)[:600])
