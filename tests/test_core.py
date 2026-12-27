import unittest, tempfile, gzip, bz2, lzma, io, subprocess, hashlib
from pathlib import Path
import core as c


class Tests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p = Path(t.name)

    def test_write(self):
        data = bytes(range(256)) * 9000
        for pack in (gzip.compress, bz2.compress, lzma.compress, bytes):
            src = io.BytesIO(pack(data))
            with (self.p / "target").open("w+b") as f:
                c.write(
                    c.stream(src),
                    f,
                    len(data),
                    hashlib.sha256(data).hexdigest(),
                    True,
                    lambda *x: None,
                )
                f.seek(0)
                self.assertEqual(f.read(), data)

    def test_cancel(self):
        def stop(*x):
            raise InterruptedError()

        with (self.p / "disk").open("w+b") as f:
            with self.assertRaises(InterruptedError):
                c.write(io.BytesIO(b"ab"), f, 2, "", True, stop)
            self.assertEqual(f.tell(), 0)

    def test_corrupt(self):
        with (self.p / "disk").open("w+b") as f:
            with self.assertRaises(ValueError):
                c.write(io.BytesIO(b"ab"), f, 2, "wrong", True, lambda *x: None)

    def test_format(self):
        for table in ("GPT", "MBR"):
            for fs in ("FAT32", "NTFS", "exFAT"):
                p = self.p / (table + fs)
                p.mkdir()
                img = c.prepare(
                    p, 100 * c.M, table, fs, "TEST", None, False, lambda: None
                )
                subprocess.run(
                    ["sfdisk", "-V", img], check=True, stdout=subprocess.DEVNULL
                )
                self.assertIn(
                    fs.lower(),
                    subprocess.check_output(["blkid", "-p", p / "part"])
                    .decode()
                    .lower()
                    .replace("vfat", "fat32"),
                )

    def test_windows_layout(self):
        for name in ("efi/boot/bootx64.efi", "sources/boot.wim", "sources/install.esd"):
            p = self.p / "fixture" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"fixture")
        iso = self.p / "test.iso"
        subprocess.run(
            ["genisoimage", "-quiet", "-J", "-R", "-o", iso, self.p / "fixture"],
            check=True,
        )
        with iso.open("rb") as src:
            self.assertTrue(c.inspect(src)[0])
        img = c.prepare(
            self.p, 100 * c.M, "GPT", "FAT32", "TEST", iso, True, lambda: None
        )
        self.assertEqual(
            subprocess.check_output(
                ["mtype", "-i", str(img) + "@@1048576", "::/sources/boot.wim"]
            ),
            b"fixture",
        )

    def test_capacity(self):
        with self.assertRaises(ValueError):
            c.prepare(self.p, 1, "GPT", "NTFS", "TEST", None, False, lambda: None)

    def test_partial_io(self):
        class Bad:
            def write(self, block):
                return 0

            def seek(self, n):
                pass

            def flush(self):
                pass

            def fileno(self):
                return -1

        with self.assertRaises((ValueError, OSError)):
            c.write(io.BytesIO(b"x"), Bad(), 1, "", False, lambda *a: None)

    def test_changed_device(self):
        from unittest.mock import patch

        with patch.object(c, "disks", return_value=[]):
            with self.assertRaisesRegex(ValueError, "Changed"):
                c.protect(object())

    def test_root_and_crypto(self):
        from unittest.mock import patch

        d = c.Disk(
            "drive",
            "x",
            "/dev/sdz",
            "TEST",
            1024,
            "",
            1,
            1,
            (("drive", "", 1024),),
            512,
        )
        for case in [
            {c.U + ".Filesystem": {"MountPoints": [b"/\0"]}},
            {c.U + ".Filesystem": {"MountPoints": [b"/boot/efi\0"]}},
            {c.U + ".Block": {"IdUsage": "raid"}},
            {c.U + ".Block": {"CryptoBackingDevice": "drive"}},
        ]:
            with patch.object(c, "disks", return_value=[d]), patch.object(
                c, "call", return_value=({"drive": case},)
            ):
                with self.assertRaisesRegex(ValueError, "Protected"):
                    c.protect(d)

    def test_source_disk(self):
        from unittest.mock import patch

        d = c.Disk(
            "drive",
            "x",
            "/dev/sdz",
            "TEST",
            1024,
            "",
            1,
            1,
            (("drive", "", 1024),),
            512,
        )
        with (self.p / "in").open("wb") as src:
            case = {c.U + ".Block": {"DeviceNumber": self.p.stat().st_dev}}
            with patch.object(c, "disks", return_value=[d]), patch.object(
                c, "call", return_value=({"drive": case},)
            ):
                with self.assertRaisesRegex(ValueError, "Protected"):
                    c.protect(d, src)

    def test_sha256sums(self):
        p = self.p / "SHA256SUMS"
        p.write_text("F" * 64 + " *test.img\n")
        self.assertEqual(c.checksum(p, "test.img"), "f" * 64)
        with self.assertRaises(ValueError):
            c.checksum(p, "other.img")

    def test_damaged_archive(self):
        f = io.BytesIO(gzip.compress(b"x" * 10000)[:-4])
        with self.assertRaises(EOFError):
            c.digest(c.stream(f), lambda n: None)
