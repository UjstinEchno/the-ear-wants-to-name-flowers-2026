# The Ear Wants to Name Flowers — system v0.2

A pipeline from your sonic-metaphor libraries to an endless thermal-printer stream of
**sampled** words (taken from the books) and **remixed** words (rebuilt from their
syllables, morphemes and phonemes). Plain Python 3, no installs needed for the core.

Full methodology (every step, formula, decision and limitation):
https://claude.ai/artifact/SgEACFnsk2LbVbEg5x1mSW — method version 0.2 = method hash 29c7b0cfff24

Every line of every script carries a plain-language comment: open any file in 01-scripts/ to read the method.
06-archive/NOTES.md says which archived runs are current and which are superseded.

## Nothing is a black box
- `python3 01-scripts/trace.py <word>` — follow any printed word back to its parent words, the texts
  they come from (with counts) and short contexts. Works for corpus words too.
- `06-archive/` — every run of every step files run.json (settings, counts, SHA-256 of inputs and
  outputs), an exact copy of the scripts, and snapshots of your labels. `06-archive/runs.tsv` is the index.
- `05-print-logs/stream-*.tsv` — every printed word with its mode, heat, recipe, parents and sources.
- Every print run records its seed: rerun with `--seed N` and the same settings to replay it exactly.

## What's here
| Path | What it is |
|---|---|
| `00-README.md` | This file: start here |
| `00-run_analysis.sh` | Rebuilds steps 1–4 in one go |
| `01-scripts/` | The pipeline, every line commented (see below) |
| `02-corpus/fields.tsv` | **Genre and field sheet** (1 Dec 2026): each corpus text's genre (fiction / non-fiction / philosophy) and field of research, from the notebook's list (section B, *by source / genre*) plus one proposed field, *Musicology / music cognition*. `fit` = loose marks texts the list doesn't cover well. Edit freely; keyed by text id, so redo it if books are renamed |
| `02-corpus/_ocr/` | OCR cache for books with broken text layers (one file per book, named by fingerprint); never read as corpus texts |
| `02-corpus/` | Plain text of 73 unique books/papers + `manifest.tsv` (duplicates and the one scan flagged); `_superseded/` holds stray copies from earlier runs, never read |
| `09-methods/` | **Methods shelf**: plain text of the papers in `03_Books/13-LLM-Neural-Nets-Embedding` (how to build the system) + `manifest.tsv`. Kept apart from the corpus: never counted, never trained on |
| `03-lexicon/labels.tsv` | **Word sheet**: 1,500 candidate words. Columns `auto` (in/out) and `why` show what step 3 does without you; mark only exceptions in column 2: `n` = keep out, `y` = bring in. The doubtful words come first (picked only for sitting near sound talk). `category` holds a type or direction (resonance / radiation) |
| `03-lexicon/candidates.tsv` | Every candidate sound word, ranked, with its evidence and two short contexts |
| `03-lexicon/pool_neighbours.tsv` | Each pool word's 10 nearest **pool** words in each of the five ears, with cosine (step 26). The printer's neighbour walk reads it |
| `03-lexicon/occurrences.tsv` | For every candidate: each text it appears in, with counts |
| `03-lexicon/units.tsv` | Working set split into syllables · morphemes · phonemes |
| `03-lexicon/syllables.tsv`, `morphemes.tsv`, `phonemes.tsv` | The unit inventories the remixer draws from |
| `04-classifier/sentence_labels.tsv` | **Sentence sheet**: 400 sentences to label (metaphor, domain, tetrad, print) |
| `04-classifier/sentences.tsv` | All 54,434 candidate sentences about sound |
| `04-classifier/<column>/` | What step 7 learned for that column: report, weights, predictions |
| `05-print-logs/` | A TSV of every word each print run produced (text, kind, mode, heat, recipe, parents, sources, style) |
| `07-printing/` | Printer specimen and palette scripts, the ESC/POS command reference, and their byte archive |
| `06-archive/` | The run archive: current runs at the top, earlier versions in `00-superseded/`, `NOTES.md` says which is which |

## Pipeline
1. `01_extract.py` — PDFs via `pdftotext`, EPUBs parsed directly, scans OCR'd with `tesseract` if installed.
   **Broken text layers** (since 1 Dec 2026): PDFs listed in `01-scripts/ocr_list.tsv` (found by fingerprint, so
   renaming is fine) are read by OCR instead of their text layer (`ocr`), or left out as a second copy (`skip`).
   **Columns** (since 2 Dec 2026): `columns` reads a PDF set in side-by-side columns one column at a time
   (`01-scripts/columns.py`, from `pdftotext -layout`), because plain `pdftotext` braids the columns' lines together
   in some articles and catalogues (Boer, Banuelos Loreto, Madupu and Coëgnarts, *Visual Music*).
   OCR is slow (about 1 s a page), so `01-scripts/ocr.py` does it ahead of time and caches each book in
   `02-corpus/_ocr/`: run `python3 01-scripts/ocr.py --budget 150 <pdf>…` until each book says done. Typesetting
   footer lines ("… .indb 23") are removed from every text.
   `--out 09-methods` sends a folder to the methods shelf instead of the corpus (`00-run_analysis.sh` does this
   for folder 13).
   **Then `10_boilerplate.py --apply`** (since 1 Dec 2026, run straight after step 1): removes printing that repeats on
   many pages, which the embeddings would otherwise learn as writing. That means running heads ("THE AUDIBLE PAST", including OCR-garbled ones
   like "24 / Bubba"), page numbers and date stamps, JSTOR watermarks and cover pages, and copyright pages (only in the first 12
   or last 5 pages, so figure credits and music examples stay). Originals are kept in `02-corpus/_raw/`. Everything removed is
   listed in `02-corpus/boilerplate.tsv`. Without `--apply` it only reports. It notices re-extracted texts and starts from those.
   **Names: `11_names.py`** (since 2 Dec 2026, before training): tags people and places with spaCy and writes the review sheet
   `03-lexicon/names_review.tsv` (decision: replace / keep / check; Claude's suggestions for the check rows are in the `claude` column).
   Nothing in the corpus changes; the training text (step 4, to come) swaps the replace rows for `<person>`, `<character>`
   (names that live in the novels) or `<place>`, with `01-scripts/names_apply.py`. That module also keeps names inside sound terms
   (*Doppler effect*, *Helmholtz resonator*), swaps possessives whole (*Deleuze's*) and drops titles (*Mr*, *Mrs*) with the name.
   Myth figures, peoples, idea-adjectives (*Cartesian*) and instruments (*Theremin*) are kept as words.
   Since 2 Dec 2026 (late) organisations become `<org>`, events `<event>` (eras that name a style stay words: *Baroque*, *Fluxus*), and named buildings and venues `<place>`:
   new words should come from sound language, not the world's filing system. Acronyms the books spell out
   (`13_acronyms.py` → `03-lexicon/acronyms.tsv`) can be set to `expand` in the names sheet: "SPL" becomes "sound pressure level".
   Kinds can be changed by hand in the sheet (NJ → `<place>`) and are kept when it's rebuilt.
   **Journals: `12_journals.py`** (since 2 Dec 2026): journal titles in citations ("*Screen* 27.6", "JASA 6.1 (July 1934)") become
   `<journal>` in the training text. Only where cited: the same words in an author's prose stay (*sound studies*, *organised sound*).
   Review sheet `03-lexicon/journals_review.tsv` (decision: cited / replace / keep).
   **Initials and publisher words** (since 2 Dec 2026): `01-scripts/initials.py` removes stray initials ("R. W. Flint" → "Flint";
   never *I*, never a note or a numbered thing: "middle C.", "key of A.", "Plan B."). `01-scripts/publishers.py` removes imprints
   ("University of Chicago Press"), ed./trans./ibid./et al., and pp./vol./no. before a number. Only as bibliography: *the press*,
   *books*, *he said no.* stay. Both are applied by step 4; run either on its own to see what it would remove.
   **Numbers: `01-scripts/numwords.py`** (since 2 Dec 2026): every number becomes `<num>`, in digits (1,200, 1960s, 34n12,
   440Hz) or spelled out ("twenty-five", "two hundred and fifty thousand" is one `<num>`); centuries too ("nineteenth-century"
   → "<num>-century"). Kept as words: *one* on its own, *first* … *twelfth* (a second, a third, a fifth), *zero*, compounds
   (*three-dimensional*, *twelve-tone*) and chord figures (*six-four*). Footnote markers stuck to a sentence end are removed.
2. `02_sound_words.py` — ranks words by how often they sit within 5 words of sound vocabulary,
   plus the seed lexicon (`01-scripts/seeds.py`), sound roots (phon-, son-, audi-, acous-…) and
   onomatopoeic shape. Proper nouns are dropped.
3. `03_decompose.py` — syllables, morphemes and phonemes for the working set. The working set is the
   automatic pick (`01-scripts/autopick.py`: seed words, sound-root words, and words that sit near sound talk),
   **minus your `n` words, plus your `y` words** (since 1 Dec 2026: labels are exceptions, so you only mark what
   you disagree with). Since 4 Dec 2026, where you haven't marked a word, Claude's first-pass mark in the `claude` column
   (`y: …` / `n: …`) counts: the same rule the models use for the pool (step 16), so the printer and the models share one
   pool (1,249 words: the 1,240 measured plus spelling variants and *coo*, *bray*). `--only-labelled` uses exactly your `y` words instead.
   **Labelling in Terminal:** `python3 01-scripts/label_words.py` shows one word at a time with an example from your
   books; press `n` (out), `y` (in), `p` (phrase only: out as a single word, the pair it belongs to is noted, e.g. *acoustic indices*), `?` (unsure), `c` (type a category, e.g. resonance), space (skip), `b` (back), `q` (quit). `--check` steps only through Claude's first-pass marks (the `claude` column); y/n/p/? makes a mark yours. It changes only the row you're on, so edits made elsewhere are kept. Each key is saved straight
   into `labels.tsv`; it starts at the first word you haven't marked.
   **Word groups** (since 2 Dec 2026): `category` is a word's main group, the `also` column (last) its other groups,
   separated by "; " (*arena*: venue_space, also listening_mode). Groups: onomatopoeia, music, acoustics, devices_media,
   signal_processing, listening_mode, venue_space, resonance, radiation, descriptor, voice_speech, practice, body, ontology,
   feeling_affect (feeling words the books use near sound), sound_action, silence_absence, sound_source, time_rhythm,
   noise_politics, relay. The labeller's `c` key sets the main group; type the `also` groups in Numbers.
4. `04_preview.py` — the stream in the terminal: `python3 01-scripts/04_preview.py -n 80 --annotate`
   (`--walk 0` turns the neighbour walk off).
5. `05_print_stream.py` — the stream to the printer. **It never sends a cut command.**
   Each word's style comes from where the models put it (see *Typography* below); `--styles random` for the old
   random palette.

6. `06_sentences.py` — every sentence that mentions sound (54k), OCR debris and references removed,
   plus a 400-row labelling sheet `04-classifier/sentence_labels.tsv`, drawn by rules aimed at metaphor
   (column `drawn_by`): **resonance** (30%) an other-sense word within 3 words of a sound word, leaving out
   conventional pitch words like high, low, sharp, flat; **radiation** (30%) a radiation word with no other
   sound word in the sentence; **simile** (15%) a sound word within 4 words of *like* / *as if* / *as though*;
   **random** (25%) so the classifier also learns how sound is usually written about.
   Columns: `metaphor` (y / n / ? / x = junk), `domain`, `tetrad`, `print` (y/n), `note`. Rerunning never
   touches rows you've labelled; `--more 200` adds rows.
7. `07_train.py` — learns one column of that sheet (`--column metaphor|domain|tetrad|print`) with a
   plain-Python logistic regression on 3–5 letter chunks (roughly morphemes) and whole words. Writes
   `04-classifier/<column>/`: `report.txt` (cross-validated accuracy against the guess-the-commonest baseline),
   `weights.tsv` (every chunk's weight — the whole model), `predictions.tsv` (all 54k sentences scored),
   `uncertain.tsv`, `model.json`. `--append-uncertain 50` adds the 50 sentences it's least sure about to
   your sheet (drawn_by = uncertain:…) for the next round. Needs 10+ rows per label to train.

8. `08_highlights.py` — reads your Zotero highlights (from a copy of `~/Zotero/zotero.sqlite`; Zotero is never
   changed), finds each one in the corpus and marks the sentences it covers: `04-classifier/highlights/`
   `highlight_labels.tsv` (highlighted y/n, colour, your key, comment), `zotero_highlights.tsv` (all of them, as
   Zotero has them), `methods_highlights.tsv` (highlights in the methods shelf, `09-methods/`: a record of how the
   system was built, never used as labels), `unmatched.tsv` (highlights from books in neither). Since 1 Dec 2026 it
   also reads Zotero's change log (`zotero.sqlite-wal`), so recent highlights aren't missed. Your colour key, used from
   31 Oct 2026: **green** sonic-metaphor-adjacent, **orange** actionable strategy, **red** important to the
   essay, **purple** a question. Earlier highlights keep their colour but get no key label.
9. `09_attention.py` — the **attention lexicon** `03-lexicon/attention.tsv`: for every word, how strongly your
   highlights favour it over the sentences around them you read and didn't mark (z above 2 = strong), the
   same per colour, and one highlighted sentence as an example. A count, not a model: step 7 trained on the
   highlights did no better than guessing (see archive/NOTES.md).

14. `14_training_text.py` — **the training text** for the embeddings (step 4 of the plan in doc 04; since 2 Dec 2026).
   Every sentence of every book, cleaned and split as in step 6, OCR debris and reference lines dropped; then names,
   journals and acronyms swapped (`names_apply.py`), publisher words and initials removed, numbers → `<num>`
   (`numwords.py`), web addresses removed, capitals counted, everything lowercased, hyphens and apostrophes kept inside
   words. Writes `10-training-text/books/<book>.txt` (one sentence per line: sentence id, tab, words; the ids are the
   same as in step 6 and 8), `10-training-text/_index.tsv` (each book's field, genre and counts) and
   `03-lexicon/capitals.tsv` (each word's capitalised and ALL CAPS uses: *container* and *conduit* are often in capitals
   because Lakoff writes metaphors that way). A book is redone by itself when its text, the scripts or the sheets change.
   **One spelling** (since 3 Dec 2026): British spellings become American in the training text only (`colour` → `color`,
   `centre` → `center`, `analyse` → `analyze`), from `03-lexicon/spellings.tsv` (468 pairs; delete a row to keep a pair apart).
15. `15_burstiness.py` — `03-lexicon/burstiness.tsv`: every word's uses, number of books, home book and its share, and
   whether it is bursty (20+ uses, 90%+ in one book), with hints for sorting (capitalised share; in the remix pool).
16. `16_vocabulary.py` — the vocabulary all five models learn, fixed once: `03-lexicon/vocabulary.tsv`, every word used 5+
   times in the training text plus every remix-pool word however rare (31,132 words). The 79 rare pool words are listed in
   `03-lexicon/rare_pool_words.tsv`: their positions will be shaky, and the bootstrap spread says how shaky.
17. `17_train.py` — trains one model: `--algo sgns|fasttext|ppmi|lsa|glove --setting fixed|shuffled|bootstrap --seed N`
   → `11-models/<setting>/<algo>/<seed>/vectors.npy` and `run.json`. `18_train_all.py` runs the whole plan in doc 04
   (318 models, about 3 hours), skipping models already done. Needs, once on the Mac: `pip3 install gensim scikit-learn scipy`,
   and GloVe compiled in your home folder: `git clone https://github.com/stanfordnlp/GloVe.git ~/glove && cd ~/glove && make`.
   **Surnames alone** (since 3 Dec 2026): `11b_surnames.py` lists the last word of every swapped full name (*Chion* for
   *Michel Chion*) in `03-lexicon/surnames.tsv`; run it after steps 14–15, then rerun 14.
26. `26_pool_neighbours.py` (since 4 Dec 2026) — `03-lexicon/pool_neighbours.tsv`: for each ear, the 50 bootstrap models
   lined up (Procrustes) and averaged, as for the 3D viewer, then each pool word's 10 nearest pool words. Pool words only,
   so the walk stays in sound language (step 19's neighbours come from the whole vocabulary: *lasers*, OCR debris).
   About 10 s. Rerun it after the models are retrained.
19. `19_measure.py` — reads all the models: each word's distance from the sound centre (the onomatopoeia seeds) and its
   spread over the 50 bootstrap models, per algorithm and together (`03-lexicon/sound_distance.tsv`); each pool word's
   nearest neighbours per algorithm, their stability and the five algorithms' agreement (`03-lexicon/neighbours.tsv`).
27. `27_receipt_mockup.py` (since 8 Dec 2026) — a picture of the receipt from the bytes the stream sends:
   `05_print_stream.py --backend file --out stream.bin --count 220 --seed 11 --rate 500`, then
   `27_receipt_mockup.py stream.bin receipt.png`. Needs Pillow and numpy. Mockups in `12-visuals/receipt-mockup/`.
28. `28_oulipo_tables.py` (since 8 Dec 2026) — tables for the Oulipo constraints: `eye_rhymes.tsv`, `slender.tsv`,
   `perverb_halves.tsv` in `03-lexicon/`. Needs `pip install cmudict` (only here; the printer just reads the tables).
   The constraints live in `01-scripts/oulipo.py`: `05_print_stream.py --oulipo univocalism` (or a comma list, or `all`),
   `--stretch 40` words each when several take turns, `--variant o` / `e` / `l` / `dictionary` / `meaning` to fix a choice.
   Nine: univocalism, lipogram, prisoner, beau-present, measures, n+7, slenderizing, eye-rhymes, perverbs.

**Ear mode.** `python3 01-scripts/03_decompose.py --ear` makes the stream draw on your attention: the words
your highlights favour (z ≥ 1; `--ear-z 2` for only the strongest) plus the sound words that occur in
sentences you highlighted, picked more often the stronger your preference (weight × (1 + z)). Everything
downstream (preview, printing, trace) works as before. Back to the sound-word lexicon: run
`python3 01-scripts/03_decompose.py` without `--ear`. After new highlights in Zotero: rerun steps 8, 9, then 3.

**Two sheets, two jobs.** `03-lexicon/labels.tsv` (words): your `n` and `y` marks shape the remixer's vocabulary.
Its `category` and `also` columns are read by the remixer (since 4 Dec 2026, instead of the seed lists):
words in your *onomatopoeia* group (main or also) give *retrieves* its charms and chants; words in your
*radiation* group are what *obsolesces* erodes.
`04-classifier/sentence_labels.tsv` (sentences): how words are *used* — metaphor or literal, borrowed from
which domain, which tetrad mode.

## Two directions: resonance and radiation
Sonic metaphor moves both ways, and the word categories name the two directions.

- **resonance** (inbound; formerly *crossmodal*): words that come **into** sound from another sense
  or domain: *bright, warm, thick, velvety, grainy, liquid*. A body resonates when outside energy
  sets it vibrating, but only at the frequencies it is built to answer. These are the words that
  found something in sound to vibrate with. Many words from other senses never make the crossing.
- **radiation** (outbound): words that go **out** from sound into thought, feeling, time, social life
  and language: *resonate, overtones, discord, attuned, refrain, outcry*. Radiation spreads from a
  source and weakens with distance. In "the tone of her email" the sound has almost faded; in
  *absurd* (Latin *surdus*, deaf), *obey* (*ob-audire*, to listen toward) and *audit* (a hearing of
  accounts) it has faded completely. Radiation is also heat: the stream runs until language overheats.

The two are a fold as well as a pair: *resonance* is itself one of the most radiated words in the
corpus ("the idea resonates"). Direction is a different question from word type: *loud* is a
descriptor that also radiates ("a loud shirt"). The seed lists can pre-tag only words that belong
to no other group, so in your sheet, tag a word's direction by hand wherever that matters more than its type.
Etymology is the test: *spectral* and *signal* came into sound from sight (*spectrum*, an appearance;
*signum*, a mark) and are resonance words, even when a sentence uses them in their old sense.

Rebuild everything after adding books or labels: `bash 00-run_analysis.sh`
(needs `brew install poppler`; `brew install tesseract` for scans).

## The stream
Modes follow the statement's order, 40 words each: **enhances** (excess: stretch, repeat, stack
suffixes) → **reverses** (complexity: syllables and phonemes reversed, roots piled up) →
**retrieves** (magic: roots doubled, onomatopoeic charms and chants) → **obsolesces**
(confusion: erosion, cut-offs, letters worn to dots). *Heat* climbs from 0.15 to 1.0 over each
400-word cycle: low heat is mostly sampled language, high heat is almost all remix. Then it resets.
Remixes come from a syllable Markov chain, a phoneme trigram chain, morpheme splicing and blends,
and are rejected if they're real corpus words or unpronounceable.

**The neighbour walk** (since 4 Dec 2026). The stream no longer picks every word independently: 6 times in 10
(`--walk 0.6`; `--walk 0` = off) the next word is a neighbour of the last, in one of the five ears chosen at random
(`03-lexicon/pool_neighbours.tsv`), likelier the closer it is. Otherwise it jumps (a weighted pick, as before). So the
receipt wanders through the library's meaning space: *dark → hollow → crack*, *absurd → obey → obedience*. FastText's
steps follow spelling (*echo → echos*), the others follow sense. Blends now join a word and one of its neighbours
(*phoneticians / electroacoustic → phoneticoustic*) instead of two random words. *Obsolesces* starts from one of your
radiation words and the walk carries on from it. The log's recipe shows every step (`walk: rattling → dark (lsa)`).

## Better phonemes (recommended, one command)
Until a pronunciation dictionary is present, phonemes come from rough spelling rules. In this folder:
`curl -o cmudict.dict https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict`
then `python3 01-scripts/03_decompose.py`.

## Connecting the POS-8370
Use **raw** printing only — a driver may add its own cut after every job.

**A. USB through a raw CUPS queue (no installs)**
```
lpinfo -v | grep -i usb                 # copy the usb://… address of the printer
lpadmin -p POS8370 -E -v "usb://…" -m raw   # macOS may warn raw queues are deprecated; it still works
printf 'hello\n\n\n' | lp -d POS8370 -o raw   # test
python3 01-scripts/05_print_stream.py --backend cups --printer POS8370
```
**B. Ethernet (simplest if it's on your network)** — hold FEED while switching on to print the
self-test page with its IP address, then
`python3 01-scripts/05_print_stream.py --backend net --host 192.168.x.x`

**C. USB direct (what's in use)** — `pip3 install pyusb libusb-package` (no Homebrew needed), then
`python3 01-scripts/05_print_stream.py --backend usb`. Remove the printer from System Settings →
Printers & Scanners if macOS added it, so no queue is printing to it at the same time.

**D. Gallery (Linux, since 12 Dec 2026)** — `01-scripts/gallery.py` runs the stream whenever the printer is switched on
(and, optionally, only in gallery hours), stops it cleanly when the printer goes off or at closing, restarts it after
errors, and starts at boot as a service. Installed from the Linux kit (`14-printer-kit-linux-13122026` since 13 Dec 2026, with the seven poles; the 12 Dec kit `13-printer-kit-linux-12122026` is the fallback,
`sh 08-gallery/install.sh`); settings in the kit's `08-gallery/gallery.conf`. See the kit's `00-README-linux.md`, section 0.
The stream now also stops cleanly on SIGTERM and SIGHUP, refuses to write into a plain file under /dev/, prints curly
apostrophes as apostrophes, and saves its log after every word.

Useful options: `--rate 1.5` words/sec, `--gap 3` letters between words and `--air 64` dots fed under every line (since 8 Dec 2026; `--gap 1 --air 0` = the old tight stream), `--layout column` (one word per line),
`--count 200`, `--seed 7` (repeatable run), `--cycle`, `--phase`, `--styles plain`. Stop with Ctrl-C.

## Typography (palette from 25.11.2026; meaning from 4.12.2026)
The palette Justin chose from the printed specimen (`07-printing/`): **reverse**, **underline-thick**,
**size-1x2**, **size-3x3**, **size-1x4**, **size-4x1**, **upside-down**, **spacing-0** (the plain word) and
**spacing-24** (letters pulled apart).

**Styles with meaning (default since 4 Dec 2026).** Print density follows nearness to sound, as in the viewers
(near prints solid, far prints faint). Two measures from step 19, each as a rank among the pool words (so every style
gets an equal share): *distance* from the sound centre, and *spread* (how much that distance moves across the 50
bootstrap models). The least sure tenth prints **upside-down** (the ears can't agree where it sits: *gurgle*,
*poignance*, *hummingbirds*). The rest by distance, in eight bands from most ink to least: **reverse** (*bells,
buzzing, humming, husky*) → **size-3x3** → **size-1x4** → **underline-thick** → **size-1x2** → **spacing-0** →
**size-4x1** → **spacing-24** (*audition, auditory, composition, concert*: the words about sound, farthest from it).
A remixed word takes the average rank of its parents, so hybrids drift toward the middle styles. The same word always
prints the same way. The log's new `sound` and `spread` columns give the two ranks. Words not in the training text
(*coo*, *bray*) print plain. The rule is at the top of `05_print_stream.py` (`DENSITY`, `UNSURE`).
`--styles random` brings back the 25.11 random choice (its own generator seeded from the run's seed, so `--seed N`
replays the same words in the same styles); `--styles plain` prints the same words unstyled. Lines are wrapped by their real width in dots
(wide sizes and spacing-24 take more room; 576 dots = 48 plain letters). Upside-down turns a whole line
on this printer, so an upside-down word always gets a line of its own and lands at the right-hand edge.
Each word's style is in the log's `style` column. The terminal preview shows words without styles.
Known printer quirk: the line-spacing command (ESC 3) has no visible effect on the POS-8370.

## To do (future versions)
- Done 4 Dec 2026: styles with meaning; the remixer reads your word groups; the neighbour walk.
- **Pole drift.** The stream moves through the seven poles (SOUND IS AN EVENT / A WAVE / A SENSATION…), sampled words
  picked by nearness to the current pole (`sound_profiles.tsv`), the pole printed on the receipt as it changes.
- **Specimen slips.** Every so often a word prints its data slip, as in the 3D viewer: groups, distance ± spread,
  rank at the seven poles, neighbours in the five ears.
- After retraining on the citation-cleaned text (steps 15–24), rerun step 26: the walk and the styles read the new
  measures with no other change.

## 12-visuals: viewers
- space-3d-viewer.html, cusp-viewer.html: the published viewers (thermal-paper look).
- space-3d-viewer-test.html, cusp-viewer-test.html: test versions for design ideas ("blue score": bird-cover blue, a glyph per sound pole, ghost-link arcs, Wehinger score layout). See 06-archive/NOTES.md, 03.12.2026.
- space-3d-viewer-heat.html, cusp-viewer-heat.html: test versions in the "garden heat" style (07.12.2026), after Chia Amisola's *There Are No Gardens on the Internet*: halftone ground, thermal-camera palette for nearness to sound, chosen word on a heat blob, yellow highlighter band (cusp). Published privately as "Sound space in 3D · test: garden heat" and "Cusp · test: garden heat". See project doc 06 §6.
- space-3d-viewer-test-heat.html, cusp-viewer-test-heat.html: the "blue score" tests with heat added (07.12.2026). 3D: a Heat shape colour (default) reads the blue field as a thermal camera, nearness to sound as temperature, glyphs in halftone grain; the chosen word on a heat blob and its first neighbours on small warm blobs, so labels stay readable. Cusp: the score's clouds replaced by a halftone heat map of where uses pile up (toggle under More). Layout reworked the same evening: word, metaphor and mix knobs in a sticky panel beside the score, so every choice stays in view; sentences below; the cusp terrain explanation moved to the end. Cusp page later made full width (08.12.2026).
- space-3d-viewer-garden-score.html: the blue-score 3D map moved onto the garden-heat paper (08.12.2026): same glyph per sound pole, ghost arcs and slip, but on the pale halftone ground with the pastel thermal palette, each glyph blurred and printed as halftone dots (soft, lo-fi edges). Published privately as "Sound space in 3D · test: garden score". Later that night: a Ground switch (paper, blush, sky, bird blue, moss, night; remembered across both garden pages), and the map made full screen with the title, options and specimen slip floating over it.
- cusp-viewer-garden-score.html: the cusp page in the same design (08.12.2026): the score fills the screen on the chosen ground, choices (word, metaphor, mix knob, second metaphor, senses, ground, More, About) float on the left, sentences at the knob on the right, numbers in a pill at the bottom; soft thermal heat map. Published privately as "Cusp · test: garden score". Published privately as "Sound space in 3D · test: blue score, heat" and "Cusp · test: a listening score, heat".

## 99-items-to-remove
- 00-corrections-running-list-claude-04122026.tsv: running list of sentences to remove or edit before the next training run (sentence id, book, problem, fix, screenshot, status). Screenshots sit beside it.

### Citations (step 25, since 4 Dec 2026)
- 01-scripts/citations.py: two tiers of rules. strict = removed by step 14 without asking (bibliography and index lines, contents, captions, eds./trans., see also, titles standing alone; in fiction only the bibliographic patterns). loose = might be a citation; listed for review.
- 01-scripts/25_citations.py writes 03-lexicon/citations.tsv (every hit, both tiers) and 99-items-to-remove/01-citations-review-claude-04122026.tsv (loose lines, those with remix-pool words first). Type r in the decision column to remove a line, k to keep a strict one. Blank = keep.
- 99-items-to-remove/00-corrections-running-list-claude-04122026.tsv: your hand list; it always wins. remove, or edit (new_text). Rows marked "suggested" are ignored until you change the status.
- Step 14 reads all three. Changing any of them makes step 14 rebuild every book (run it in chunks with --limit).
