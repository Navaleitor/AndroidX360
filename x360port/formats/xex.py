"""Reader for XEX2 headers (the Xbox 360 executable container).

Only the header is parsed: identity (title id, media id, version), the load
address and entry point, the import libraries and whether the PE image is
compressed or encrypted. Recompiling is ReXGlue's job; this gives the pipeline
what it needs to decide, name and check things. All integers are big-endian.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

MAGIC = b"XEX2"
MODULE_FLAG_DLL = 0x8

KEY_RESOURCE_INFO = 0x000002FF
KEY_FILE_FORMAT_INFO = 0x000003FF
KEY_ENTRY_POINT = 0x00010100
KEY_IMAGE_BASE = 0x00010201
KEY_IMPORT_LIBRARIES = 0x000103FF
KEY_ORIGINAL_PE_NAME = 0x000183FF
KEY_EXECUTION_INFO = 0x00040006
KEY_GAME_RATINGS = 0x00040310

ENCRYPTION = {0: "none", 1: "normal"}
COMPRESSION = {0: "none", 1: "basic", 2: "normal (LZX)", 3: "delta"}


class XexError(Exception):
    pass


@dataclass
class XexInfo:
    module_flags: int
    pe_offset: int
    security_offset: int
    headers: dict[int, int] = field(default_factory=dict)
    entry_point: int | None = None
    image_base: int | None = None
    title_id: int | None = None
    media_id: int | None = None
    version: int | None = None
    disc_number: int | None = None
    disc_count: int | None = None
    original_pe_name: str | None = None
    import_libraries: list[str] = field(default_factory=list)
    encryption: str | None = None
    compression: str | None = None

    @property
    def is_dll(self) -> bool:
        return bool(self.module_flags & MODULE_FLAG_DLL)

    @property
    def title_id_hex(self) -> str | None:
        return None if self.title_id is None else f"{self.title_id:08X}"

    def version_string(self) -> str | None:
        if self.version is None:
            return None
        v = self.version
        return f"{v >> 28}.{(v >> 24) & 0xF}.{(v >> 8) & 0xFFFF}.{v & 0xFF}"

    def to_json(self) -> dict:
        hexa = lambda v: None if v is None else f"0x{v:08X}"  # noqa: E731
        return {
            "title_id": self.title_id_hex,
            "media_id": hexa(self.media_id),
            "version": self.version_string(),
            "disc": None if self.disc_number is None else f"{self.disc_number}/{self.disc_count}",
            "entry_point": hexa(self.entry_point),
            "image_base": hexa(self.image_base),
            "original_pe_name": self.original_pe_name,
            "import_libraries": self.import_libraries,
            "encryption": self.encryption,
            "compression": self.compression,
            "module_flags": hexa(self.module_flags),
            "optional_headers": sorted(f"0x{k:08X}" for k in self.headers),
        }


def _u32(data: bytes, off: int) -> int:
    if off + 4 > len(data):
        raise XexError(f"header truncated at 0x{off:X}")
    return struct.unpack_from(">I", data, off)[0]


def parse(data: bytes) -> XexInfo:
    if data[:4] != MAGIC:
        raise XexError("not an XEX2 file")
    flags, pe_off, _reserved, sec_off, count = struct.unpack_from(">IIIII", data, 4)
    info = XexInfo(module_flags=flags, pe_offset=pe_off, security_offset=sec_off)
    for i in range(count):
        key, value = struct.unpack_from(">II", data, 24 + i * 8)
        info.headers[key] = value

    h = info.headers
    info.entry_point = h.get(KEY_ENTRY_POINT)
    info.image_base = h.get(KEY_IMAGE_BASE)

    if KEY_EXECUTION_INFO in h:
        off = h[KEY_EXECUTION_INFO]
        info.media_id = _u32(data, off)
        info.version = _u32(data, off + 4)
        info.title_id = _u32(data, off + 12)
        info.disc_number = data[off + 18]
        info.disc_count = data[off + 19]

    if KEY_ORIGINAL_PE_NAME in h:
        off = h[KEY_ORIGINAL_PE_NAME]
        size = _u32(data, off)
        info.original_pe_name = data[off + 4: off + size].split(b"\0", 1)[0].decode("ascii", "replace")

    if KEY_FILE_FORMAT_INFO in h:
        off = h[KEY_FILE_FORMAT_INFO]
        enc, comp = struct.unpack_from(">HH", data, off + 4)
        info.encryption = ENCRYPTION.get(enc, f"unknown ({enc})")
        info.compression = COMPRESSION.get(comp, f"unknown ({comp})")

    if KEY_IMPORT_LIBRARIES in h:
        off = h[KEY_IMPORT_LIBRARIES]
        _size, strings_size, string_count = struct.unpack_from(">III", data, off)
        table = data[off + 12: off + 12 + strings_size]
        names = [s.decode("ascii", "replace") for s in table.split(b"\0") if s]
        info.import_libraries = names[:string_count]

    if info.image_base is None:
        # Older XEX2 files keep the load address in the security info block.
        info.image_base = _u32(data, sec_off + 0x110)
    return info


def parse_file(path: Path) -> XexInfo:
    with open(path, "rb") as fp:
        head = fp.read(24)
        if head[:4] != MAGIC:
            raise XexError(f"{path}: not an XEX2 file")
        pe_offset = struct.unpack_from(">I", head, 8)[0]
        fp.seek(0)
        return parse(fp.read(max(pe_offset, 24)))
