"""Real FAT identity parsing of a synthetic sparse file, never a formatter."""
import os
import runpy
import struct
import tempfile
import unittest
from pathlib import Path

from sd_install import BASE


class ImageBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cloudstick-sd-image-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"synthetic.img"
        self.core = runpy.run_path(str(BASE/"payload/opt/cloudstick-storage/storage_core.py"))
        boot = bytearray(512)
        boot[0] = 0xeb
        boot[13] = 1
        boot[16] = 2
        boot[66] = 0x29
        boot[71:82] = b"CLOUDSTICK  "
        boot[82:90] = b"FAT32   "
        boot[510:512] = b"\x55\xaa"
        struct.pack_into("<H", boot, 11, 512)
        struct.pack_into("<H", boot, 14, 32)
        struct.pack_into("<I", boot, 32, 131072)
        struct.pack_into("<I", boot, 36, 1024)
        struct.pack_into("<I", boot, 67, 0x12345678)
        with self.path.open("xb") as f:
            f.write(boot)
            # Sparse synthetic parser input only; no real image allocation.
            f.truncate(64 * 1024**2)

    def test_existing_identity_parser_reads_real_fixture(self):
        self.assertEqual(self.core["fat_identity"](self.path),
                         {"label": "CLOUDSTICK", "serial": "12345678", "sector_bytes": 512,
                          "sectors_per_cluster": 1})

    def test_hardlink_image_boundary_rejected(self):
        os.link(self.path, self.path.with_suffix(".alias"))
        with self.assertRaises(RuntimeError):
            self.core["fat_identity"](self.path)

    def test_non_fat_or_partition_style_boot_sector_rejected(self):
        with self.path.open("r+b") as f:
            f.seek(28)
            f.write(struct.pack("<I", 2048))
        with self.assertRaises(RuntimeError):
            self.core["fat_identity"](self.path)


if __name__ == "__main__":
    unittest.main()
