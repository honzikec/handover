#!/bin/sh
# Run once on the Docker build host. The runtime has no Internet access.
set -eu
cd "$(dirname "$0")"
mkdir -p assets
fetch() {
    if [ ! -s "$1" ]; then
        curl --fail --show-error --silent --location --retry 3 --proto '=https' --proto-redir '=https' "$2" -o "$1.part"
        mv "$1.part" "$1"
    fi
}
fetch assets/whisper.tar.gz https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.8.4
fetch assets/base.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/0b364b566045a405be7225ee1e415a073e04da77/ggml-base-q5_1.bin
# Both SHA-256 digests are verified in the Dockerfile before use.
