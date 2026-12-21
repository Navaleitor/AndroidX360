import io
import tempfile
import unittest
from pathlib import Path

from tests.fixtures import TITLE_ID, make_iso, make_xex
from x360port.formats import xdvdfs, xex


class XexTest(unittest.TestCase):
    def test_header(self):
        info = xex.parse(make_xex())
        self.assertEqual(info.title_id, TITLE_ID)
        self.assertEqual(info.title_id_hex, "41560817")
        self.assertEqual(info.entry_point, 0x82123450)
        self.assertEqual(info.image_base, 0x82000000)
        self.assertEqual(info.media_id, 0xDEADBEEF)
        self.assertEqual(info.original_pe_name, "game.pe")
        self.assertEqual(info.import_libraries, ["xboxkrnl.exe", "xam.xex"])
        self.assertEqual(info.version_string(), "2.0.48.0")

    def test_not_xex(self):
        with self.assertRaises(xex.XexError):
            xex.parse(b"MZ" + b"\0" * 100)


class XdvdfsTest(unittest.TestCase):
    def _check(self, partition):
        files = {"default.xex": make_xex(), "readme.txt": b"x" * 5000}
        image = xdvdfs.Xdvdfs(io.BytesIO(make_iso(files, partition)))
        self.assertEqual(image.partition, partition)
        paths = {str(e.path): e for e in image.entries()}
        self.assertEqual(set(paths), {"default.xex", "readme.txt", "media", "media/intro.bin"})
        self.assertTrue(paths["media"].is_dir)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(image.extract(Path(tmp)), 3)
            self.assertEqual((Path(tmp) / "readme.txt").read_bytes(), files["readme.txt"])
            self.assertEqual((Path(tmp) / "media" / "intro.bin").read_bytes(), b"hello from media")

    def test_plain_image(self):
        self._check(0)

    def test_xgd3_partition(self):
        self._check(0x2080000)

    def test_rejects_other_files(self):
        with self.assertRaises(xdvdfs.XdvdfsError):
            xdvdfs.Xdvdfs(io.BytesIO(b"\0" * 0x20000))


if __name__ == "__main__":
    unittest.main()
