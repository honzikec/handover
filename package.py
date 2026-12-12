"""Refresh the launcher's download and make a portable Handover distribution."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).parent.resolve()


def files(directory):
    return [p for p in sorted(directory.rglob("*")) if p.is_file() and not p.name.startswith(".")]


def pack(path, items, root):
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for item in items:
            archive.write(item, item.relative_to(root))
    print(path.relative_to(ROOT))


if __name__ == "__main__":
    pack(ROOT / "public/handover-launcher.zip", files(ROOT / "extension"), ROOT / "extension")
    distribution = [ROOT / f for f in (
        "server.py", "Dockerfile", ".dockerignore", "compose.yaml", "docs/server.md",
        "README.md", "Handover.command", "Handover.cmd", "launch.py",
        "package.py", ".gitignore",
    )]
    (ROOT / "dist").mkdir(exist_ok=True)
    distribution += files(ROOT / "public") + files(ROOT / "extension")
    distribution += [p for p in (ROOT / "macos").iterdir()
                     if p.is_file() and p.suffix in {".swift", ".sh", ".md"}]
    distribution += [p for p in (ROOT / "windows").iterdir()
                     if p.is_file() and p.suffix in {".cs", ".csproj", ".config", ".manifest", ".ico", ".nsi", ".py", ".md"}]
    distribution += [p for p in files(ROOT / "tests") if p.suffix in {".cjs", ".py", ".mjs"}]
    pack(ROOT / "dist/Handover.zip", distribution, ROOT)
