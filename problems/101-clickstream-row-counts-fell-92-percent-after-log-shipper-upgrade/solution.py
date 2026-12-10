"""Read every member of a concatenated gzip file, not just the first.

A clickstream loader decompressed hourly event files with a single
zlib.decompressobj. After the log shipper was upgraded to flush a new gzip
member every five minutes, each file held twelve gzip members back to back.
A single decompressor stops at the end of the first member and leaves the
rest in ``unused_data``, which nobody read, so 11 of every 12 chunks were
dropped without any error. The fix keeps decompressing until the input is
used up, and fails loudly on truncated or corrupt data instead of returning
whatever it managed to read.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass

# wbits = 16 + MAX_WBITS tells zlib to expect a gzip header and trailer.
GZIP_WBITS = 16 + zlib.MAX_WBITS
GZIP_MAGIC = b"\x1f\x8b"


class CorruptFile(Exception):
    """The file is truncated or has bytes that are not a gzip member."""


@dataclass(frozen=True)
class LoadResult:
    rows: list[str]
    members: int


# --------------------------------------------------------------------------
# ORIGINAL: one decompressor for the whole file
# --------------------------------------------------------------------------

def naive_decompress(data: bytes) -> bytes:
    """Decompress with one decompressobj.

    It returns only the first gzip member; the other members sit in
    ``unused_data`` and are silently ignored. A truncated file also "works":
    it returns the part that could be decoded.
    """
    decompressor = zlib.decompressobj(GZIP_WBITS)
    return decompressor.decompress(data)


# --------------------------------------------------------------------------
# FIX: loop over members, verify each one finished
# --------------------------------------------------------------------------

def decompress_one_member(data: bytes) -> tuple[bytes, bytes]:
    """Decompress the gzip member at the start of ``data``.

    Returns (decompressed bytes, bytes left after this member).
    """
    if not data.startswith(GZIP_MAGIC):
        raise CorruptFile("data after the last member is not a gzip member")
    decompressor = zlib.decompressobj(GZIP_WBITS)
    try:
        output = decompressor.decompress(data)
    except zlib.error as error:
        raise CorruptFile(f"invalid gzip data: {error}") from error
    # eof is only True once the member's trailer (CRC and size) was read
    # and checked. Without it, the file was cut off mid-member.
    if not decompressor.eof:
        raise CorruptFile("file ends in the middle of a gzip member (truncated upload?)")
    return output, decompressor.unused_data


def decompress_all_members(data: bytes) -> tuple[bytes, int]:
    """Decompress every member in order; return (bytes, number of members)."""
    if not data:
        raise CorruptFile("file is empty")
    chunks = []
    members = 0
    remaining = data
    while remaining:
        output, remaining = decompress_one_member(remaining)
        chunks.append(output)
        members += 1
    return b"".join(chunks), members


def split_rows(text: bytes) -> list[str]:
    """One event per line; ignore the final newline."""
    return text.decode("utf-8").splitlines()


def naive_load(data: bytes) -> list[str]:
    """Original loader."""
    return split_rows(naive_decompress(data))


def load(data: bytes) -> LoadResult:
    """Fixed loader: all members, or an error."""
    text, members = decompress_all_members(data)
    return LoadResult(split_rows(text), members)
