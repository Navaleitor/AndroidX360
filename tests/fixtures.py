"""Builders for tiny synthetic XDVDFS images and XEX2 headers (no game data)."""

from __future__ import annotations

import struct

from x360port.formats.xdvdfs import ATTR_DIRECTORY, MAGIC, SECTOR

TITLE_ID = 0x41560817


def make_xex(title_id: int = TITLE_ID, entry: int = 0x82123450, base: int = 0x82000000,
             flags: int = 0) -> bytes:
    headers = []
    body = bytearray()
    data_start = 24 + 5 * 8

    def add_block(key: int, blob: bytes) -> None:
        headers.append((key, data_start + len(body)))
        body.extend(blob)

    headers.append((0x00010100, entry))
    headers.append((0x00010201, base))
    # execution info: media, version, base version, title id, platform, type, disc n, disc count, savegame
    add_block(0x00040006, struct.pack(">IIIIBBBBI", 0xDEADBEEF, 0x20003000, 0, title_id, 0, 0, 1, 1, 0))
    name = b"game.pe\0"
    add_block(0x000183FF, struct.pack(">I", 4 + len(name)) + name)
    strings = b"xboxkrnl.exe\0\0\0\0xam.xex\0"
    add_block(0x000103FF, struct.pack(">III", 12 + len(strings), len(strings), 2) + strings)
    head = b"XEX2" + struct.pack(">IIIII", flags, 0x1000, 0, 0, len(headers))
    for key, value in headers:
        head += struct.pack(">II", key, value)
    data = bytearray(head + body)
    data.extend(b"\0" * (0x1000 - len(data)))
    return bytes(data)


def _entry(left: int, right: int, sector: int, size: int, attrs: int, name: str) -> bytes:
    raw = struct.pack("<HHIIBB", left, right, sector, size, attrs, len(name)) + name.encode()
    return raw + b"\0" * (-len(raw) % 4)


def make_iso(files: dict[str, bytes], partition: int = 0) -> bytes:
    """Root dir with the given files plus a 'media' subfolder holding one file."""
    sub_payload = b"hello from media"
    names = sorted(files)
    next_sector = 36
    sectors = {}
    for name in names:
        sectors[name] = next_sector
        next_sector += max(1, -(-len(files[name]) // SECTOR))
    sub_file_sector = next_sector
    sub_dir_sector = next_sector + 1
    root_sector = next_sector + 2

    sub_table = _entry(0, 0, sub_file_sector, len(sub_payload), 0, "intro.bin")
    sub_table += b"\xff" * (SECTOR - len(sub_table))

    # Root: right-leaning chain of entries.
    entries = [(n, sectors[n], len(files[n]), 0) for n in names]
    entries.append(("media", sub_dir_sector, SECTOR, ATTR_DIRECTORY))
    blobs, offset = [], 0
    sizes = [len(_entry(0, 0, 0, 0, 0, n)) for n, *_ in entries]
    for i, (name, sector, size, attrs) in enumerate(entries):
        right = (offset + sizes[i]) // 4 if i + 1 < len(entries) else 0
        blobs.append(_entry(0, right, sector, size, attrs, name))
        offset += sizes[i]
    root_table = b"".join(blobs)
    root_table += b"\xff" * (SECTOR - len(root_table))

    image = bytearray(partition + (root_sector + 1) * SECTOR)
    vd = MAGIC + struct.pack("<IIQ", root_sector, SECTOR, 0)
    vd += b"\0" * (SECTOR - len(vd) - len(MAGIC)) + MAGIC
    image[partition + 32 * SECTOR: partition + 33 * SECTOR] = vd
    for name in names:
        start = partition + sectors[name] * SECTOR
        image[start:start + len(files[name])] = files[name]
    image[partition + sub_file_sector * SECTOR: partition + sub_file_sector * SECTOR + len(sub_payload)] = sub_payload
    image[partition + sub_dir_sector * SECTOR: partition + (sub_dir_sector + 1) * SECTOR] = sub_table
    image[partition + root_sector * SECTOR: partition + (root_sector + 1) * SECTOR] = root_table
    return bytes(image)
