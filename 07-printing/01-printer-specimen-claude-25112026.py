#!/usr/bin/env python3
"""
01-printer-specimen — The Ear Wants to Name Flowers
Prints a specimen sheet of every typographic lever the SHUAIGUO POS-8370
supports (from its 80MM Printer Programmer Manual), and archives the exact
bytes sent so the workflow stays visible.

USB needs two small packages (no printer driver, no Homebrew):
  pip3 install pyusb libusb-package

Usage:
  python3 01-printer-specimen-claude-25112026.py                 # build + archive only (dry run)
  python3 01-printer-specimen-claude-25112026.py --usb           # print over USB (auto-finds the printer)
  python3 01-printer-specimen-claude-25112026.py --list          # list USB devices, if auto-find fails
  python3 01-printer-specimen-claude-25112026.py --usb --vid 0x0416 --pid 0x5011   # pick one explicitly
  python3 01-printer-specimen-claude-25112026.py --host 192.168.123.100   # print over Ethernet instead

Each run writes, into ./archive/:
  <timestamp>-specimen.bin   raw ESC/POS bytes (can be re-sent later: nc HOST 9100 < file.bin)
  <timestamp>-specimen.log   the same job, one labelled command per line, in hex
"""
import argparse
import datetime
import pathlib
import socket
import sys

ESC, GS = b"\x1b", b"\x1d"
JOB_NAME = "specimen"  # used in archive file names; other scripts override it

# --- command vocabulary (manual page in brackets) ---------------------------
def init():            return ESC + b"@"                       # ESC @   initialise [9]
def font(b):           return ESC + b"M" + bytes([1 if b else 0])  # ESC M  font A 12x24 / B 9x17 [11]
def bold(on):          return ESC + b"E" + bytes([on])         # ESC E   emphasised [10]
def underline(n):      return ESC + b"-" + bytes([n])          # ESC -   0 off, 1 thin, 2 thick [8]
def size(w, h):        return GS + b"!" + bytes([((w - 1) << 4) | (h - 1)])  # GS ! 1-8 x 1-8 [17]
def reverse(on):       return GS + b"B" + bytes([on])          # GS B    white on black [18]
def upside_down(on):   return ESC + b"{" + bytes([on])         # ESC {   180 degrees [14]
def rotate90(on):      return ESC + b"V" + bytes([on])         # ESC V   90 degrees clockwise [11]
def align(n):          return ESC + b"a" + bytes([n])          # ESC a   0 left, 1 centre, 2 right [12]
def char_spacing(n):   return ESC + b" " + bytes([n])          # ESC SP  n x 0.125 mm [3]
def line_spacing(n):   return ESC + b"3" + bytes([n])          # ESC 3   n x 0.125 mm, default 30 [9]
def feed_lines(n):     return ESC + b"d" + bytes([n])          # ESC d   [13]
def cut(n=3):          return GS + b"V" + bytes([66, n])       # GS V 66 n  feed + partial cut (no full cut on this model) [19]

def text(s):           return s.encode("ascii", "replace") + b"\n"


def build():
    """Return a list of (label, bytes) so the log can show what each byte is for."""
    job = [("init", init())]
    add = lambda label, b: job.append((label, b))

    add("centre", align(1))
    add("size 2x2", size(2, 2))
    add("title", text("THE EAR WANTS"))
    add("title", text("TO NAME FLOWERS"))
    add("size 1x1", size(1, 1))
    add("label", text("printer specimen " + datetime.date.today().strftime("%d.%m.%Y")))
    add("left", align(0))
    add("blank", text(""))

    word = "hiss"
    add("label", text("-- font --"))
    add("font A", font(False) + text(f"A 12x24  {word} " * 2))
    add("font B", font(True) + text(f"B 9x17  {word} " * 3))
    add("font A", font(False))

    add("label", text("-- weight / line --"))
    add("bold on", bold(1) + text(f"emphasised  {word}") + bold(0))
    add("underline 1", underline(1) + text(f"underline thin  {word}") + underline(0))
    add("underline 2", underline(2) + text(f"underline thick  {word}") + underline(0))
    add("reverse", reverse(1) + text(f" reverse  {word} ") + reverse(0))

    add("label", text("-- size (width x height) --"))
    for w, h in [(1, 2), (2, 1), (2, 2), (3, 3), (1, 4), (4, 1)]:
        add(f"size {w}x{h}", size(w, h) + text(f"{w}x{h} {word}"))
    add("size 1x1", size(1, 1))

    add("label", text("-- spacing --"))
    for n in (0, 8, 24):
        add(f"char spacing {n}", char_spacing(n) + text(f"{n}: {word} {word}"))
    add("char spacing 0", char_spacing(0))
    add("line spacing 10", line_spacing(10) + text("tight line") + text("tight line"))
    add("line spacing 80", line_spacing(80) + text("loose line") + text("loose line"))
    add("line spacing default", line_spacing(30))

    add("label", text("-- orientation --"))
    add("upside down", upside_down(1) + text(f"upside-down  {word}") + upside_down(0))
    add("rotate 90", rotate90(1) + text(word) + rotate90(0))

    add("label", text("-- alignment --"))
    for n, name in [(0, "left"), (1, "centre"), (2, "right")]:
        add(f"align {name}", align(n) + text(f"{name} {word}"))
    add("left", align(0))

    add("feed", feed_lines(3))
    add("cut", cut(3))
    return job


def archive(job):
    folder = pathlib.Path(__file__).with_name("archive")
    folder.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    data = b"".join(b for _, b in job)
    (folder / f"{stamp}-{JOB_NAME}.bin").write_bytes(data)
    with open(folder / f"{stamp}-{JOB_NAME}.log", "w") as f:
        for label, b in job:
            f.write(f"{label:<22} {b.hex(' ')}\n")
    return data, folder / f"{stamp}-{JOB_NAME}.bin"


# --- USB ---------------------------------------------------------------------
PRINTER_CLASS = 7  # USB printer class; some cheap printers use vendor class 0xFF instead


def _usb():
    try:
        import usb.core, usb.util
    except ImportError:
        sys.exit("USB needs: pip3 install pyusb libusb-package")
    try:  # bundled libusb, so Homebrew isn't required
        import libusb_package
        backend = libusb_package.get_libusb1_backend()
    except ImportError:
        backend = None
    return usb, backend


def _printer_interface(dev):
    for cfg in dev:
        for intf in cfg:
            if intf.bInterfaceClass == PRINTER_CLASS:
                return intf
    return None


def usb_list():
    usb, backend = _usb()
    devs = list(usb.core.find(find_all=True, backend=backend))
    if not devs:
        print("no USB devices visible (is libusb installed? is the printer on?)")
    for d in devs:
        try:
            name = f"{usb.util.get_string(d, d.iManufacturer) or ''} {usb.util.get_string(d, d.iProduct) or ''}".strip()
        except Exception:
            name = "(name unreadable)"
        tag = "  <- printer class" if _printer_interface(d) else ""
        print(f"--vid 0x{d.idVendor:04x} --pid 0x{d.idProduct:04x}  {name}{tag}")


def usb_send(data, vid=None, pid=None):
    usb, backend = _usb()
    if vid and pid:
        dev = usb.core.find(idVendor=vid, idProduct=pid, backend=backend)
    else:
        found = list(usb.core.find(find_all=True, backend=backend,
                                   custom_match=lambda d: _printer_interface(d) is not None))
        if len(found) > 1:
            sys.exit("more than one USB printer found; run --list and pass --vid/--pid")
        dev = found[0] if found else None
    if dev is None:
        sys.exit("printer not found over USB. Run with --list, then pass --vid and --pid "
                 "(the thermal printer is often the one with no name or a 'POS'/'Printer' name).")

    try:
        dev.set_configuration()
    except usb.core.USBError:
        pass  # already configured
    cfg = dev.get_active_configuration()
    intf = _printer_interface(dev) or cfg[(0, 0)]
    try:
        if dev.is_kernel_driver_active(intf.bInterfaceNumber):
            dev.detach_kernel_driver(intf.bInterfaceNumber)
    except (NotImplementedError, usb.core.USBError):
        pass  # not applicable on macOS
    ep = usb.util.find_descriptor(
        intf, custom_match=lambda e:
        usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT)
    if ep is None:
        sys.exit("found the device but no output endpoint; run --list and check it's the printer")
    for i in range(0, len(data), 4096):  # send in chunks so long streams don't time out
        ep.write(data[i:i + 4096], timeout=10000)
    usb.util.dispose_resources(dev)
    print(f"sent over USB to {dev.idVendor:04x}:{dev.idProduct:04x}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--usb", action="store_true", help="print over USB")
    p.add_argument("--list", action="store_true", help="list USB devices and exit")
    p.add_argument("--vid", type=lambda s: int(s, 0), help="USB vendor id, e.g. 0x0416")
    p.add_argument("--pid", type=lambda s: int(s, 0), help="USB product id, e.g. 0x5011")
    p.add_argument("--host", help="printer IP (Ethernet, raw port 9100)")
    p.add_argument("--port", type=int, default=9100)
    args = p.parse_args()

    if args.list:
        usb_list()
        return

    data, path = archive(build())
    print(f"archived {len(data)} bytes -> {path}")
    if args.usb or (args.vid and args.pid):
        usb_send(data, args.vid, args.pid)
    elif args.host:
        with socket.create_connection((args.host, args.port), timeout=5) as s:
            s.sendall(data)
        print(f"sent to {args.host}:{args.port}")
    else:
        print("dry run: add --usb (or --host <printer IP>) to print")


if __name__ == "__main__":
    main()
