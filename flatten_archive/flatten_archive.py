#!/usr/bin/env python3
"""Recursively unpack an archive into a single directory.

Usage:
    python3 flatten_archive.py "backup.tar.gz" "extracted files"
    python3 flatten_archive.py --help

Requires Python 3.8+ with its standard library. ZIP, TAR, gzip, bzip2 and
xz are detected by content, including ZIP-based documents such as .xlsx.
Other files are copied as individual output files. Directory paths are
discarded. Links and special entries in TAR and Unix ZIPs are skipped.

Existing names get a numbered suffix (report_1.csv, report_2.csv, ...).
Use a fresh directory for each run to avoid duplicates. Nested members use
temporary disk space. Use trusted inputs: no size or depth limit is imposed
by the utility. An extraction error stops the run and leaves completed files.
"""

import argparse
import bz2
import gzip
import lzma
import shutil
import stat
import tarfile
import tempfile
import zipfile
import zlib
from pathlib import Path


# Suffixes only determine the suggested output name after decompression.
COMPRESSORS = (
    (b"\x1f\x8b", gzip.open, (".tgz", ".gzip", ".gz")),
    (b"BZh", bz2.open, (".tbz2", ".tbz", ".bz2")),
    (b"\xfd7zXZ\x00", lzma.open, (".txz", ".xz")),
)


def inner_name(name, suffixes):
    for suffix in suffixes:
        if name.lower().endswith(suffix):
            stem = name[:-len(suffix)]
            return stem + ".tar" if suffix.startswith(".t") else stem
    return name + ".out"


def save_file(stream, name, output):
    """Create a leaf file exclusively, including when another run is active."""
    original = Path(name if name not in ("", ".", "..") else "unnamed")
    path = output / original
    number = 0
    while True:
        try:
            destination = path.open("xb")
            break
        except FileExistsError:
            number += 1
            path = output / f"{original.stem}_{number}{original.suffix}"

    try:
        with destination:
            shutil.copyfileobj(stream, destination)
    except BaseException:
        path.unlink()
        raise
    return 1


def unpack_member(stream, name, output):
    # ZIP detection needs to seek backwards. Stage only the current member.
    with tempfile.TemporaryFile() as tmp:
        shutil.copyfileobj(stream, tmp)
        tmp.seek(0)
        return unpack(tmp, name.replace("\\", "/").rsplit("/", 1)[-1], output)


def unpack(stream, name, output):
    """Unwrap a seekable stream and return the number of files written."""
    header = stream.read(6)
    stream.seek(0)
    for magic, opener, suffixes in COMPRESSORS:
        if header.startswith(magic):
            with opener(stream, "rb") as data:
                return unpack_member(data, inner_name(name, suffixes), output)

    count = 0
    if zipfile.is_zipfile(stream):
        with zipfile.ZipFile(stream) as archive:
            for entry in archive.infolist():
                kind = stat.S_IFMT(entry.external_attr >> 16)
                if entry.is_dir() or (entry.create_system == 3 and kind not in (0, stat.S_IFREG)):
                    continue
                with archive.open(entry) as data:
                    count += unpack_member(data, entry.filename, output)
        return count

    # Only an unrecognized TAR header means "ordinary file". Errors while
    # reading an already opened archive should reach the caller.
    stream.seek(0)
    try:
        archive = tarfile.open(fileobj=stream, mode="r:")
    except tarfile.ReadError:
        stream.seek(0)
        return save_file(stream, name, output)

    with archive:
        for entry in archive:
            if entry.isfile():
                with archive.extractfile(entry) as data:
                    count += unpack_member(data, entry.name, output)
    return count


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("input", type=Path, help="archive or compressed file")
    parser.add_argument("output", type=Path, help="destination directory (created if needed)")
    args = parser.parse_args()
    try:
        with args.input.open("rb") as source:
            args.output.mkdir(parents=True, exist_ok=True)
            total = unpack(source, args.input.name, args.output)
    except (OSError, EOFError, RuntimeError, ValueError, tarfile.TarError,
            zipfile.BadZipFile, lzma.LZMAError, zlib.error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(f"Wrote {total} files to {args.output.resolve()}")


if __name__ == "__main__":
    main()
