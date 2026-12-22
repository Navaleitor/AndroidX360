"""Reader for XDVDFS (the Xbox / Xbox 360 game disc file system, a.k.a. GDFX).

Layout: 2048-byte sectors. The volume descriptor sits 32 sectors into the game
partition and starts and ends with ``MICROSOFT*XBOX*MEDIA``. Directories are
binary trees of entries::

    u16 left    (offset of the left child, in 4-byte units; 0 = none)
    u16 right   (offset of the right child, in 4-byte units; 0 = none)
    u32 sector  (first sector of the file or directory)
    u32 size
    u8  attributes (0x10 = directory)
    u8  name_length
    name (ASCII), entry padded to 4 bytes

All integers are little-endian. Xbox 360 discs put the game partition at an
offset that depends on the disc type, so we probe the known ones.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterator

SECTOR = 0x800
MAGIC = b"MICROSOFT*XBOX*MEDIA"
ATTR_DIRECTORY = 0x10

# Offsets of the game partition: plain/rebuilt image, XGD3, XGD2, XGD1.
PARTITION_OFFSETS = (0x0, 0x2080000, 0xFD90000, 0x18300000)


class XdvdfsError(Exception):
    pass


@dataclass(frozen=True)
class Entry:
    path: PurePosixPath
    sector: int
    size: int
    attributes: int

    @property
    def is_dir(self) -> bool:
        return bool(self.attributes & ATTR_DIRECTORY)


class Xdvdfs:
    def __init__(self, fp: BinaryIO):
        self.fp = fp
        self.partition = self._find_partition()
        header = self._read(self.partition + 32 * SECTOR, SECTOR)
        self.root_sector, self.root_size = struct.unpack_from("<II", header, len(MAGIC))

    @classmethod
    def open(cls, path: Path) -> "Xdvdfs":
        return cls(open(path, "rb"))

    def close(self) -> None:
        self.fp.close()

    def __enter__(self) -> "Xdvdfs":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _read(self, offset: int, size: int) -> bytes:
        self.fp.seek(offset)
        data = self.fp.read(size)
        if len(data) != size:
            raise XdvdfsError(f"short read at 0x{offset:X}")
        return data

    def _find_partition(self) -> int:
        for base in PARTITION_OFFSETS:
            try:
                head = self._read(base + 32 * SECTOR, SECTOR)
            except XdvdfsError:
                continue
            if head.startswith(MAGIC) and head[SECTOR - len(MAGIC):] == MAGIC:
                return base
        raise XdvdfsError("not an Xbox 360 disc image (no XDVDFS volume descriptor found)")

    def _sector_offset(self, sector: int) -> int:
        return self.partition + sector * SECTOR

    def _walk_dir(self, sector: int, size: int, parent: PurePosixPath) -> Iterator[Entry]:
        if size == 0:
            return
        table = self._read(self._sector_offset(sector), size)
        stack = [0]
        seen: set[int] = set()
        while stack:
            off = stack.pop()
            if off in seen or off + 14 > len(table):
                continue
            seen.add(off)
            left, right, ent_sector, ent_size, attrs, name_len = struct.unpack_from("<HHIIBB", table, off)
            if left == 0xFFFF and right == 0xFFFF:
                continue  # padding
            name = table[off + 14: off + 14 + name_len].decode("ascii", errors="replace")
            entry = Entry(parent / name, ent_sector, ent_size, attrs)
            yield entry
            if entry.is_dir:
                yield from self._walk_dir(ent_sector, ent_size, entry.path)
            if left:
                stack.append(left * 4)
            if right:
                stack.append(right * 4)

    def entries(self) -> Iterator[Entry]:
        yield from self._walk_dir(self.root_sector, self.root_size, PurePosixPath(""))

    def read_file(self, entry: Entry, chunk: int = 8 << 20) -> Iterator[bytes]:
        offset, left = self._sector_offset(entry.sector), entry.size
        while left:
            n = min(chunk, left)
            yield self._read(offset, n)
            offset += n
            left -= n

    def extract(self, dest: Path) -> int:
        """Extract every file under ``dest``; returns the number of files."""
        count = 0
        for entry in self.entries():
            target = dest.joinpath(*entry.path.parts)
            if not target.resolve().is_relative_to(dest.resolve()):
                raise XdvdfsError(f"unsafe path in image: {entry.path}")
            if entry.is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "wb") as out:
                for data in self.read_file(entry):
                    out.write(data)
            count += 1
        return count
