#!/bin/bash
# Build a Mac menu-bar app for a single HTTPS Handover origin.
set -euo pipefail
cd "$(dirname "$0")/.."
origin=${1:?Supply the Handover HTTPS site address}
work=$(mktemp -d "${TMPDIR:-/tmp}/handover-mac.XXXXXX")
app="$work/Handover.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$work/Handover.iconset" dist/macos
python3 - "$app/Contents/Info.plist" "$origin" <<'PY'
import plistlib,sys
from urllib.parse import urlsplit
url=urlsplit(sys.argv[2])
if (url.scheme != 'https' or not url.hostname or url.username is not None
        or url.path not in ('','/') or url.query or url.fragment or url.port not in (443,None)
        or not all(c in 'abcdefghijklmnopqrstuvwxyz0123456789-.' for c in url.hostname)):
    raise SystemExit("Supply an HTTPS hostname without credentials, path or query.")
info = dict(
    CFBundleExecutable="Handover", CFBundleDisplayName="Handover", CFBundleName="Handover",
    CFBundleIdentifier="app.handover.widget", CFBundlePackageType="APPL",
    CFBundleShortVersionString="1.0.0", CFBundleVersion="1", CFBundleIconFile="Handover.icns",
    CFBundleDevelopmentRegion="en", CFBundleInfoDictionaryVersion="6.0",
    NSHighResolutionCapable=True, NSPrincipalClass="NSApplication",
    LSMinimumSystemVersion="14.0", LSUIElement=True,
    NSLocalNetworkUsageDescription="Handover connects to your private server to open the widget and sync your notes.",
    WKAppBoundDomains=[url.hostname], HandoverHost=url.hostname,
)
with open(sys.argv[1],"wb") as stream:
    plistlib.dump(info, stream)
PY
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        px=$((size*scale))
        file="$work/Handover.iconset/icon_${size}x${size}"
        if [ "$scale" = 2 ]; then file="${file}@2x"; fi
        sips -z "$px" "$px" public/icons/512.png --out "$file.png" >/dev/null
    done
done
iconutil -c icns "$work/Handover.iconset" -o "$app/Contents/Resources/Handover.icns"
cp LICENSE "$app/Contents/Resources/LICENSE"
xcrun swiftc -swift-version 5 -target "$(uname -m)-apple-macosx14.0" -O \
  -module-cache-path "${TMPDIR:-/tmp}/handover-swift-cache" \
  -module-name Handover macos/*.swift -o "$app/Contents/MacOS/Handover"
codesign --force --options runtime --sign - --timestamp=none "$app"
codesign --verify --strict "$app"
ditto "$app" dist/macos/Handover.app
codesign --verify --strict dist/macos/Handover.app
echo "Built dist/macos/Handover.app"
