#!/bin/sh
# Apple validates the credential-free workflows as part of Shortcuts signing.
set -eu
cd "$(dirname "$0")/.."
work=$(mktemp -d "${TMPDIR:-/tmp}/handover-ios.XXXXXX")
mkdir -p dist/iphone
python3 -B ios/shortcuts.py --output "$work/unsigned"
for name in "Handover Sync.shortcut" "Handover Voice.shortcut"; do
    plutil -lint "$work/unsigned/$name"
    shortcuts sign --mode anyone --input "$work/unsigned/$name" --output "$work/$name"
    test -s "$work/$name"
done
cp ios/setup/index.html ios/setup/guide.css ios/setup/guide.js "$work/"*.shortcut dist/iphone/
chmod 644 dist/iphone/"Handover Voice.shortcut" dist/iphone/"Handover Sync.shortcut"
echo "The setup page and both signed shortcuts are in dist/iphone/"
