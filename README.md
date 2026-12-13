# The Ear Wants to Name Flowers

Justin Enoch, 2026. Installed at Gallery ARKA, Vilnius, December 2026.

How is sound enhanced, reversed, retrieved and rendered obsolete in the vocal imagination? A thermal receipt
printer and a text classifier mutate the morphology of a sonic language corpus, sorting, breaking down and
rebuilding its components, pushing language to overheating.

The words come from a library of about 75 books on sound, listening, metaphor and philosophy. Five word-embedding
models (SGNS, FastText, GloVe, PPMI, LSA, 50 bootstrap runs each) measure where every word sits in relation to
seven ideas of what sound is: an event, a wave, a sensation, an object, a flux, music, a voice. The printer
streams words from the library, then brand-new words smashed together from its morphemes, under Oulipo
constraints, until every word is a coinage. Each cycle one of the seven ideas becomes "sound": it pulls the
words toward it, and each word's print style shows how near it sits.

## What is here
| Path | What it is |
|---|---|
| `00-README.md` | The full method: every step of the pipeline, in order |
| `01-scripts/` | The pipeline, every line commented |
| `07-printing/` | The printer's ESC/POS reference and specimen scripts (SHUAIGUO POS-8370, 80 mm) |
| `14-printer-kit-linux-13122026/` | The printer as installed: scripts, word tables, and the gallery service (`08-gallery/`) |
| `12-visuals/` | The style key and a receipt of morpheme coinages, drawn from the printer's own bytes |

## Not here
The books themselves, the training text, the trained models and the print logs. The books are not mine to
publish, and the logs and some tables quote them. So the public kit has no perverbs (the half-sentences they are
built from), and the context column of `candidates.tsv` and `labels.tsv` is empty. The rest of the kit runs as
installed: `python3 01-scripts/05_print_stream.py --mix ramp --count 40` inside the kit prints 40 words in the terminal.
