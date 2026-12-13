# The Ear Wants to Name Flowers — printer kit for Linux (13 Dec 2026, the seven poles): the gallery version

**Installed at Gallery ARKA from 13 Dec 2026.** It replaces `13-printer-kit-linux-12122026` (kept as the fallback:
`sh 08-gallery/install.sh` from inside that folder brings it back). New in this kit:
- `--mix ramp` chooses one of the seven poles at random for each cycle (event, wave, sensation, object, flux, music,
  voice; never the same twice running). That pole becomes "sound" for the cycle: library words, the walk and the
  coinage stems are pulled toward it (the nearest words about 20 times as likely as the farthest; `01-scripts/poles.py`),
  and the styles show nearness to it instead of to the onomatopoeia centre. The log gains a `pole` column.
- Only a failed write to the printer counts as "printer went away" (exit code 3); other errors show as themselves.
- More words near the pole means more solid styles (about 29% reverse, against about 11%): a darker receipt;
  paper per word about 0.88 cm at `--air 96`. 40 cycles and 12,000+ words without failure.

Everything the stream needs to print, and nothing else: the scripts, the word sheets it reads (working set,
word groups, neighbours, distances, the Oulipo tables) and the provenance tables for `trace.py`. Plain Python 3,
no installs. The full project (corpus, models, viewers) stays on the Mac; rebuild the kit there after changing
labels or retraining.

New since the 9 Dec kit: the gallery launcher (section 0), clean stops on SIGTERM, a refusal to write into a plain
file when the printer is off, curly apostrophes printed as apostrophes, and the log saved after every word.

New in the 9 Dec kit: the staged cycle (`--mix staged`), the morpheme combiner, the nine Oulipo constraints,
more room on the paper (`--gap`, `--air`), and word lists rebuilt on the retrained (citation-cleaned) models.

## 0. Gallery: print whenever the printer is on (install once)
    tar -xzf 14-printer-kit-linux-13122026.tar.gz
    cd 14-printer-kit-linux-13122026
    sh 08-gallery/install.sh

It asks for your password once. From then on, at every boot, with nobody logged in:
- **printer switched on** → printing starts within a few seconds;
- **printer switched off or unplugged** → the stream stops and waits; switch it on and it starts again;
- **gallery hours** → one line per day in `08-gallery/gallery.conf`, set to Gallery ARKA's hours (Mon, Tue closed;
  Wed–Fri 12:00–20:00; Sat, Sun 12:00–17:00). Outside them it waits, and at closing time it finishes its line,
  feeds a little paper and stops (never cuts). `closed` closes a day; once any day has a line, a day without one is
  closed; empty all seven to print whenever the printer is on;
- **an error** → it tries again after 10 s, waiting longer each time it fails quickly (up to 5 minutes);
- **the computer crashes or loses power** → when it boots again, the service starts by itself and waits for the printer.
  Each start is a new cycle with a new seed. The log is saved after every word, so at most a few lines are lost.

Speed and spacing are `ARGS=` in `08-gallery/gallery.conf` (default `--mix ramp --rate 0.25 --air 96`: about
9 hours per 80 m roll). Edits are picked up within seconds; a new ARGS applies from the next start.
The install also stops the machine from sleeping or suspending, even with the lid closed (`08-gallery/uninstall.sh`
undoes everything except the logs and archive).

| to | run |
|---|---|
| watch it live | `journalctl -u ear-printer -f` |
| see its diary | `tail 05-print-logs/gallery-launcher.log` |
| stop it until next boot | `sudo systemctl stop ear-printer` |
| start it again | `sudo systemctl start ear-printer` |
| turn it off for good | `sh 08-gallery/uninstall.sh` |

Don't run `05_print_stream.py` by hand on the printer while the service is running: stop the service first,
or two streams will print into each other.

Also in the computer's BIOS/UEFI setup, if it has one: set **Restore on AC power loss** (or *After power failure*)
to **Power On**, so the computer starts by itself after a power cut. Without it, it stays off until someone presses the button.

## 1. Unpack and check (by hand)
    python3 01-scripts/05_print_stream.py --mix staged --count 40

The last line prints 40 words in the terminal, no paper.

## 2. Connect the POS-8370
    ls /dev/usb/lp*
    sudo usermod -aG lp $USER
    printf 'hello\n\n\n' > /dev/usb/lp0

The middle line is needed once; log out and back in after it. If there is no /dev/usb/lp0, use pyusb:
`sudo apt install libusb-1.0-0 && pip3 install --user pyusb`, then `--backend usb` (with sudo, or a udev rule)
in place of `--backend file --out /dev/usb/lp0` below. Over Ethernet: `--backend net --host 192.168.x.x`.

## 3. Print
    python3 01-scripts/05_print_stream.py --backend file --out /dev/usb/lp0 --mix staged

The staged cycle, endless. Ctrl-C stops: the printer feeds a little paper and never cuts.
Add any of these to the line:

| option | what it does |
|---|---|
| `--count 400` | stop after 400 words (one cycle) |
| `--seed 11` | replay a run exactly |
| `--rate 1` | words per second (default 2) |
| `--run 40` | words per Oulipo run in the staged cycle (default 24) |
| `--mix ramp` | (13 Dec 2026, the gallery default) library words heat into morpheme coinages: by 80% of each cycle every word is a coinage under an Oulipo constraint, held to the end |
| `--gap 3 --air 64` | letters between words, dots of paper under each line (8 dots = 1 mm); `--gap 1 --air 0` is the old tight stream |
| `--styles plain` | every word unstyled (`random`: the 25 Nov random styles) |
| `--layout column` | one word per line |
| `--walk 0` | neighbour walk off |
| `--oulipo prisoner` | one constraint (instead of `--mix staged`): univocalism, lipogram, prisoner, beau-present, measures, n+7, slenderizing, eye-rhymes, perverbs, or `all`, or a comma list |
| `--variant o` | fix a constraint's choice: the vowel, the letter, or dictionary/meaning for n+7 |
| `--oulipo morphemes` | a stretch of morpheme coinages only |

Without `--mix staged` (and without `--oulipo`) the stream runs the original heat cycle.

## 4. Afterwards
Logs land in `05-print-logs/`, run records in `06-archive/`. Copy both back into the Mac project to keep one
archive. `python3 01-scripts/trace.py <word>` follows any printed word to its books.
The full list of commands is the "Printer commands" tab of the remix-parameters spreadsheet.
