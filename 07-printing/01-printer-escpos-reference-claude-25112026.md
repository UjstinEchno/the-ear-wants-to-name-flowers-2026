# POS-8370 ESC/POS reference (from the 80MM Printer Programmer Manual)

Printer: SHUAIGUO POS-8370, 80 mm, USB/Ethernet, auto-cutter. Talk to it with raw ESC/POS bytes. No driver is needed.

**Connection: USB.** Raw bytes go straight to the printer's USB output endpoint via pyusb (`pip3 install pyusb libusb-package`, no Homebrew needed). Ethernet (raw port 9100) is a fallback.

## Typographic levers (for weight / style / size)
| Lever | Command | Hex | Notes |
|---|---|---|---|
| Font | ESC M n | 1B 4D 00/01 | A = 12×24 dots, B = 9×17 dots |
| Weight | ESC E n | 1B 45 01/00 | emphasised; ESC G (double-strike) looks the same on this model |
| Underline | ESC - n | 1B 2D 00/01/02 | off / 1-dot / 2-dot |
| Size | GS ! n | 1D 21 n | width and height each 1–8, independent. n = (w-1)<<4 \| (h-1) |
| Reverse | GS B n | 1D 42 01/00 | white on black |
| Upside-down | ESC { n | 1B 7B 01/00 | only at line start |
| Rotate 90° | ESC V n | 1B 56 01/00 | |
| Alignment | ESC a n | 1B 61 00/01/02 | left / centre / right |
| Letter spacing | ESC SP n | 1B 20 n | n × 0.125 mm |
| Line spacing | ESC 3 n | 1B 33 n | n × 0.125 mm, default 30 |
| Combined | ESC ! n | 1B 21 n | bits: 1 font B, 8 bold, 16 double-h, 32 double-w, 128 underline |

## Paper / control
- Initialise: ESC @ (1B 40)
- Feed n lines: ESC d n (1B 64 n)
- **Cut: GS V 66 n (1D 56 42 n).** This feeds and then does a partial cut. The model has **no full cut**, so GS V 0 / 65 are not supported.
- Buzzer: ESC B n t (1B 42 n t) beeps n times (1–9), t × 100 ms.
- Status, for a continuous stream: DLE EOT 4 (10 04 04) reports paper roll sensor status (bits 5–6 set = paper out). DLE EOT 3 reports cutter or print-head temperature errors.

## Images and codes
- Raster bitmap: GS v 0 m xL xH yL yH data, 203 dpi. Use this for any custom font or rendered text image. Note: style commands do not apply to bitmaps.
- Barcodes: GS k (UPC, EAN, CODE39, ITF, CODABAR…)
- QR: ESC Z m n k dL dH data

## Open questions (check on the self-test page: hold FEED while powering on)
- USB vendor/product ID (run the script with `--list`)
- Print width in dots (likely 576 = 48 chars font A / 64 chars font B)
- Which code page numbers ESC t n maps to. The manual doesn't list them. This matters for curly quotes, dashes and accents in the corpus.

Specimen script: `01-printer-specimen-claude-25112026.py` (`--usb`, `--list`, `--vid/--pid`, or `--host`) prints every lever above and archives the exact bytes (.bin plus a labelled hex .log) for each job.
