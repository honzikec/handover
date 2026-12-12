# Handover Voice for iPhone

**Handover Voice** records until you tap to stop. It names each file with the start time and UTC offset and saves it to a dedicated local folder. **Handover Sync** checks your home Wi-Fi name before opening the queue and again before each upload. A personal automation runs Sync when you return home.

Choose the timing once when you install Voice.

- **Now** (default) runs Sync after saving. At home, Voice stays active until Sync finishes processing the queue. Away from home, Sync exits without uploading.
- **Later** ends Voice after the local save. Even at home, recordings wait until you rejoin your Wi-Fi network or run Sync manually. Set up the Wi-Fi automation below for automatic uploads.

Neither shortcut sends notifications. iOS may still show its own running indicator, permission prompts or errors. For the shortest time on screen, choose **Later**.

The server uses a multilingual [Whisper model](https://huggingface.co/ggerganov/whisper.cpp) and [whisper.cpp](https://github.com/ggml-org/whisper.cpp) on CPU. It chooses English or Czech for each recording and keeps the original language, with English preferred for close scores. A transcript appears on connected computers as an **iPhone Voice** note. Small transcription errors are possible, especially for names and short clips.

Already have a working voice server? [Go straight to the phone steps](#set-up-the-phone).

## Enable voice on the server

First [set up text sync](../docs/server.md) and check that your iPhone can open your private HTTPS site without certificate warnings. The following steps assume a Mac for signing and a Linux Docker host for transcription. Start in the repository root on both machines. Keep keys, audio and configured shortcuts private.

### 1. Build on a Mac

You need Python 3.9+, the macOS Shortcuts app with `shortcuts sign`, `plutil` and internet access for [Apple's signature validation](https://support.apple.com/guide/shortcuts-mac/apd455c82f02/mac). The command submits empty templates to Apple. The server address and credentials are filled in on the phone.

```sh
./ios/build.sh
```

Copy all five files from `dist/iphone/` to `ios/setup/` on the server. These include two signed shortcuts, the HTML guide, CSS and JavaScript. For example, replace the SSH destination and path below with your own.

```sh
scp dist/iphone/* user@server.example:/path/to/handover/ios/setup/
```

### 2. Configure the Linux host

The speech worker runs on CPU. Allow two CPU cores and room for a 900 MiB container alongside the web server and operating system. Building requires curl, Docker Compose v2+, OpenSSL, sha256sum and access to Debian, Docker Hub, GitHub and Hugging Face. Build on the target machine because the engine uses native CPU instructions. The running speech container has no published ports, internet route, notebook mount or sync key.

Create a separate upload key once. This example assumes a basic installation with an existing `.env` and no other Compose overlays. If you already set `COMPOSE_FILE` or use a custom site override, see below before running the commands.

```sh
(
  set -euC
  test -s .env
  if grep -Eq '^(COMPOSE_FILE|HANDOVER_VOICE_KEY_SHA256)=' .env; then
    echo "Existing configuration found. Check .env before changing it."
    exit 1
  fi
  umask 077
  openssl rand -hex 16 > "$HOME/.handover-voice-key"
  digest=$(tr -d '\n' < "$HOME/.handover-voice-key" | sha256sum | cut -d' ' -f1)
  printf '\nHANDOVER_VOICE_KEY_SHA256=%s\nCOMPOSE_FILE=compose.yaml:compose.voice.yaml\n' "$digest" >> .env
)
```

The raw key is the 32-character value in `~/.handover-voice-key`. Transfer it privately to your phone, for example through your password manager. The 64-character digest in `.env` only verifies uploads. Your existing desktop sync key is separate and grants full notebook access.

For a custom installation, preserve existing settings. Set the digest as above and use one [Compose file list](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) in `.env` for every update. For example, `COMPOSE_FILE=compose.yaml:compose.override.yaml:compose.voice.yaml` includes the site override. Check that the host shell does not override this value. To rotate the voice key later, generate a fresh key, replace the digest and recreate the web container. Update the key in Handover Sync on each phone.

### 3. Build and verify

Make the setup files readable by the web container. Keep both keys out of `ios/setup/`. The preparation script downloads the engine and model. The Dockerfile checks their SHA-256 digests.

```sh
chmod 755 ios/setup
chmod 644 ios/setup/*.shortcut ios/setup/index.html ios/setup/guide.css ios/setup/guide.js
./voice/prepare.sh
docker compose config --services
docker compose up -d --build
docker compose exec -T handover python -c 'import urllib.request; print(urllib.request.urlopen("http://speech:8090/health",timeout=5).read())'
```

The service list should include both `handover` and `speech`, and the health check should report `"ok": true`. Allow uploads up to 12 MiB and responses that take up to 100 seconds through your private proxy. The worker decodes audio on a temporary memory-backed filesystem. The transcript uses the same SQLite database as your text notes.

## Set up the phone

1. While on home Wi-Fi, open your Handover site in iPhone Safari at `/iphone/`. Create a dedicated **Handover** folder in **Files → Browse → On My iPhone**. When upgrading, keep the same folder and its contents.
2. Install **Handover Sync** first. Enter the exact home Wi-Fi name, the raw voice key without spaces or a newline, the local folder, then the HTTPS URL shown by the page. The URL must look like `https://handover.example/api/voice` with no custom port or trailing slash. Only use the URL of your own server. Choose the folder itself in Files. Keep the shortcut name unchanged.
3. Install **Handover Voice**. Choose the same folder. Enter **Now** or **Later** for sync timing. You can change that word in Voice’s Text action at any time. Confirm that Run Shortcut points to **Handover Sync**. If an import question is skipped, check the text and file actions in the shortcut editor.
4. Record a short note at home with the phone unlocked. If you chose **Later**, run **Handover Sync** manually. Allow microphone and Files access, network name access, and connections to the local server. Confirm the note appears on another device. iOS may also ask permission to move the uploaded file into **Sent**. Inspect the requested folder and permissions before allowing automation.
5. In Shortcuts, [add a Wi-Fi automation](https://support.apple.com/guide/shortcuts/setting-triggers-apde31e9638b/ios) for joining your home network. Choose **Handover Sync** and allow it to run automatically. On supported versions, check [Allow Running When Locked](https://support.apple.com/guide/shortcuts/add-automations-apdfbdbd7123/ios). iOS can delay or interrupt a run.
6. In **Settings → Accessibility → Touch → Back Tap**, assign [Triple Tap](https://support.apple.com/guide/shortcuts/run-shortcuts-tapping-iphone-apd897693606/ios) to **Handover Voice**. Alternatively, add the shortcut to the Home Screen.
7. Test the queue by turning off Wi-Fi and recording a second short note. Check that the file exists under **On My iPhone**, then reconnect to home Wi-Fi. Look for one new note on the desktop. If prompted, unlock the phone and finish granting permissions.

## Recovery and privacy

Keep clips under two minutes and 12 MiB. The server rejects long recordings instead of saving a partial transcript. Unconfirmed recordings stay in the top level of **Handover** for the next run. Run **Handover Sync** manually at home to retry. If the same clip remains there while others move to **Sent**, listen to it and move it to a separate local folder if it is silent or damaged. Keep the original name if you trim a failed upload for retry.

To upgrade from the versions that tried to move files to Trash or showed a warning for each unconfirmed clip, replace **Handover Sync** first, then **Handover Voice**. Choose **Replace** and reuse your current folder. Check that the Wi-Fi automation points to Sync and Back Tap points to Voice. Run Sync on home Wi-Fi while unlocked, then check the transcripts on your computer.

Each successful upload returns exactly `saved` after SQLite commits. Sync collects confirmed files during the upload loop. Only after the loop finishes does it move them into the local **Sent** subfolder. A file permission or move failure therefore cannot block uploads later in the batch. Network interruptions can still stop the shortcut. Retry with the original files unchanged.

A retry of the same bytes and start time uses the same ID, even after a lost response or a restart. Retrying a recording whose note you deliberately deleted won't restore that note. Sync skips subfolders and never deletes recordings or overwrites Sent files. Audio stays on the phone until you clear it in Files. Your device's backup settings still apply.

Keep the configured Sync shortcut private. Its key is stored as text and may sync with your Shortcuts library. It can submit recordings but cannot read or delete notebook entries. The signed templates contain no keys, server address, Wi-Fi name or folder selection. The network-name check is a convenience. Keep the server LAN-only with trusted HTTPS, and use only a dedicated upload key.

For development, run `python3 -B -m unittest discover -s tests -v`. The tests use temporary databases, a mock transcription worker and generated shortcut property lists. Also test microphone access, the folder picker, home network detection, moving files into Sent and a locked-phone automation on the actual device.
