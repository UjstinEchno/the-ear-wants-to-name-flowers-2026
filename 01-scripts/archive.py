"""Run archive: every pipeline step records what it did, with what, and to what.

Each run writes 06-archive/<timestamp>_<step>/ containing
  run.json   - step, time, settings, counts, and SHA-256 fingerprints of inputs and outputs
  scripts/   - an exact copy of the code that ran (the method at that moment)
  + snapshots of small, human-made or human-readable files (labels, seeds, units)
and appends one line to 06-archive/runs.tsv, the index of all runs."""
# Built-in toolkits: fingerprints, JSON files, copying files, dates, user name, machine, system.
import hashlib, json, shutil, datetime, getpass, platform, sys
# A convenient way to work with file paths.
from pathlib import Path

# The project folder (one level above 01-scripts/).
BASE = Path(__file__).resolve().parent.parent
# Where the archive lives.
ARCH = BASE / "06-archive"

# The SHA-256 fingerprint of a file: 64 characters that change if even one byte of the file changes.
def sha(path):
    # Start a fingerprint.
    h = hashlib.sha256()
    # Open the file as raw bytes.
    with open(path, "rb") as f:
        # Feed it in 1 MB pieces until the end (so large files don't fill the memory).
        for block in iter(lambda: f.read(1 << 20), b""): h.update(block)
    # Hand back the finished fingerprint as text.
    return h.hexdigest()

# One fingerprint for all the scripts together: the 'method hash'.
def method_hash():
    # Note that comments count too: annotating the code changes the hash, not the results.
    """Fingerprint of all scripts together: same hash = same method."""
    # Start a fingerprint.
    h = hashlib.sha256()
    # For each script in 01-scripts/, in alphabetical order:
    for p in sorted((BASE / "01-scripts").glob("*.py")):
        # feed in its name and its full contents.
        h.update(p.name.encode()); h.update(p.read_bytes())
    # Keep the first 12 characters: enough to tell versions apart.
    return h.hexdigest()[:12]

# Describe a list of files: path, size and fingerprint for each.
def describe(paths):
    # The descriptions.
    out = []
    # For each path given:
    for p in paths:
        # treat it as a path;
        p = Path(p)
        # only describe things that are files (folders and missing files are skipped):
        if p.is_file():
            # path relative to the project folder when inside it, otherwise in full,
            out.append({"path": str(p.relative_to(BASE)) if BASE in p.parents else str(p),
                        # size in bytes, and fingerprint.
                        "bytes": p.stat().st_size, "sha256": sha(p)})
    # Hand back the descriptions.
    return out

# File a record of one run. Called at the end of each step with: the step's name,
# its settings, the files it read and wrote, its counts, and files to copy as snapshots.
def record_run(step, params=None, inputs=(), outputs=(), stats=None, snapshot=()):
    # The current date and time.
    now = datetime.datetime.now()
    # The run's name, e.g. 20261125-154113_03_decompose.
    run_id = f"{now:%Y%m%d-%H%M%S}_{step}"
    # Its folder, and a counter in case the name is taken.
    d, k = ARCH / run_id, 2
    # If a run with this name already exists (same second), add -2, -3… instead of merging.
    while d.exists(): d = ARCH / f"{run_id}-{k}"; k += 1     # never merge two runs
    # The final name.
    run_id = d.name
    # Create the folder.
    d.mkdir(parents=True)
    # Copy every script into it, exactly as it is now (skipping Python's cache files).
    shutil.copytree(BASE / "01-scripts", d / "scripts", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    # For each file to snapshot:
    for p in snapshot:
        # treat it as a path;
        p = Path(p)
        # if it exists, copy it in (keeping its date).
        if p.is_file(): shutil.copy2(p, d / p.name)
    # Build the record: run name, step, start time,
    rec = {"run": run_id, "step": step, "started": now.isoformat(timespec="seconds"),
           # method hash, Python version,
           "method_hash": method_hash(), "python": sys.version.split()[0],
           # machine, user name,
           "machine": platform.platform(), "user": getpass.getuser(),
           # the exact command typed, the settings, the counts,
           "command": " ".join(sys.argv), "params": params or {}, "stats": stats or {},
           # and descriptions of every file read and written.
           "inputs": describe(inputs), "outputs": describe(outputs)}
    # Save it as run.json, laid out readably, keeping accented characters as they are.
    (d / "run.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    # The index of all runs.
    idx = ARCH / "runs.tsv"
    # Does it exist yet?
    new = not idx.exists()
    # Open it to add a line at the end.
    with open(idx, "a", encoding="utf-8") as f:
        # New index: write its header row first.
        if new: f.write("run\tstep\tmethod_hash\tparams\tstats\n")
        # Add one line: run name, step, method hash, settings, counts.
        f.write(f"{run_id}\t{step}\t{rec['method_hash']}\t{json.dumps(params or {})}\t{json.dumps(stats or {})}\n")
    # Hand back the run's name.
    return run_id
