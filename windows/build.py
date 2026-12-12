"""Publish the x64 desktop client and package it in a per-user Windows installer."""

from argparse import ArgumentParser
import hashlib
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent


def server_address(value):
    """The installer may include a default site, never a user's credentials."""
    if not value:
        return ""
    parsed = urlsplit(value)
    local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
    if (not parsed.hostname or parsed.username is not None or parsed.path not in ("", "/")
            or any(c in value for c in "?#\\") or any(c.isspace() for c in value)
            or parsed.port == 0 or parsed.scheme != "https" and not (local and parsed.scheme == "http")):
        raise ValueError("Expected an HTTPS origin or an HTTP loopback address without credentials.")
    return parsed.scheme + "://" + parsed.netloc + "/"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--server", default="", type=server_address, help="Optional server address")
    parser.add_argument("--output", type=Path, default=HERE.parent / "dist/Handover-Setup.exe")
    parser.add_argument("--source", help="Optional local NuGet feed")
    parser.add_argument("--makensis", default="makensis")
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(exist_ok=True, parents=True)
    payload = HERE / "bin/publish"
    project = HERE / "Handover.csproj"
    feed = ["--source", args.source] if args.source else []
    subprocess.run(["dotnet", "restore", str(project), *feed], check=True)
    subprocess.run(["dotnet", "publish", str(project), "--no-restore", "-c", "Release",
                    "-o", str(payload)], check=True)
    (payload / "server.txt").write_text(args.server + "\n", encoding="utf-8")
    if not (payload / "WebView2-LICENSE.txt").is_file():
        raise SystemExit("Missing WebView2 license")
    # NSIS accepts slash-prefixed options on Windows and dashes on Unix.
    prefix = "/" if os.name == "nt" else "-"
    subprocess.run([args.makensis, prefix + "WX", prefix + "DPAYLOAD=" + str(payload),
                    prefix + "DOUTPUT=" + str(output), str(HERE / "installer.nsi")], check=True)
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output)


if __name__ == "__main__":
    main()
