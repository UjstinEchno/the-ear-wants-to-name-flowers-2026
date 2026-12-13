#!/usr/bin/env python3
"""Train a small, readable classifier on your sentence labels and score every candidate sentence.
Plain Python: logistic regression on character n-grams (3-5 letter chunks, roughly morphemes).
Outputs 04-classifier/<column>/: weights.tsv, predictions.tsv, uncertain.tsv, model.json, report.txt."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 7 — TRAINING THE CLASSIFIER
# Learns from the rows you labelled in 04-classifier/sentence_labels.tsv.
# Every sentence is broken into overlapping 3-5 letter chunks ("son", "soni",
# "sonic", "ver", "verb"…), roughly morphemes. Each chunk gets a weight per
# label: positive pushes a sentence toward that label, negative pushes away.
# The weights are the model; weights.tsv lists them all, nothing is hidden.
# Run:  python3 01-scripts/07_train.py                      (metaphor y/n)
#       python3 01-scripts/07_train.py --column domain      (or tetrad, print)
#       python3 01-scripts/07_train.py --append-uncertain 50   (add the 50 sentences
#           the model is least sure about to your sheet, for the next round)
# Labels: y / n (or any category word for domain and tetrad). ? = unsure and
# x = junk/not prose are skipped, as are empty cells.
# ─────────────────────────────────────────────────────────────────────────────

# Built-in toolkits: text patterns, maths, randomness, JSON files, options, counting, system.
import re, math, random, json, argparse, collections, sys
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where step 6 wrote, and where this step writes.
CL = BASE / "04-classifier"
# The full list of candidate sentences (every one gets scored at the end).
ALL = CL / "sentences.tsv"
# The two training sheets: your hand labels (step 6) and your Zotero highlights (step 8).
SHEETS = {"sentences": CL / "sentence_labels.tsv", "highlights": CL / "highlights" / "highlight_labels.tsv"}

# Settings you can change from the command line.
ap = argparse.ArgumentParser()
# Which sheet to learn from: "sentences" (your labels), "highlights" (your Zotero highlights) or a file path.
ap.add_argument("--sheet", default="sentences")
# Which column of the sheet to learn, by its name: metaphor, domain, tetrad, print (sentences);
# highlighted, key (highlights).
ap.add_argument("--column", default="metaphor")
# Learn one value against all the others: --column key --positive green means green = y, any other colour = n.
ap.add_argument("--positive", default="")
# Shortest and longest letter chunks.
ap.add_argument("--nmin", type=int, default=3)
ap.add_argument("--nmax", type=int, default=5)
# Also use whole words as features (on by default; --no-words for chunks only).
ap.add_argument("--no-words", action="store_true")
# How strongly weights are pulled toward zero (higher = simpler model, less overfitting).
ap.add_argument("--l2", type=float, default=1.0)
# Training passes and step size.
ap.add_argument("--epochs", type=int, default=300)
ap.add_argument("--lr", type=float, default=0.5)
# A chunk must appear in at least this many labelled sentences to get a weight.
ap.add_argument("--min-df", type=int, default=2)
# Fewest labelled examples per label before training is attempted.
ap.add_argument("--min-per-class", type=int, default=10)
# Cross-validation folds (the labels are split into this many parts to test on unseen rows).
ap.add_argument("--folds", type=int, default=5)
# Append this many of the most uncertain unlabelled sentences to the sheet.
ap.add_argument("--append-uncertain", type=int, default=0)
# The random seed for the folds.
ap.add_argument("--seed", type=int, default=1902)
# Read the settings.
A = ap.parse_args()

# The chosen sheet.
SHEET = SHEETS.get(A.sheet, Path(A.sheet))
# Read the sheet: every row, exactly as typed.
rows = []
lines = SHEET.read_text(encoding="utf-8").splitlines()
# Its columns, by name, from the header row ("metaphor(y/n/?/x)" is called "metaphor").
COLS = [h.split("(")[0] for h in lines[0].split("\t")]
if A.column not in COLS: sys.exit(f"No column '{A.column}' in {SHEET.name}; it has: {', '.join(COLS)}")
# For each row after the header:
for line in lines[1:]:
    # split it into columns (padding short rows) and keep the raw line too.
    r = dict(zip(COLS, (line.split("\t") + [""] * len(COLS))[:len(COLS)])); r["_line"] = line
    rows.append(r)

# The labelled rows for the chosen column: the label lowercased and trimmed; skip ?, x and blanks.
data = [(r["sentence"], r[A.column].strip().lower()) for r in rows
        if r[A.column].strip().lower() not in ("", "?", "x") and r.get("metaphor", "").strip().lower() != "x"]
# One value against the rest, if asked (e.g. green vs the other colours).
if A.positive: data = [(s, "y" if lab == A.positive.lower() else "n") for s, lab in data]
# How many of each label.
counts = collections.Counter(lab for _, lab in data)
# The labels being learned, alphabetically.
classes = sorted(counts)

# Turn a sentence into its features: overlapping letter chunks inside each word (with a space
# marking the word's start and end, so " son" means a word beginning with "son"), plus whole words.
def features(s):
    # Lowercased words (letters and apostrophes).
    words = re.findall(r"[a-zà-ÿ']+", s.lower())
    # The set of features (presence only: a chunk counts once per sentence).
    f = set()
    # For each word:
    for w in words:
        # pad it with spaces at both ends;
        p = f" {w} "
        # every chunk from nmin to nmax letters long;
        for n in range(A.nmin, A.nmax + 1):
            for i in range(len(p) - n + 1): f.add(p[i:i + n])
        # and the whole word, marked "w:" so it can't be confused with a chunk.
        if not A.no_words: f.add("w:" + w)
    # Hand back the features.
    return f

# The logistic function: turns any number into a probability between 0 and 1.
def sigmoid(z):
    # (Split in two so very large or very small numbers don't overflow.)
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))

# Train one yes/no model per label ("this label" vs "any other label").
# X: list of feature sets; y: list of labels; vocab: the features allowed to carry weight.
def train(X, y, vocab):
    # Weights per label: {label: {feature: weight}}, plus a starting bias per label.
    W, B = {}, {}
    # How many sentences.
    n = len(X)
    # Only the allowed features of each sentence.
    Xv = [[t for t in x if t in vocab] for x in X]
    # The labels to model: with two labels one model is enough (the second is its mirror image).
    targets = classes[1:] if len(classes) == 2 else classes
    # For each label:
    for c in targets:
        # 1 for sentences with this label, 0 for the rest.
        t = [1.0 if lab == c else 0.0 for lab in y]
        # All weights start at zero; the bias starts at the label's overall share (in log-odds).
        w, b = collections.defaultdict(float), math.log((sum(t) + 1) / (n - sum(t) + 1))
        # Repeat for the number of passes:
        for ep in range(A.epochs):
            # gradients: how much each weight should move to reduce the error.
            g, gb = collections.defaultdict(float), 0.0
            # For each sentence:
            for xi, ti in zip(Xv, t):
                # the model's current probability for it,
                p = sigmoid(b + sum(w[f] for f in xi))
                # the error (how far off it is),
                e = p - ti
                # and each of its features shares the blame.
                gb += e
                for f in xi: g[f] += e
            # Move every weight against its gradient, plus the pull toward zero (L2).
            for f in vocab: w[f] -= A.lr * (g[f] / n + A.l2 * w[f] / n)
            # Move the bias (not pulled toward zero).
            b -= A.lr * gb / n
        # Keep the label's weights (dropping exact zeros) and bias.
        W[c], B[c] = {f: v for f, v in w.items() if v}, b
    # Hand back the model.
    return W, B

# A probability for every label, for one sentence's feature set.
def predict(W, B, x):
    # Two labels: one model gives P(second label); the first is the rest.
    if len(classes) == 2:
        p = sigmoid(B[classes[1]] + sum(W[classes[1]].get(f, 0.0) for f in x))
        return {classes[0]: 1 - p, classes[1]: p}
    # More labels: each model's score, rescaled so they add up to 1.
    raw = {c: sigmoid(B[c] + sum(W[c].get(f, 0.0) for f in x)) for c in classes}
    tot = sum(raw.values()) or 1.0
    return {c: v / tot for c, v in raw.items()}

# The features allowed to carry weight: those in at least min_df labelled sentences.
def make_vocab(X):
    # In how many sentences each feature appears.
    df = collections.Counter(f for x in X for f in x)
    # Keep the frequent-enough ones.
    return {f for f, k in df.items() if k >= A.min_df}

# The output folder for this column.
OUT = CL / A.column if A.sheet == "sentences" else SHEET.parent / ("model-" + A.column + (f"-{A.positive}" if A.positive else ""))
OUT.mkdir(exist_ok=True)
# A plain-language report, built line by line, shown on screen and saved.
report = [f"Sheet: {SHEET.name}   Column: {A.column}" + (f" ({A.positive} vs the rest)" if A.positive else "") + f"   labelled rows: {len(data)}   " + "   ".join(f"{c}: {k}" for c, k in sorted(counts.items()))]

# Not enough labels yet: say what's needed and stop (still filing a record, so the attempt is visible).
if len(classes) < 2 or min(counts.values()) < A.min_per_class:
    report.append(f"Not enough labels to train: need at least two labels with {A.min_per_class}+ rows each.")
    report.append(f"Label more rows in {SHEET.relative_to(BASE)} (column '{A.column}'), then run this again.")
    print("\n".join(report)); (OUT / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    from archive import record_run
    record_run("07_train", params={"sheet": A.sheet, "positive": A.positive, "column": A.column, "status": "not enough labels"}, inputs=[SHEET],
               outputs=[OUT / "report.txt"], stats=dict(counts), snapshot=[SHEET])
    sys.exit(0)

# Every labelled sentence as features, and its label.
X = [features(s) for s, _ in data]
y = [lab for _, lab in data]

# CROSS-VALIDATION: split the labelled rows into folds; train on all folds but one, test on
# the one left out, and repeat. This measures how the model does on sentences it hasn't seen.
idx = list(range(len(X)))
random.Random(A.seed).shuffle(idx)
# Tallies for each label: true positives, false positives, false negatives; and total correct.
tp, fp, fn, correct = collections.Counter(), collections.Counter(), collections.Counter(), 0
# For each fold:
for k in range(A.folds):
    # the rows held out for testing, and the rest for training;
    test = set(idx[k::A.folds])
    tr = [i for i in idx if i not in test]
    # train on the rest,
    Wk, Bk = train([X[i] for i in tr], [y[i] for i in tr], make_vocab([X[i] for i in tr]))
    # then guess each held-out row's label and compare it with yours.
    for i in test:
        pr = predict(Wk, Bk, X[i]); guess = max(pr, key=pr.get)
        if guess == y[i]: correct += 1; tp[guess] += 1
        else: fp[guess] += 1; fn[y[i]] += 1
# Accuracy, and what always guessing the most common label would score (the bar to beat).
acc, base = correct / len(X), max(counts.values()) / len(X)
report.append(f"Cross-validated accuracy: {acc:.0%}   (always guessing '{counts.most_common(1)[0][0]}' would score {base:.0%})")
# Per label: precision (when the model says it, how often it's right) and recall (how many it finds).
for c in classes:
    pr_ = tp[c] / (tp[c] + fp[c]) if tp[c] + fp[c] else 0.0
    rc_ = tp[c] / (tp[c] + fn[c]) if tp[c] + fn[c] else 0.0
    report.append(f"  {c:<14} precision {pr_:.0%}   recall {rc_:.0%}")

# THE FINAL MODEL: trained on every labelled row.
vocab = make_vocab(X)
W, B = train(X, y, vocab)

# Write every weight, largest first, per label.
with open(OUT / "weights.tsv", "w", encoding="utf-8") as fh:
    fh.write("label\tfeature\tkind\tweight\n")
    for c, w in W.items():
        for f, v in sorted(w.items(), key=lambda kv: -kv[1]):
            # kind: a whole word, or a chunk at a word's start, end, both (a short word) or inside.
            kind = "word" if f.startswith("w:") else ("whole" if f[0] == f[-1] == " " else "start" if f[0] == " " else "end" if f[-1] == " " else "inside")
            fh.write(f"{c}\t{f.replace(' ', '_')}\t{kind}\t{v:.4f}\n")
# The strongest features per label, for the report (underscores mark word edges).
for c, w in W.items():
    top = sorted(w.items(), key=lambda kv: -kv[1])[:20]
    bot = sorted(w.items(), key=lambda kv: kv[1])[:12]
    report.append(f"Strongest toward '{c}': " + "  ".join(f.replace(" ", "_") for f, _ in top))
    report.append(f"Strongest against '{c}': " + "  ".join(f.replace(" ", "_") for f, _ in bot))

# Save the model itself, so other steps (the remixer, the printer) can use it.
(OUT / "model.json").write_text(json.dumps({"column": A.column, "classes": classes, "bias": B, "weights": W,
    "settings": {"nmin": A.nmin, "nmax": A.nmax, "words": not A.no_words, "l2": A.l2, "epochs": A.epochs,
                 "lr": A.lr, "min_df": A.min_df}}, ensure_ascii=False), encoding="utf-8")

# SCORE EVERY CANDIDATE SENTENCE (labelled or not).
labelled = {r["id"] for r in rows if r[A.column].strip()}
scored = []
# For each row of the full candidate list:
for line in ALL.read_text(encoding="utf-8").splitlines()[1:]:
    # its columns: id, text, sound words, cue words, sentence;
    i, tid, _, _, s = line.split("\t", 4)
    # its probabilities and best guess,
    pr = predict(W, B, features(s)); guess = max(pr, key=pr.get)
    # and the margin: how far the best guess is ahead of the runner-up (small = unsure).
    top2 = sorted(pr.values(), reverse=True)[:2]
    scored.append((i, tid, guess, pr[guess], top2[0] - top2[1], pr, s, i in labelled))
# Predictions, most confident first.
with open(OUT / "predictions.tsv", "w", encoding="utf-8") as fh:
    fh.write("id\ttext\tpredicted\tconfidence\t" + "\t".join(f"p_{c}" for c in classes) + "\tlabelled\tsentence\n")
    for i, tid, g, conf, m, pr, s, lab in sorted(scored, key=lambda r: -r[3]):
        fh.write(f"{i}\t{tid}\t{g}\t{conf:.3f}\t" + "\t".join(f"{pr[c]:.3f}" for c in classes) + f"\t{'yes' if lab else ''}\t{s}\n")
# The sentences the model is least sure about, among those not on your sheet yet.
on_sheet = {r["id"] for r in rows}
unsure = sorted([r for r in scored if r[0] not in on_sheet], key=lambda r: r[4])
with open(OUT / "uncertain.tsv", "w", encoding="utf-8") as fh:
    fh.write("id\ttext\tpredicted\tmargin\tsentence\n")
    for i, tid, g, conf, m, pr, s, lab in unsure[:500]: fh.write(f"{i}\t{tid}\t{g}\t{m:.3f}\t{s}\n")
# How the whole corpus comes out.
dist = collections.Counter(r[2] for r in scored)
report.append(f"All {len(scored):,} candidate sentences, predicted: " + "   ".join(f"{c}: {dist[c]:,}" for c in classes))

# ACTIVE LEARNING: add the most uncertain sentences to the sheet, marked so you know why they're there.
added = 0
if A.append_uncertain:
    with open(SHEET, "a", encoding="utf-8") as fh:
        for i, tid, g, conf, m, pr, s, lab in unsure[:A.append_uncertain]:
            new = {c: "" for c in COLS}; new.update(id=i, text=tid, drawn_by=f"uncertain:{A.column}", sentence=s)
            fh.write("\t".join(new[c] for c in COLS) + "\n"); added += 1
    report.append(f"Added {added} uncertain sentences to the sheet (drawn_by = uncertain:{A.column}).")

# Show and save the report.
print("\n".join(report)); (OUT / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")

# File a record of this run in the archive.
from archive import record_run
record_run("07_train", params={"column": A.column, "nmin": A.nmin, "nmax": A.nmax, "words": not A.no_words, "l2": A.l2,
           "epochs": A.epochs, "lr": A.lr, "min_df": A.min_df, "folds": A.folds, "seed": A.seed,
           "append_uncertain": A.append_uncertain},
           inputs=[SHEET, ALL],
           outputs=[OUT / n for n in ("weights.tsv", "predictions.tsv", "uncertain.tsv", "model.json", "report.txt")],
           stats={"labelled": len(data), "counts": dict(counts), "cv_accuracy": round(acc, 4), "baseline": round(base, 4),
                  "features": len(vocab), "scored": len(scored), "appended": added},
           snapshot=[SHEET, OUT / "report.txt"])
