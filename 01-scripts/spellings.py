#!/usr/bin/env python3
"""British → American spellings for the training text (3 Dec 2026).
"colour" (158 uses) and "color" (898) would be two words to the models; for the sound-to-colour work they must be one.
The list lives in 03-lexicon/spellings.tsv (british, american, uses of each, rule): delete a row to keep a spelling apart.
Only the training text is changed; the corpus, the remix pool and everything printed keep each book's own spelling
(Varèse's "organised sound" still prints as he wrote it).
Build the list once:  python3 01-scripts/spellings.py --build   (from 03-lexicon/burstiness.tsv, before unifying)
A pair is listed only when both spellings occur in the library, so a rule never invents a word."""
import re, csv, sys
from pathlib import Path
LEX = Path(__file__).resolve().parent.parent / "03-lexicon"
SHEET = LEX / "spellings.tsv"

# -our words: only these stems (so four, your, hour, pour, tour, flour, amour, troubadour are never touched)
OUR = "colour flavour honour labour favour behaviour neighbour rumour vapour odour harbour humour armour clamour " \
      "parlour rancour rigour savour splendour tumour valour vigour fervour ardour candour endeavour saviour demeanour " \
      "dolour succour clangour".split()
# -re → -er: only these (never timbre, genre, cadre, acre, ogre, massacre, mediocre, macabre)
TRE = "centre theatre metre fibre litre spectre sombre calibre lustre meagre sabre mitre sepulchre manoeuvre".split()
# doubled l before -ed/-ing/-er/-ers (travelled → traveled); only these stems (never filled/filed, willing/wiling)
LL = "travel model label signal channel cancel level total fuel dial equal marvel tunnel counsel jewel panel quarrel revel " \
     "shovel swivel unravel yodel pedal rival initial spiral funnel libel chisel snivel grovel duel enamel bevel".split()
WHOLE = {"grey": "gray", "greys": "grays", "greyish": "grayish", "defence": "defense", "offence": "offense",
         "pretence": "pretense", "licence": "license", "programme": "program", "programmes": "programs",
         "judgement": "judgment", "judgements": "judgments", "acknowledgement": "acknowledgment", "mould": "mold",
         "moulded": "molded", "moulding": "molding", "smoulder": "smolder", "smouldering": "smoldering", "plough": "plow",
         "sceptic": "skeptic", "sceptical": "skeptical", "scepticism": "skepticism", "analogue": "analog",
         "analogues": "analogs", "manoeuvre": "maneuver", "jewellery": "jewelry", "storey": "story", "tyre": "tire"}
# -ise words that are -ise in American English too (surprise, enterprise, exercise…), and "analyses" (a plural noun)
ISE_KEEP = re.compile(r"^(?:surpris|enterpris|advertis|advis|compris|compromis|devis|revis|supervis|televis|exercis|"
                      r"franchis|merchandis|improvis|despis|disguis|chastis|appris|excis|incis|circumcis|promis|premis|"
                      r"expertis|demis|exorcis|aris|ris|wis|nois|pois|prais|rais|cruis|bruis|concis|precis|treatis|paradis|"
                      r"repris|sunris|otherwis|likewis|clockwis|vis|chemis|mis|ceris|dis|valis)", re.I)
NOT = {"analyses", "psychoanalyses"}
ENDS = ["", "s", "ed", "ing", "ful", "less", "ist", "ists", "ation", "ations", "ings", "er", "ers", "ly", "ed", "able"]

def candidates(vocab):
    out = {}
    for w in vocab:
        if w in WHOLE: out[w] = (WHOLE[w], "word"); continue
        for st in OUR:
            for e in ENDS + ["ize", "ise", "izing", "ising", "ized", "ised", "ific", "ific", "ite", "ites", "ite", "ous"]:
                if w == st + e: out[w] = (st[:-3] + "or" + e, "-our → -or")
        for st in TRE:
            for e in ["", "s", "d", "-like"]:
                if w == st + e: out[w] = (st[:-2] + "er" + e if e != "d" else st[:-2] + "ered", "-re → -er")
        for st in LL:
            for e in ["led", "ling", "ler", "lers", "lings"]:
                if w == st + e: out[w] = (st + e[1:], "doubled l")
        m = re.fullmatch(r"([a-z-]{3,})is(e|ed|es|ing|ation|ations|er|ers|able)", w)
        if m and not ISE_KEEP.match(w) and w not in NOT: out.setdefault(w, (m.group(1) + "iz" + m.group(2), "-ise → -ize"))
        m = re.fullmatch(r"([a-z-]{2,})ys(e|ed|es|ing|er|ers)", w)
        if m and w not in NOT: out.setdefault(w, (m.group(1) + "yz" + m.group(2), "-yse → -yze"))
    return out

def load():
    if not SHEET.exists(): return {}
    return {r["british"]: r["american"] for r in csv.DictReader(open(SHEET, encoding="utf-8"), delimiter="\t")}

if __name__ == "__main__" and "--build" in sys.argv:
    uses = {r["word"]: int(r["uses"]) for r in csv.DictReader(open(LEX / "burstiness.tsv", encoding="utf-8"), delimiter="\t")}
    rows = [(b, a, uses[b], uses[a], rule) for b, (a, rule) in sorted(candidates(uses).items()) if a in uses and a != b]
    with open(SHEET, "w", encoding="utf-8") as f:
        f.write("british\tamerican\tbritish_uses\tamerican_uses\trule\n")
        for r in rows: f.write("\t".join(map(str, r)) + "\n")
    print(f"{len(rows)} pairs, {sum(r[2] for r in rows):,} uses respelled")
    for rule in sorted({r[4] for r in rows}):
        g = [r for r in rows if r[4] == rule]
        print(f"  {rule} ({len(g)}): " + ", ".join(f"{b}→{a} {n}" for b, a, n, _, _ in sorted(g, key=lambda r: -r[2])[:40]))
