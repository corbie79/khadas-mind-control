from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from mind_control import firmware as fw


BOARD = fw.Board("Khadas", "Mind", "Mind-K1014-PCB", "1.1", "12/14/2023", "1.2")
RELEASE = fw.Release("ec", "1.03", "mind-ec-v1.03-261001.zip")


def archive(extra=None):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as package:
        package.writestr("package/EFI/BOOT/BOOTX64.EFI", b"test loader")
        package.writestr("package/fe.nsh", b"test script")
        package.writestr("package/update.bin", b"test payload")
        if extra:
            package.writestr(extra, b"bad")
    return buffer.getvalue()


class FirmwareTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.drive = fw.Drive("/dev/example", Path(folder.name), "1234-0000")

    @patch.object(fw, "fetch")
    def test_official_model_and_component(self, fetch):
        fetch.return_value = b'''<a href="mind-ec-v1.02-250928.zip">EC</a>
            <a href="mind-bios-v1.9-260101.zip">BIOS</a>
            <a href="mind-bios-v1.10-260201.zip">BIOS</a>
            <a href="mind-2-bios-v2.3-260201.zip">Other device</a>'''
        with self.assertRaises(ValueError):
            fw.latest(replace(BOARD, name="different"), "bios")
        fetch.assert_not_called()
        self.assertEqual(fw.latest(BOARD, "bios").number, "1.10")
        menu = fw.UpdateMenu(BOARD, "ec")
        with patch.object(fw, "usb_target") as target:
            menu.check()
            target.assert_not_called()
        self.assertEqual(menu.release.number, "1.02")
        self.assertIn("없습니다", menu.message)

    @patch.object(fw.subprocess, "run")
    def test_ignore_system_disk_and_unmounted_usb(self, run):
        part = dict(fstype="vfat", fsver="FAT32", size=8_000_000_000, ro=False,
                    uuid="test", path="/dev/example", mountpoint="/media/usb")
        drives = [dict(type="disk", tran="nvme", ro=False, children=[part]),
                  dict(type="disk", tran="usb", ro=False, children=[dict(part, mountpoint=None)])]
        run.return_value.stdout = json.dumps({"blockdevices": drives})
        with self.assertRaises(ValueError):
            fw.usb_target()

    @patch.object(fw, "detect", return_value=BOARD)
    @patch.object(fw, "fetch", return_value=archive())
    def test_copy_and_recheck(self, fetch, detect):
        with patch.object(fw, "usb_target", return_value=self.drive):
            fw.prepare(RELEASE, self.drive)
            self.assertEqual((self.drive.mount / "EFI/BOOT/BOOTX64.EFI").read_bytes(), b"test loader")
            self.assertEqual((self.drive.mount / "fe.nsh").read_bytes(), b"test script")
            (self.drive.mount / "fe.nsh").write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                fw.prepare(RELEASE, self.drive)
            self.assertEqual((self.drive.mount / "fe.nsh").read_bytes(), b"existing")
        with patch.object(fw, "usb_target", return_value=replace(self.drive, uuid="different")):
            with self.assertRaisesRegex(ValueError, "대상"):
                fw.prepare(RELEASE, self.drive)
        with self.assertRaisesRegex(ValueError, "새로운"):
            fw.prepare(replace(RELEASE, number="1.02"), self.drive)

    def test_unsafe_archives(self):
        for entry in ("../outside", "package/../outside", "/absolute", "package/..\\outside"):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                fw.unpack(archive(entry))
        stream = BytesIO()
        with ZipFile(stream, "w") as package:
            package.writestr("unrelated.efi", b"test")
        with self.assertRaises(ValueError):
            fw.unpack(stream.getvalue())
