import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import package


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        sources = (package.SOURCE + ["public/" + p for p in package.WEB]
                   + ["extension/" + p for p in package.LAUNCHER])
        for name in sources:
            self.assertTrue((package.ROOT / name).is_file(), name)
            self.write(name, b"example source")

    def write(self, name, data):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file

    def test_only_intended_files_are_shared(self):
        for name in (".env", ".voice-key", "public/windows/Handover-Setup.exe", "public/extra.json",
                     "extension/.local/config", "extension/private.js", "ios/setup/Private.shortcut",
                     "windows/bin/server.txt", "voice/assets/base.bin", "tests/recording.m4a"):
            self.write(name, b"PRIVATE")
        with contextlib.redirect_stdout(io.StringIO()):
            package.build(self.root)
        with ZipFile(self.root / "dist/Handover.zip") as source:
            self.assertTrue(all(b"PRIVATE" not in source.read(k) for k in source.namelist()))
            self.assertTrue(source.getinfo("voice/prepare.sh").external_attr >> 16 & 0o111)
            self.assertEqual(source.read("LICENSE"), (self.root / "LICENSE").read_bytes())
            with ZipFile(io.BytesIO(source.read("public/handover-launcher.zip"))) as launcher:
                self.assertEqual(set(launcher.namelist()), set(package.LAUNCHER) | {"LICENSE"})
                self.assertEqual(launcher.read("LICENSE"), source.read("LICENSE"))

    def test_linked_source_is_rejected(self):
        file = self.root / "extension/options.js"
        file.unlink()
        try:
            file.symlink_to(self.write(".env", b"PRIVATE"))
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            package.build(self.root)

    def test_docker_context_includes_the_same_web_assets(self):
        rules = (package.ROOT / ".dockerignore").read_text().splitlines()
        assets = {"!public/" + name for name in package.WEB}
        assets.add("!public/handover-launcher.zip")
        self.assertIn("*", rules)
        self.assertEqual({line for line in rules if line.startswith("!public/")}, assets)
