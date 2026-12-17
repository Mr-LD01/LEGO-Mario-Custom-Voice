"""Offline tests using synthetic PCM, a tiny ZIP and a simulated phone."""
import struct
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch

import phone
import voice


class Clips(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.audio = self.root / "test.wav"

    def wav(self, raw, width=1, rate=16000):
        with wave.open(str(self.audio), "wb") as f:
            f.setparams((1, width, rate, 0, "NONE", "PCM"))
            f.writeframes(raw)

    def test_signed_conversion_and_silence(self):
        self.wav(struct.pack("<hhh", -32768, 0, 32767), 2)
        self.assertEqual(voice.read_clip(self.audio, 4), bytes([0, 128, 255, 128]))

    def test_rejected_inputs(self):
        for raw, rate in [(b"", 16000), (b"long", 16000), (b"a", 44100)]:
            self.wav(raw, rate=rate)
            with self.assertRaises(ValueError):
                voice.read_clip(self.audio, 3)

    def test_archive(self):
        stock, custom = self.root / "in.zip", self.root / "out.zip"
        with zipfile.ZipFile(stock, "w") as z:
            z.writestr("pack", b"0123456789")
            z.writestr("other", b"unchanged")
        with zipfile.ZipFile(stock) as z:
            central = z.start_dir
        self.wav(b"AB")
        with patch.multiple(voice, STOCK_SHA=voice.sha256(stock), ENTRY="pack",
                            PACK_START=34, PACK_SIZE=10, CRC_FIELDS=(14, central + 16),
                            SLOTS={"006": (1, 3), "007": (7, 2)}):
            voice.build(stock, custom, {"006": self.audio})
            with zipfile.ZipFile(custom) as z:
                self.assertEqual(z.read("pack"), b"0AB\x80456789")
                self.assertEqual(z.read("other"), b"unchanged")
            with self.assertRaises(FileExistsError):
                voice.build(stock, custom, {"007": self.audio})
            with custom.open("r+b") as f:
                f.seek(34)
                f.write(b"x")
            with self.assertRaises(ValueError):
                voice.verify_pair(stock, custom)
        with self.assertRaises(ValueError):
            voice.check_stock(stock)


class Transfer(unittest.TestCase):
    def setUp(self):
        self.files = {phone.REMOTE: phone.STOCK_SHA}
        self.custom = "a" * 64
        self.bad_copy = False

    def usb(self, *a):
        if a == ("shell", "dumpsys", "package", phone.PACKAGE):
            return "  versionCode=33261 minSdk=25"
        if a == ("shell", "ls", "-1", phone.DIRECTORY):
            return phone.NAME
        if a[:2] == ("shell", "sha256sum"):
            return self.files[a[2]] + "  " + a[2]
        if a[0] == "push":
            self.assertNotEqual(a[2], phone.REMOTE)
            digest = self.custom if a[1] == str(phone.CUSTOM) else phone.STOCK_SHA
            self.files[a[2]] = "0" * 64 if self.bad_copy else digest
        elif a[:3] == ("shell", "mv", "-f"):
            self.files[a[4]] = self.files.pop(a[3])
        elif a[:3] == ("shell", "rm", "-f"):
            self.assertNotEqual(a[3], phone.REMOTE)
            self.files.pop(a[3], None)
        elif a != ("shell", "am", "force-stop", phone.PACKAGE):
            self.fail(a)

    def test_install_and_return(self):
        with patch.object(phone, "adb", self.usb):
            phone.replace(phone.inspect_phone(), self.custom, False, True)
            self.assertEqual(self.files, {phone.REMOTE: self.custom})
            phone.replace(phone.inspect_phone(), self.custom, True, True)
            self.assertEqual(self.files, {phone.REMOTE: phone.STOCK_SHA})

    def test_dry_run_and_unknown_file(self):
        with patch.object(phone, "adb") as usb:
            phone.replace(phone.STOCK_SHA, self.custom, False, False)
            with self.assertRaises(ValueError):
                phone.replace("unknown", self.custom, True, True)
            usb.assert_not_called()

    def test_corrupt_transfer(self):
        self.bad_copy = True
        with patch.object(phone, "adb", self.usb), self.assertRaises(ValueError):
            phone.replace(phone.STOCK_SHA, self.custom, False, True)
        self.assertEqual(self.files, {phone.REMOTE: phone.STOCK_SHA})


if __name__ == "__main__":
    unittest.main()
