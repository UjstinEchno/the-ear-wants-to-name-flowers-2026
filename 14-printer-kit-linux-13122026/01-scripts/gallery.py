#!/usr/bin/env python3
"""Gallery launcher for The Ear Wants to Name Flowers (12 Dec 2026). Plain Python 3, no installs.

Runs forever, as a system service (see 08-gallery/ in the Linux printer kit):
  - prints only while the printer is switched on: it waits for /dev/usb/lp*, then starts the stream;
  - if gallery hours are set in 08-gallery/gallery.conf (one line per weekday, or HOURS and DAYS for all days),
    prints only inside them and stops cleanly at closing;
  - if the printer is switched off or unplugged, it stops the stream and waits for the printer to come back;
  - if the stream ends with an error, it starts it again, waiting longer each time it fails quickly (up to 5 min).
Each start is a new run with a new seed: a new cycle, its own log in 05-print-logs/ and record in 06-archive/.
Its own diary goes to 05-print-logs/gallery-launcher.log (and the system journal).
Settings are read again before every start and every few seconds, so editing gallery.conf needs no restart.
"""
# Tools: files and devices, time, signals, starting the stream as a separate program.
import os, sys, stat, time, glob, signal, shlex, datetime, subprocess
from pathlib import Path

# The kit folder (one level above 01-scripts) and the settings file.
KIT = Path(__file__).resolve().parent.parent
CONF = Path(os.environ.get("GALLERY_CONF", KIT / "08-gallery" / "gallery.conf"))
# How often to look for the printer, in seconds (environment variables only for testing).
POLL = float(os.environ.get("GALLERY_POLL", 3))
# How long the stream may take to finish its line and feed paper after being asked to stop.
GRACE = float(os.environ.get("GALLERY_GRACE", 30))
# Wait after a run that ended badly: starts here, doubles after every quick failure, never above the cap.
BACKOFF, BACKOFF_MAX = float(os.environ.get("GALLERY_BACKOFF", 10)), 300
# A run shorter than this counts as a quick failure.
QUICK = float(os.environ.get("GALLERY_QUICK", 60))
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# The launcher's diary file.
LOG = KIT / "05-print-logs" / "gallery-launcher.log"

def say(msg):
    """Write one timestamped line to the terminal or journal and to the diary."""
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f: f.write(line + "\n")
    except OSError: pass

def settings():
    """Read gallery.conf: KEY=value lines; # starts a comment. Missing file = defaults."""
    c = {"DEVICE": "auto", "ARGS": "--mix staged --rate 0.25 --air 96", "HOURS": "", "DAYS": ""}
    try:
        for raw in open(CONF, encoding="utf-8"):
            line = raw.split("#", 1)[0].strip()
            if "=" in line:
                k, v = line.split("=", 1); c[k.strip().upper()] = v.strip().strip('"').strip("'")
    except FileNotFoundError: pass
    return c

def hours(s):
    """'11:00-19:00' -> (660, 1140) in minutes after midnight; empty -> None (always open)."""
    if not s.strip(): return None
    a, b = s.replace(" ", "").replace("\u2013", "-").split("-")
    m = lambda t: int(t.split(":")[0]) * 60 + int((t.split(":") + ["0"])[1])
    return m(a), m(b)

def days(s):
    """'tue-sun' or 'wed thu fri' or 'mon,fri' -> set of weekday numbers (0 = Monday); empty -> every day."""
    out = set()
    for part in s.lower().replace(",", " ").split():
        if "-" in part:
            a, b = (DAYS.index(x[:3]) for x in part.split("-"))
            k = a
            while True:
                out.add(k)
                if k == b: break
                k = (k + 1) % 7
        else: out.add(DAYS.index(part[:3]))
    return out or set(range(7))

def day_rule(c, wd):
    """One weekday's opening (0 = Monday): None = open all day, "closed", or (start, end) in minutes.
    A day's own line (MON=12:00-20:00, TUE=closed) wins. Once any day has a line, a day without one is closed;
    with no day lines at all, every day follows HOURS and DAYS."""
    v = c.get(DAYS[wd].upper(), "").strip().lower()
    if v:
        if v in ("closed", "off", "no", "-"): return "closed"
        if v in ("all day", "always", "open"): return None
        return hours(v)
    if any(c.get(d.upper(), "").strip() for d in DAYS): return "closed"
    if wd not in days(c["DAYS"]): return "closed"
    return hours(c["HOURS"])

def open_now(c, now=None):
    """True if the gallery is open now. A window like 22:00-02:00 crosses midnight: its small hours belong to the
    day it opened."""
    now = now or datetime.datetime.now()
    m, wd = now.hour * 60 + now.minute, now.weekday()
    r = day_rule(c, wd)
    if r is None: return True
    if r != "closed":
        a, b = r
        if (a <= b and a <= m < b) or (a > b and m >= a): return True
    y = day_rule(c, (wd - 1) % 7)
    if y not in (None, "closed") and y[0] > y[1] and m < y[1]: return True
    return False

def today(c):
    """Today's opening as written in the settings, for the diary."""
    wd = datetime.datetime.now().weekday()
    r = day_rule(c, wd)
    return f"{DAYS[wd]}: " + ("all day" if r is None else r if r == "closed" else f"{r[0] // 60:02d}:{r[0] % 60:02d}-{r[1] // 60:02d}:{r[1] % 60:02d}")

def printer(c):
    """The printer's device path if it's there and writable, else None. 'auto' takes the first /dev/usb/lp*."""
    cands = sorted(glob.glob("/dev/usb/lp*")) if c["DEVICE"] == "auto" else [c["DEVICE"]]
    for d in cands:
        try:
            if stat.S_ISCHR(os.stat(d).st_mode) and os.access(d, os.W_OK): return d
        except OSError: pass
    return None

# Set when the launcher itself is asked to stop (system shutdown, systemctl stop, Ctrl-C).
stopping = False
def ask_stop(*_):
    global stopping; stopping = True
signal.signal(signal.SIGTERM, ask_stop); signal.signal(signal.SIGINT, ask_stop)

def nap(sec):
    """Sleep in small steps, so a stop request is answered at once."""
    end = time.time() + sec
    while not stopping and time.time() < end: time.sleep(min(0.5, end - time.time()))

def finish(p, why):
    """Ask the stream to stop like Ctrl-C (it prints its last line and feeds paper); force it after GRACE seconds."""
    say(f"stopping the stream: {why}")
    try: p.send_signal(signal.SIGINT)
    except ProcessLookupError: return
    try: p.wait(GRACE)
    except subprocess.TimeoutExpired:
        say(f"the stream didn't stop within {GRACE:.0f} s (printer busy or out of paper?): forcing it")
        p.kill(); p.wait()

def main():
    say(f"launcher started (kit {KIT}, settings {CONF})")
    wait = BACKOFF; told = None
    while not stopping:
        c = settings()
        # Closed: wait, checking again every 10 s.
        if not open_now(c):
            if told != "closed": say(f"gallery closed ({today(c)}): waiting"); told = "closed"
            nap(10); continue
        # Printer off or unplugged: wait for it.
        dev = printer(c)
        if dev is None:
            if told != "printer": say("waiting for the printer (switch it on / plug it in)"); told = "printer"
            nap(POLL); continue
        told = None
        # Start the stream on that device with the settings' options.
        cmd = [sys.executable, str(KIT / "01-scripts" / "05_print_stream.py"), "--backend", "file", "--out", dev] + shlex.split(c["ARGS"])
        say("printer found at " + dev + ": starting  " + " ".join(cmd[1:]))
        t0 = time.time(); p = subprocess.Popen(cmd, cwd=str(KIT))
        # Watch it: stop it cleanly at closing time, when the printer goes, or when the launcher is stopped.
        why = None
        while p.poll() is None:
            nap(1)
            if stopping: why = "launcher stopping"
            elif not open_now(settings()): why = "closing time"
            elif printer(c) != dev: why = "printer switched off or unplugged"
            if why: finish(p, why); break
        rc, ran = p.wait(), time.time() - t0
        say(f"stream ended after {ran / 60:.1f} min, exit code {rc}" + (f" ({why})" if why else ""))
        if stopping: break
        # Planned stops start again at once (when the printer or the opening hours allow).
        if why or rc == 0: wait = BACKOFF; continue
        # Exit code 3 = the printer went away (switched off, unplugged) before the launcher noticed: not a fault,
        # so no growing wait; it just waits for the printer as usual (13 Dec 2026).
        if rc == 3:
            say("the printer went away: waiting for it"); wait = BACKOFF; nap(POLL); continue
        # An error: wait before trying again, longer each time it fails quickly.
        say(f"waiting {wait:.0f} s before trying again"); nap(wait)
        wait = min(wait * 2, BACKOFF_MAX) if ran < QUICK else BACKOFF
    say("launcher stopped")

if __name__ == "__main__":
    main()
