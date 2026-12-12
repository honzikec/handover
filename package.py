"""Create shareable source archives from explicit paths, even outside a Git checkout."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent

# Keep private builds, device settings, credentials and recordings out of both
# archives, even if they are placed inside a source directory by mistake.
LAUNCHER = """
README.md manifest.json launcher.mjs worker.js options.css options.html options.js
icons/16.png icons/32.png icons/48.png icons/128.png
""".split()

WEB = """
app.js index.html manifest.webmanifest store.js style.css sw.js
icons/180.png icons/192.png icons/512.png icons/break.svg icons/flight.svg icons/mark.svg icons/ui.svg
fonts/dm-sans-LICENSE.txt fonts/dm-sans-latin-ext.woff2 fonts/dm-sans-latin.woff2
fonts/newsreader-LICENSE.txt fonts/newsreader-latin.woff2
""".split()

SOURCE = """
.gitignore .dockerignore LICENSE README.md Dockerfile compose.yaml compose.voice.yaml docs/server.md
Handover.command Handover.cmd launch.py package.py server.py
macos/README.md macos/build.sh macos/main.swift macos/GlobalShortcut.swift
macos/Transfers.swift macos/Web.swift
windows/README.md windows/App.config windows/Handover.csproj windows/Handover.ico
windows/Program.cs windows/Settings.cs windows/Shortcuts.cs windows/Welcome.cs
windows/Widget.cs windows/app.manifest windows/build.py windows/installer.nsi
ios/README.md ios/shortcuts.py ios/build.sh ios/setup/index.html ios/setup/guide.css ios/setup/guide.js
voice/prepare.sh voice/.dockerignore voice/Dockerfile voice/CMakeLists.txt voice/transcribe.cpp voice/worker.py
tests/app.cjs tests/browser.cjs tests/extension.test.mjs tests/store.cjs
tests/test_launch.py tests/test_server.py tests/test_voice.py tests/test_shortcuts.py tests/test_package.py
""".split()


def archive(files):
    # Fixed paths, timestamps and permissions avoid including host metadata.
    result = BytesIO()
    with ZipFile(result, "w") as bundle:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (0o100755 if name.endswith((".sh", ".command")) else 0o100644) << 16
            bundle.writestr(entry, data, compress_type=ZIP_DEFLATED)
    return result.getvalue()


def build(root):
    root = root.resolve()

    def read(name):
        path = root / name
        if path.resolve(strict=True) != path:
            raise ValueError(f"Refusing a linked source file: {name}")
        return path.read_bytes()

    extension = {name: read("extension/" + name) for name in LAUNCHER}
    files = {name: read(name) for name in SOURCE}
    files.update({"public/" + name: read("public/" + name) for name in WEB})
    files.update({"extension/" + name: data for name, data in extension.items()})
    launcher = "public/handover-launcher.zip"
    files[launcher] = archive({**extension, "LICENSE": files["LICENSE"]})
    (root / "dist").mkdir(exist_ok=True)
    for name, data in ((launcher, files[launcher]), ("dist/Handover.zip", archive(files))):
        target = root / name
        if target.resolve() != target:
            raise ValueError(f"Refusing a linked output: {name}")
        target.write_bytes(data)
        print(name)


if __name__ == "__main__":
    build(ROOT)
