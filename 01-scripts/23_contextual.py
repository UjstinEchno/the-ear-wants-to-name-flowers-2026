#!/usr/bin/env python3
"""Contextual embeddings for the cusp experiment (3 Dec 2026): one position for each USE of a target word, from a
transformer that reads the whole sentence (BERT, bert-base-uncased; Devlin et al. 2019), instead of averaging the
library's static positions of its neighbours. Reads 12-visuals/uses_for_contextual.json (made by 22_cusp.py),
writes 12-visuals/contextual_vectors.npz (one 768-number vector per use, same order). Then run 22_cusp.py again.
Note: BERT was trained on English Wikipedia and a large book collection: this is the internet's ear (doc 04, §6),
reading the library's sentences. The static models remain the library's own ear.
Run on the Mac (needs internet once, to download the model, about 440 MB):
    pip3 install torch transformers
    python3 01-scripts/23_contextual.py"""
import json, re, csv, time
from pathlib import Path
import numpy as np, torch
from transformers import AutoTokenizer, AutoModel
BASE = Path(__file__).resolve().parent.parent
uses = json.loads((BASE / "12-visuals" / "uses_for_contextual.json").read_text(encoding="utf-8"))
# the training text spells the American way (spellings.tsv): look for the book's own spelling too
brit = {}
for r in csv.DictReader(open(BASE / "03-lexicon" / "spellings.tsv", encoding="utf-8"), delimiter="\t"):
    brit.setdefault(r["american"], []).append(r["british"])
dev = "mps" if torch.backends.mps.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained("bert-base-uncased"); model = AutoModel.from_pretrained("bert-base-uncased").to(dev).eval()
print(f"{len(uses):,} uses on {dev}")
out = np.zeros((len(uses), 768), dtype=np.float32); found = np.zeros(len(uses), dtype=bool); t0 = time.time()
B = 32
for k in range(0, len(uses), B):
    batch = uses[k:k + B]
    spans = []
    for u in batch:
        forms = [u["word"]] + brit.get(u["word"], [])
        m = re.search(r"(?<![\w-])(?:" + "|".join(re.escape(f) for f in forms) + r")(?![\w-])", u["sentence"], re.I)
        spans.append((m.start(), m.end()) if m else None)
    enc = tok([u["sentence"] or "." for u in batch], return_tensors="pt", padding=True, truncation=True, max_length=256,
              return_offsets_mapping=True)
    offs = enc.pop("offset_mapping")
    with torch.no_grad():
        hs = model(**{a: b.to(dev) for a, b in enc.items()}, output_hidden_states=True).hidden_states
    H = torch.stack(hs[-4:]).mean(0).cpu().numpy()          # average of the last four layers
    for j, sp in enumerate(spans):
        if not sp: continue
        sel = [i for i, (a, b) in enumerate(offs[j].tolist()) if b > a and a >= sp[0] and b <= sp[1]]
        if sel: out[k + j] = H[j, sel].mean(0); found[k + j] = True
    if k // B % 20 == 0: print(f"  {k + len(batch):,} / {len(uses):,}  ({time.time() - t0:.0f}s)", flush=True)
np.savez_compressed(BASE / "12-visuals" / "contextual_vectors.npz", v=out.astype(np.float16), found=found,
                    sid=np.array([u["sid"] for u in uses]), word=np.array([u["word"] for u in uses]))
print(f"done: {found.sum():,} of {len(uses):,} uses placed, {time.time() - t0:.0f}s")
