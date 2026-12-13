#!/usr/bin/env python3
"""Stream words to the SHUAIGUO POS-8370 (or any 80 mm ESC/POS printer) without ever cutting.

Backends
  --backend stdout          preview the receipt in the terminal (default)
  --backend cups --printer POS8370
                            send raw ESC/POS through a macOS/CUPS print queue
  --backend usb             talk to the printer directly (pip3 install pyusb libusb-package)
  --backend net --host 192.168.1.87
                            send raw ESC/POS over Ethernet (port 9100), no driver needed
  --backend file --out x.bin  write the raw bytes to a file

Examples
  python3 01-scripts/05_print_stream.py --count 60
  python3 01-scripts/05_print_stream.py --backend cups --printer POS8370 --rate 1.5
  python3 01-scripts/05_print_stream.py --backend usb --layout column

Styles (since 4 Dec 2026): by meaning. Each word's style says how near sound the library puts it (distance from
the sound centre, step 19): solid black near sound, letters coming apart far from it, upside-down when the five
ears disagree most about where it sits. --styles random for the 25.11 random palette, --styles plain for none.

Ctrl-C stops cleanly: the printer feeds a little paper and does NOT cut.
Every printed word is logged to 05-print-logs/ so each run leaves a readable record."""
# ─────────────────────────────────────────────────────────────────────────────
# STEP 5 — PRINTING. Takes words from the stream (remix.py) and sends them to the
# printer as ESC/POS, the command language of receipt printers. Never cuts.
# Logs every word and files a record of the run in 06-archive/.
# ─────────────────────────────────────────────────────────────────────────────
#
# Built-in toolkits: the system, pauses (time), command-line options, accents,
# running other programs, dates, and catching Ctrl-C (signal).
import sys, time, argparse, unicodedata, subprocess, datetime, signal, os, stat
# Random choices that can be replayed from a seed (random), and pattern matching (re).
import random, re
# A convenient way to work with file paths.
from pathlib import Path
# Let Python find the other scripts in this folder.
sys.path.insert(0, str(Path(__file__).parent))
# The word stream.
from remix import Stream
# Looks up which text uses a word most (for the log).
from provenance import sources
# Files a record of this run in 06-archive/.
from archive import record_run

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# ESC/POS commands are bytes beginning with ESC (code 27) or GS (code 29).
# b"…" means raw bytes; \x1b is byte 27 written in hexadecimal.
ESC, GS = b"\x1b", b"\x1d"
# ESC @ : reset the printer to its defaults.
INIT = ESC + b"@"                     # reset
# ESC a 0 : align text to the left.
LEFT = ESC + b"a\x00"
# ESC M 0 : choose Font A, the standard 12 × 24-dot font.
FONT_A = ESC + b"M\x00"               # 12x24 dots -> 48 columns on 80 mm paper
# ESC 3 30 : set the distance between lines to 30 dots (\x1e is 30).
LINE_SPACING = ESC + b"3\x1e"         # 30 dots between baselines
# ESC d n : feed n blank lines (at most 255). A small function that builds that command.
FEED = lambda n: ESC + b"d" + bytes([min(n, 255)])
# The three cut commands used by ESC/POS printers (GS V, ESC i, ESC m). They are never
# sent: every send is checked for them below.
CUT_COMMANDS = (GS + b"V", ESC + b"i", ESC + b"m")   # never sent; checked below

# THE PALETTE: the nine styles Justin chose from the specimen sheet on 25.11.2026
# (see 07-printing/01-printer-escpos-reference-claude-25112026.md, verified on paper).
# Each style is: (bytes that switch it on, bytes that switch it off,
#                 width multiplier, extra dots after each letter, needs a line of its own).
# Font A letters are 12 dots wide; the paper line is 576 dots (48 letters).
PALETTE = {
    # GS B 1 : white letters on a black band.
    "reverse":         (GS + b"B\x01",  GS + b"B\x00",  1, 0,  False),
    # ESC - 2 : the thick (2-dot) underline.
    "underline-thick": (ESC + b"-\x02", ESC + b"-\x00", 1, 0,  False),
    # GS ! n : character size, width x height. Bits 4-7 = width-1, bits 0-2 = height-1.
    # 1x2: normal width, double height (tall, condensed look).
    "size-1x2":        (GS + b"!\x01",  GS + b"!\x00",  1, 0,  False),
    # 3x3: three times wider and taller.
    "size-3x3":        (GS + b"!\x22",  GS + b"!\x00",  3, 0,  False),
    # 1x4: normal width, four times taller.
    "size-1x4":        (GS + b"!\x03",  GS + b"!\x00",  1, 0,  False),
    # 4x1: four times wider, normal height (flattened).
    "size-4x1":        (GS + b"!\x30",  GS + b"!\x00",  4, 0,  False),
    # ESC { 1 : the whole line printed upside-down. The printer only accepts it at the
    # start of a line and it turns the entire line, so the word gets a line of its own.
    "upside-down":     (ESC + b"{\x01", ESC + b"{\x00", 1, 0,  True),
    # ESC SP 0 : normal letter spacing. This is the plain, unstyled word.
    "spacing-0":       (ESC + b" \x00", b"",             1, 0,  False),
    # ESC SP 24 : 24 extra dots (3 mm) after every letter, so the word comes apart.
    "spacing-24":      (ESC + b" \x18", ESC + b" \x00", 1, 24, False),
}
# None of these bytes contains a cut command (checked when the script starts).
assert not any(c in on + off for on, off, *_ in PALETTE.values() for c in CUT_COMMANDS)

# Reduce a word to plain ASCII letters, which the printer's default character set can print.
# Curly quotes and long dashes become their plain ASCII forms first, so "master’s" keeps its apostrophe (12 Dec 2026).
QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"})
class PrinterGone(Exception):
    """Writing to the printer failed (switched off, unplugged). Only this ends a run with exit code 3, so other
    errors (a missing file, a bug) show as themselves instead of looking like the printer went away (13 Dec 2026)."""

def ascii_only(s):
    s = s.translate(QUOTES)
    # Separate accents from letters (é → e + ´), then drop anything that isn't plain ASCII.
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore")

# STYLES WITH MEANING (since 4 Dec 2026). Two measures from the trained models (step 19, sound_distance.tsv):
#   distance: how far the word sits from the sound centre (the onomatopoeia seeds), averaged over the five ears;
#   spread:   how much that distance moves across the 50 bootstrap models (uncertainty).
# Both are turned into a rank among the remix-pool words (0 = nearest / surest, 1 = farthest / least sure), so
# each style gets an equal share of the pool. Rule:
#   the least sure tenth (spread rank 0.9 or more) prints upside-down: the ears can't agree where it sits;
#   everything else by distance, in eight equal bands, from the most ink to the least:
DENSITY = ["reverse",          # nearest sound: solid black band (rustling, metallic, muffled)
           "size-3x3",         # big and heavy
           "size-1x4",         # tall
           "underline-thick",  # a heavy line under it
           "size-1x2",         # double height, lighter
           "spacing-0",        # the plain word
           "size-4x1",         # flattened, stretched out
           "spacing-24"]       # farthest from sound: letters pulled apart (acoustic, aural, perception)
# A remixed word takes the average rank of the words it was built from (its parents in the log).
# The same word always prints in the same style; trace.py and the log's sound/spread columns say why.
UNSURE = 0.9

class Meaning:
    """Each pool word's distance and spread ranks, from 03-lexicon/sound_distance.tsv."""
    def __init__(self):
        # Built-in table reader, and the one-spelling sheet (the models were trained in American spelling).
        import csv; import spellings; SP = spellings.load()
        # How the training text writes a word: lowercase, straight apostrophe, American spelling.
        self.key = lambda w: SP.get(w.lower().replace("’", "'"), w.lower().replace("’", "'"))
        lex = BASE / "03-lexicon"
        # The pool words (as step 19 measured them).
        pool = {self.key(r["word"]) for r in csv.DictReader(open(lex / "neighbours.tsv", encoding="utf-8"), delimiter="\t")}
        # Their distance and spread.
        d = {r["word"]: (float(r["distance"]), float(r["spread"]))
             for r in csv.DictReader(open(lex / "sound_distance.tsv", encoding="utf-8"), delimiter="\t") if r["word"] in pool}
        # Rank of each value among the pool (0 to 1).
        def ranks(i):
            order = sorted(d, key=lambda w: d[w][i]); n = max(1, len(order) - 1)
            return {w: k / n for k, w in enumerate(order)}
        self.near, self.unsure = ranks(0), ranks(1)
        # The onomatopoeia ranks, kept so the stream can return to them; set_pole() swaps in a pole's (13 Dec 2026).
        self.ono, self.pole = self.near, None

    def set_pole(self, name):
        """Nearness now means nearness to this pole (poles.py); None = the onomatopoeia centre, as before."""
        import poles
        self.pole = name
        self.near = poles.ranks(self.key)[name] if name else self.ono
    def of(self, words):
        """Average (distance rank, spread rank) of these words; None if none of them was measured."""
        ks = [self.key(w) for w in words if self.key(w) in self.near]
        if not ks: return None
        return sum(self.near[k] for k in ks) / len(ks), sum(self.unsure[k] for k in ks) / len(ks)

# TYPOGRAPHY: which palette style each word gets.
# For now (25.11.2026) the choice is fully random: every word, sampled or remixed, in any
# mode and at any heat, gets one of the nine styles with equal chance (so about 1 word in 9
# stays plain). The choice comes from its own random generator seeded from the run's seed,
# so --seed N replays the same words AND the same styles. --styles plain turns it off.
def style_for(token, rng, how, meaning=None):
    """Return the name of a palette style for this word."""
    # Plain mode: always the unstyled word.
    if how == "plain": return "spacing-0"
    # Meaning mode: by the word's (or its parents') distance from sound and uncertainty.
    if how == "meaning" and meaning:
        m = meaning.of(token.parents)
        # Not measured (coo, bray: not in the training text): the plain word.
        if m is None: return "spacing-0"
        near, unsure = m
        if unsure >= UNSURE: return "upside-down"
        return DENSITY[min(len(DENSITY) - 1, int(near * len(DENSITY)))]
    # Random mode: any of the nine, equally likely. (token is unused for now; it's here so a
    # later version can choose by mode, kind or heat without changing anything else.)
    return rng.choice(sorted(PALETTE))

# BACKENDS: four ways to deliver bytes, plus a Terminal preview. Each has write(data)
# to send bytes and close() to finish.
# ---------------- backends ----------------
# Preview in the Terminal.
class Stdout:
    # Show the bytes as text:
    def write(self, data):
        # remove every printer command: ESC @ (reset), the 3-byte ESC commands used here
        # (align a, font M, line spacing 3, underline -, upside-down {, letter spacing SP, feed d)
        # and the 3-byte GS ones (size !, reverse B). Styles don't show in the preview;
        # the log's 'style' column says which each word got.
        txt = re.sub(rb"\x1b@|\x1b[aM3\-{ dJ][\x00-\xff]|\x1d[!B][\x00-\xff]", b"", data)   # J: the --air feed (8 Dec)
        # keep only line breaks (10) and printable characters (32–126).
        txt = bytes(b for b in txt if b in (10,) or 32 <= b < 127)
        # Print it immediately.
        sys.stdout.write(txt.decode()); sys.stdout.flush()
    # Nothing to close.
    def close(self): pass

# Write the exact bytes to a file (for checking).
class File:
    # Open the file, adding to the end if it exists.
    def __init__(self, path):
        # A path under /dev/ must be a real device (12 Dec 2026): run as root with the printer off, open() would
        # otherwise create an ordinary file called /dev/usb/lp0 and the stream would "print" into it.
        if str(path).startswith("/dev/"):
            try: st = os.stat(path)
            except FileNotFoundError: sys.exit(f"{path} is not there: is the printer switched on and plugged in?")
            if not stat.S_ISCHR(st.st_mode): sys.exit(f"{path} is not a device; refusing to write into a plain file")
        self.f = open(path, "ab")
    # Write the bytes and save them straight away.
    def write(self, data): self.f.write(data); self.f.flush()
    # Close the file.
    def close(self): self.f.close()

# Print through a macOS print queue, untouched by any driver.
class Cups:
    """Each write is a small raw job: `lp -d NAME -o raw`. The queue must be a raw/generic queue."""
    # Remember the queue's name.
    def __init__(self, name): self.name = name
    # Send bytes:
    def write(self, data):
        # run lp, macOS's print command, on that queue in raw mode, feeding it the bytes;
        r = subprocess.run(["lp", "-d", self.name, "-o", "raw"], input=data, capture_output=True)
        # if lp reports an error, stop and show it.
        if r.returncode: sys.exit(f"lp failed: {r.stderr.decode().strip()}")
    # Nothing to close.
    def close(self): pass

# Print over the network, straight to the printer's port 9100 (the raw-printing port).
class Net:
    # Connect:
    def __init__(self, host, port=9100):
        # the network toolkit,
        import socket
        # open a connection to the printer's address; give up after 10 seconds.
        self.s = socket.create_connection((host, port), timeout=10)
    # Send bytes over the connection.
    def write(self, data): self.s.sendall(data)
    # Close the connection.
    def close(self): self.s.close()

# Talk to the printer directly over USB (needs pyusb and libusb installed).
class Usb:
    # Connect, optionally to a specific device by its vendor and product numbers:
    def __init__(self, vid=None, pid=None):
        # the USB toolkit (only loaded when this backend is used),
        import usb.core, usb.util
        # use the libusb that comes with `pip3 install libusb-package` if it's there
        # (no Homebrew needed); otherwise pyusb looks for a system libusb.
        try:
            import libusb_package; be = libusb_package.get_libusb1_backend()
        except ImportError:
            be = None
        # if both numbers were given,
        if vid and pid:
            # find that exact device;
            dev = usb.core.find(idVendor=vid, idProduct=pid, backend=be)
        # otherwise
        else:   # first device exposing a printer-class interface
            # find the first device that says it is a printer (USB class 7).
            dev = next((d for d in usb.core.find(find_all=True, backend=be)
                        for cfg in d for intf in cfg if intf.bInterfaceClass == 7), None)
        # None found: stop with advice on finding the numbers.
        if dev is None: sys.exit("No USB printer found. Try --vid/--pid (see `system_profiler SPUSBDataType`).")
        # If the operating system has claimed the printer…
        try:
            # …release it so we can talk to it directly;
            if dev.is_kernel_driver_active(0): dev.detach_kernel_driver(0)
        # (ignore errors here: not every system supports this).
        except Exception: pass
        # Activate the printer's default configuration (fine if it's already active).
        try: dev.set_configuration()
        except usb.core.USBError: pass
        # Its printer interface (USB class 7), or the first interface if it doesn't say.
        cfg = dev.get_active_configuration()
        intf = next((i for i in cfg if i.bInterfaceClass == 7), cfg[(0, 0)])
        # Find the channel for sending data to the printer (the 'OUT' endpoint).
        self.ep = usb.util.find_descriptor(intf, custom_match=lambda e:
                    usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT)
    # Send bytes:
    def write(self, data):
        # in pieces of 512 bytes, waiting up to 5 seconds for each.
        for i in range(0, len(data), 512): self.ep.write(data[i:i+512], timeout=5000)
    # Nothing to close.
    def close(self): pass

# LAYOUT: turns words into printed lines.
# ---------------- layout ----------------
# A receipt being printed.
class Receipt:
    # Set up with a backend, a layout (stream or column), a line width in letters,
    # and the style settings (a random generator and "random" or "plain").
    def __init__(self, out, layout, width, rng, styles, meaning=None, gap=3, air=0):
        # Remember them, and start with an empty line.
        self.out, self.layout, self.width, self.line = out, layout, width, b""
        # Plain letters of space between words (since 8 Dec 2026: 3, was 1).
        self.gap = max(1, gap)
        # Every line ends with a line break and then empty lines (--air, in dots, rounded to whole lines of about
        # 30 dots = 4 mm): the same empty band under every line whatever the size of its words. Since 9 Dec 2026
        # plain empty lines, because the POS-8370 ignores the fine feed (ESC J) and line spacing (ESC 3).
        self.nl = b"\n" + b"\n" * (max(1, round(air / 30)) if air > 0 else 0)
        # The line's width in dots: 12 dots per Font A letter (48 letters = 576 dots).
        self.max_dots = width * 12
        # Dots used so far on the current line.
        self.dots = 0
        # Style settings.
        self.rng, self.styles, self.meaning = rng, styles, meaning
    # Every byte to the printer goes through here.
    def send(self, data):
        # Safety check: if a cut command is in the bytes, stop the program rather than send it.
        assert not any(c in data for c in CUT_COMMANDS), "refusing to send a cut command"
        # Otherwise deliver the bytes; a failed write means the printer went away.
        try: self.out.write(data)
        except OSError as e: raise PrinterGone(e)
    # Add one word to the receipt. Hands back the name of the style it got (for the log).
    def add(self, token):
        # As plain ASCII text.
        word = ascii_only(token.text).decode()
        # Choose its style and look up the style's bytes and measurements.
        name = style_for(token, self.rng, self.styles, self.meaning)
        on, off, wide, gap, own_line = PALETTE[name]
        # How many dots each letter takes in this style: 12 × width multiplier, plus extra spacing.
        per = 12 * wide + gap
        # How many letters of this style fit on one line (at least 1).
        fit = max(1, self.max_dots // per)
        # Column layout, or a style that needs a line of its own (upside-down):
        if self.layout == "column" or own_line:
            # finish any half-built line first;
            self.flush()
            # then the word on its own line(s), switched on at the line's start and off after it.
            for i in range(0, len(word), fit):
                self.send(on + word[i:i + fit].encode() + self.nl + off)
                # In column layout a word too long for the line is cut short, as before.
                if self.layout == "column": break
            return name
        # Stream layout: words run on like prose, wrapped to the paper width.
        # A word longer than a whole line in its style (rare, but 3x3 and 4x1 are wide):
        while len(word) > fit:
            # print the current line, print a full line of the word, carry on with the rest.
            self.flush(); self.send(on + word[:fit].encode() + off + self.nl); word = word[fit:]
        # Plain spaces before the word unless the line is empty (12 dots each, --gap of them).
        space = 12 * self.gap if self.line else 0
        # If the word won't fit on the current line, print the line first.
        if self.dots + space + len(word) * per > self.max_dots: self.flush(); space = 0
        # Add the space (unstyled) and the styled word to the line, and count its dots.
        self.line += (b" " * self.gap if space else b"") + on + word.encode() + off
        self.dots += space + len(word) * per
        return name
    # Print the current line, if there is one.
    def flush(self):
        # Send it with a line break and start a new empty line.
        if self.line: self.send(self.line + self.nl); self.line = b""; self.dots = 0

# The main program.
def main():
    # Set up the command-line options (shown by --help, with the notes at the top of this file):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # --backend: how to reach the printer (default: preview in the Terminal);
    ap.add_argument("--backend", choices=["stdout", "cups", "usb", "net", "file"], default="stdout")
    # --printer: the macOS queue name, for the cups backend;
    ap.add_argument("--printer", default="POS8370", help="CUPS queue name")
    # --vid / --pid: the USB device numbers (as 0x0416 or 1046), for the usb backend;
    ap.add_argument("--vid", type=lambda x: int(x, 0)); ap.add_argument("--pid", type=lambda x: int(x, 0))
    # --out: the file name, for the file backend;
    ap.add_argument("--out", default="stream.bin")
    # --host: the printer's network address, for the net backend;
    ap.add_argument("--host", help="printer IP for --backend net")
    # --layout: running text, or one word per line;
    ap.add_argument("--layout", choices=["stream", "column"], default="stream")
    # --width: characters per line;
    ap.add_argument("--width", type=int, default=48, help="characters per line (48 = Font A on 80 mm)")
    # --rate: words per second;
    ap.add_argument("--rate", type=float, default=2.0, help="words per second")
    # --styles: give each word a random palette style, or print everything plain;
    ap.add_argument("--styles", choices=["meaning", "random", "plain"], default="meaning",
                    help="meaning = style from distance to sound and uncertainty (default); random = 25.11 palette at random")
    # --walk: chance the next word is a neighbour of the last one (0 = off, as before 4 Dec 2026).
    ap.add_argument("--gap", type=int, default=3, help="letters of space between words (1 = the old tight stream)")
    ap.add_argument("--leading", type=int, default=30, help="line spacing in dots (ESC 3 n); the POS-8370 ignores it")
    ap.add_argument("--air", type=int, default=64, help="paper under every line, in dots, as whole empty lines of about 30 dots (64 = 2 lines; 0 = the old tight stream)")
    ap.add_argument("--mix", choices=["heat", "staged", "ramp"], default="heat", help="heat: the 25.11 heat cycle; staged: library, then morphemes, then the tetrad, with Oulipo runs (cycle.py); ramp: from all library words to all morpheme coinages under Oulipo constraints by the end of each cycle (cycle.py, 13 Dec 2026)")
    ap.add_argument("--run", type=int, default=24, help="words per Oulipo run in the staged cycle")
    ap.add_argument("--oulipo", default="", help="constraints, comma-separated, or all (oulipo.py); empty = none")
    ap.add_argument("--stretch", type=int, default=40, help="words per constraint when several take turns")
    ap.add_argument("--variant", default=None, help="fix a constraint's choice: the vowel, the letter, or dictionary/meaning for N+7")
    ap.add_argument("--heat-start", type=float, default=0.15, help="heat at the start of each cycle (0.15 as before)")
    ap.add_argument("--walk", type=float, default=0.6, help="chance the next word is a neighbour of the last (0 = off)")
    # --count: stop after this many words (0 = never stop);
    ap.add_argument("--count", type=int, default=0, help="stop after N words (0 = endless)")
    # --seed: fixes every random choice; --cycle: words per heat cycle;
    ap.add_argument("--seed", type=int); ap.add_argument("--cycle", type=int, default=400)
    # --phase: words per tetrad mode.
    ap.add_argument("--phase", type=int, default=40)
    # Read the options you typed.
    a = ap.parse_args()
    # No seed given:
    if a.seed is None:                      # always record a seed, so any run can be replayed exactly
        # pick a random one, so it can be recorded and the run replayed.
        a.seed = random.randrange(1_000_000_000)

    # Start the chosen backend.
    out = {"stdout": Stdout, "file": lambda: File(a.out), "cups": lambda: Cups(a.printer),
           "usb": lambda: Usb(a.vid, a.pid), "net": lambda: Net(a.host)}[a.backend]()
    # In preview, don't wait between words (at least 50 per second).
    if a.backend == "stdout": a.rate = max(a.rate, 50)
    # Set up the receipt.
    # Styles get their own random generator, seeded from the run's seed, so a replayed run
    # gets the same styles without changing which words the stream produces.
    meaning = Meaning() if a.styles == "meaning" else None
    rec = Receipt(out, a.layout, a.width, random.Random(f"styles-{a.seed}"), a.styles, meaning, gap=a.gap, air=a.air)
    # Send the setup commands: reset, left-align, Font A, line spacing (--leading dots, ESC 3 n).
    # (A printer that fails at this first write ends the run with a one-line message, exit code 1.)
    try: rec.send(INIT + LEFT + FONT_A + ESC + b"3" + bytes([max(0, min(a.leading, 255))]))
    except PrinterGone as e: print(f"printer stopped: {e}", file=sys.stderr); sys.exit(3)

    # Make 05-print-logs/ if needed.
    (BASE / "05-print-logs").mkdir(exist_ok=True)
    # The date and time, for the log's name.
    stamp = f"{datetime.datetime.now():%Y%m%d-%H%M%S}"
    # The log file: 05-print-logs/stream-<date>-<time>.tsv.
    logp = BASE / "05-print-logs" / f"stream-{stamp}.tsv"
    # A counter for the rare case of two runs in the same second.
    k = 2
    # If that name is taken, add -2, -3… so no log is ever overwritten.
    while logp.exists(): logp = BASE / "05-print-logs" / f"stream-{stamp}-{k}.tsv"; k += 1   # never overwrite a log
    # Open the log.
    log = open(logp, "w", encoding="utf-8")
    # Header row.
    # sound = distance rank from sound (0 nearest), spread = uncertainty rank (1 least sure); blank if not measured.
    log.write("n\ttext\tkind\tmode\theat\trecipe\tparents\tsources\tstyle\tsound\tspread\tpole\n")
    # File the run record now, before printing, with every option (including the seed),
    run_id = record_run("05_print_stream", params=vars(a),
                        # fingerprints of the lexicon files the stream uses,
                        inputs=[BASE / "03-lexicon" / n for n in ("units.tsv", "vocab.tsv", "labels.tsv",
                                                                  "pool_neighbours.tsv", "sound_distance.tsv")],
                        # and the log's location.
                        stats={"log": log.name})

    # A flag set to True when you press Ctrl-C.
    stop = {"now": False}
    # When Ctrl-C is pressed, set the flag instead of stopping abruptly mid-line.
    signal.signal(signal.SIGINT, lambda *_: stop.update(now=True))
    # The same for SIGTERM (what a system service sends to stop) and SIGHUP (an SSH connection dropping), 12 Dec 2026.
    signal.signal(signal.SIGTERM, lambda *_: stop.update(now=True))
    signal.signal(signal.SIGHUP, lambda *_: stop.update(now=True))
    # The printer error that ended the run, if one did (switched off, unplugged).
    gone = None
    # Start the word stream with the chosen seed and settings.
    if a.mix == "ramp":
        # The ramp (since 13 Dec 2026): library words heat into morpheme coinages, all under Oulipo constraints by the end.
        from cycle import Ramp
        stream = Ramp(run=a.run, seed=a.seed, cycle=a.cycle, phase=a.phase, walk=a.walk)
    elif a.mix == "staged":
        # The staged cycle (since 9 Dec 2026): sources by stretch, Oulipo runs growing with the heat (cycle.py).
        from cycle import Cycle
        stream = Cycle(run=a.run, seed=a.seed, cycle=a.cycle, phase=a.phase, walk=a.walk)
    elif a.oulipo:
        # Oulipo constraints (since 8 Dec 2026): one at a time, each --stretch words, in the order given.
        from oulipo import Oulipo, CONSTRAINTS
        names = CONSTRAINTS if a.oulipo == "all" else [x.strip() for x in a.oulipo.split(",") if x.strip()]
        bad = [x for x in names if x not in CONSTRAINTS]
        if bad: sys.exit(f"unknown constraint(s): {', '.join(bad)}; choose from {', '.join(CONSTRAINTS)}")
        stream = Oulipo(names, stretch=a.stretch, variant=a.variant, seed=a.seed, cycle=a.cycle, phase=a.phase,
                        walk=a.walk, start_heat=a.heat_start)
    else:
        stream = Stream(seed=a.seed, cycle=a.cycle, phase=a.phase, walk=a.walk, start_heat=a.heat_start)
    # Words printed so far.
    n = 0
    # Whatever happens in this block, the 'finally' part below still runs.
    try:
        # Keep going until Ctrl-C, or until --count words if a count was given:
        while not stop["now"] and (a.count == 0 or n < a.count):
            # the next word; count it;
            t = next(stream); n += 1
            # The cycle's pole (--mix ramp, since 13 Dec 2026): styles show nearness to it.
            pole = getattr(t, "pole", None)
            if meaning and pole != meaning.pole: meaning.set_pole(pole)
            # add it to the receipt, noting the style it got;
            style = rec.add(t)
            # A perverb or an eye-rhyme pair ends its own line.
            if getattr(t, "end", False): rec.flush()
            # for each source word, the text that uses it most, e.g. 'murmur: Wolf Solent (9)';
            src = " | ".join(f"{p}: {sources(p, 1)}" for p in t.parents)
            # write the word's log row: number, text, kind, mode, heat, recipe, parents, sources, style;
            # the word's distance and spread ranks (meaning styles only), for the log's last two columns;
            m = meaning.of(t.parents) if meaning else None
            ms = f"{m[0]:.2f}\t{m[1]:.2f}" if m else "\t"
            log.write(f"{n}\t{t.text}\t{t.kind}\t{t.mode}\t{t.heat:.3f}\t{t.recipe}\t{' '.join(t.parents)}\t{src}\t{style}\t{ms}\t{pole or ''}\n")
            # every 8 words, save the log to disk. (The receipt flush here only applies in column
            # layout, where there is never a half-finished line, so in practice it does nothing.)
            # Since 12 Dec 2026 the log is saved after every word, and forced onto the disk every 8 words,
            # so a crash or power cut loses at most a few log lines.
            log.flush()
            if n % 8 == 0:
                rec.flush() if a.layout == "column" else None
                os.fsync(log.fileno())
            # Wait before the next word (1 ÷ rate seconds).
            time.sleep(1 / a.rate)
    # If the printer disappears (switched off, unplugged), note the error instead of crashing mid-line.
    except PrinterGone as e:
        gone = e
    # On the way out, however the loop ended:
    finally:
        # print the last partial line and feed 4 blank lines (no cut), unless the printer is already gone;
        if gone is None:
            try: rec.flush(); rec.send(FEED(4))
            except PrinterGone as e: gone = e
        # close the backend and the log;
        try: out.close()
        except OSError: pass
        log.close()
        # in preview, end with a line break;
        if a.backend == "stdout": print()
        # report how many words were printed, where the log is, and the archive record's name.
        print(f"[{n} words printed, no cut; log {Path(log.name).name}; archive {run_id}]", file=sys.stderr)
    # A printer error (switched off, unplugged) ends the run with exit code 3, so the gallery launcher knows the
    # printer went away (not a fault in the stream) and just waits for it (13 Dec 2026; was 1).
    if gone is not None: print(f"printer stopped: {gone}", file=sys.stderr); sys.exit(3)

# Run main() when this file is run as a script (not when it is loaded by another script).
if __name__ == "__main__":
    main()
