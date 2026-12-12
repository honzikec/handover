import hashlib
import http.client
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from server import MAX_RECORDING, MAX_TRANSCRIPT_RESPONSE, create_server


LOCAL = ("127.0.0.1", 0)
SYNC = "test-sync-not-for-deployments"
UPLOAD = "test-upload-not-for-deployments"
DIGEST = hashlib.sha256(UPLOAD.encode()).hexdigest()
NAME = "Handover-20261212-184510-312-+0100.m4a"
AUDIO = b"\x00\x00\x00\x18ftypM4A test fixture"
TEXT = "Zítra dokončit změny 🗒"


@contextmanager
def serving(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, args=(.02,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


class Transcriber(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.calls.append((self.path, self.headers, body))
        self.server.started.set()
        self.server.ready.wait(timeout=5)
        status, response = self.server.reply
        self.send_response(status)
        if status == 307:
            self.send_header("Location", "/unexpected")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, *args):
        pass


class VoiceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "notes.sqlite"
        self.public = Path(temp.name) / "public"
        self.upstream = ThreadingHTTPServer(LOCAL, Transcriber)
        self.upstream.calls = []
        self.upstream.reply = (200, json.dumps({"text": "  " + TEXT + "\n"}).encode())
        self.upstream.started = threading.Event()
        self.upstream.ready = threading.Event()
        self.upstream.ready.set()
        handle = serving(self.upstream)
        self.url = f"http://127.0.0.1:{handle.__enter__()}/internal/transcribe?language=cs"
        self.addCleanup(handle.__exit__, None, None, None)

    @contextmanager
    def running(self, key=SYNC, digest=DIGEST, url=None):
        env = {"HANDOVER_VOICE_KEY_SHA256": digest, "HANDOVER_VOICE_URL": self.url if url is None else url}
        with patch.dict(os.environ, env):
            server = create_server(LOCAL, key, self.path, self.public)
        with serving(server) as self.port:
            yield

    def request(self, path, body=None, headers=None, status=200):
        with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=8)) as client:
            client.request("GET" if body is None else "POST", path, body, headers or {})
            with client.getresponse() as response:
                body = response.read()
                self.assertEqual(response.status, status, body[:128])
                return response.headers, body

    def voice(self, audio=AUDIO, name=NAME, mime="audio/mp4", key=UPLOAD, status=200, **extra):
        headers = {"Content-Type": mime, **extra}
        if key:
            headers["Authorization"] = "Bearer " + key
        if name:
            headers["X-Handover-Recording"] = name
        response, body = self.request("/api/voice", audio, headers, status)
        self.assertEqual(response["Cache-Control"], "no-store")
        if status == 200:
            self.assertEqual((response["Content-Type"], body), ("text/plain", b"saved"))
        else:
            self.assertNotIn(TEXT.encode(), body)
            self.assertNotIn(b"saved", body)

    def sync(self, changes=(), key=SYNC, status=200):
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
        request = json.dumps({"changes": changes, "cursor": 0}).encode()
        return json.loads(self.request("/api/sync", request, headers, status)[1])

    def test_requires_sync_and_separate_voice_configuration(self):
        for options in ({"key": ""}, {"digest": ""}, {"url": ""}):
            with self.running(**options):
                self.voice(status=503)
        for options in ({"digest": "xyz"}, {"digest": hashlib.sha256(SYNC.encode()).hexdigest()},
                        {"url": "file:///test"}, {"url": "https://user@example.com/voice"}):
            with self.assertRaises(ValueError), self.running(**options):
                pass
        with self.running(digest=DIGEST.upper()):
            for key in ("", SYNC, DIGEST, "wrong"):
                self.voice(key=key, status=401)
            self.sync(key=UPLOAD, status=401)
            self.assertEqual(self.sync()["changes"], [])
        self.assertFalse(self.upstream.calls)

    def test_saved_note_and_retries_including_after_deletion(self):
        with self.running():
            self.voice(mime="audio/x-m4a; codecs=mp4a.40.2")
            page = self.sync()
            note, = page["changes"]
            stamp = datetime(2026, 12, 12, 17, 45, 10, tzinfo=timezone.utc)
            self.assertEqual(note, {
                "id": str(uuid.UUID(note["id"])), "createdAt": int(stamp.timestamp()) * 1000 + 312,
                "device": "iPhone Voice", "text": TEXT, "deleted": False,
            })
        with self.running():
            self.voice(name="20261212-124510-312--0500", mime="application/octet-stream")
            self.assertEqual(self.sync(), page)
            removed = self.sync([dict(note, deleted=True, text="")])
            self.voice()
            self.assertEqual(self.sync(), removed)
            self.assertEqual(removed["changes"], [dict(note, deleted=True, text="")])
        (target, headers, audio), = self.upstream.calls
        self.assertEqual((target, audio), ("/internal/transcribe?language=cs", AUDIO))
        self.assertEqual(headers["Content-Type"], "application/octet-stream")
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("X-Handover-Recording", headers)

    def test_replay_and_bad_recording_allow_next_upload(self):
        # A previous run saved the first clip but failed to move the file.
        with self.running():
            good = self.upstream.reply
            self.voice()
            first = self.sync()
            self.voice()
            self.assertEqual(len(self.upstream.calls), 1)
            self.upstream.reply = (422, b'{}')
            self.voice(audio=b'bad clip', name='Handover-20261212-184610-312-+0100.m4a', status=502)
            self.upstream.reply = good
            self.voice(audio=b'next clip', name='Handover-20261212-184710-312-+0100.m4a')
            self.assertEqual(len(self.sync()["changes"]), 2)
            # A Mac which already has the first note should receive just the new one.
            request = json.dumps({"changes": [], "cursor": first["cursor"]}).encode()
            headers = {"Authorization": "Bearer " + SYNC, "Content-Type": "application/json"}
            body = self.request("/api/sync", request, headers)[1]
            new, = json.loads(body)["changes"]
            original, = first["changes"]
            self.assertNotEqual(new["id"], original["id"])
            self.assertEqual(new["createdAt"], original["createdAt"] + 120000)

    def test_unique_audio_and_instant_and_conflict(self):
        with self.running():
            self.voice()
            self.voice(audio=b"second", name="20261212-184510-312-+0100.WAV", mime="audio/x-wav")
            self.voice(name="Handover-20261212-184510-313-+0100.caf", mime="audio/x-caf")
            notes = self.sync()["changes"]
            self.assertEqual(len({n["id"] for n in notes}), 3)
            self.sync([dict(notes[0], device="Mac", deleted=True, text="")])
            self.voice(status=409)
            self.assertEqual(len(self.upstream.calls), 3)

    def test_rejects_bad_input_without_contacting_transcriber(self):
        with self.running():
            for name in (None, "recording.m4a", "../" + NAME, NAME + ".m4a",
                         "20260229-184510-312-+0100", "20261212-184510-312-+2460",
                         "20261212-184510-312", "20261212-184510-31-+0100"):
                self.voice(name=name, status=400)
            self.voice(audio=b"", status=400)
            self.voice(mime="multipart/form-data", status=415)
            self.voice(status=413, **{"Content-Length": str(MAX_RECORDING + 1)})
            self.voice(status=415, **{"Content-Encoding": "gzip"})
            self.assertFalse(self.upstream.calls)
            self.assertEqual(self.sync()["changes"], [])

    def test_rejects_invalid_transcripts_and_redirects(self):
        failures = [
            (503, TEXT.encode()), (307, b""), (200, b"not-json"), (200, b'{"text":null}'),
            (200, b'{"text":"  "}'), (200, b'{"text":"\\udc00"}'), (200, b"{}"),
            (200, json.dumps({"text": "x" * 8001}).encode()),
            (200, json.dumps({"text": "okay", "extra": "x" * MAX_TRANSCRIPT_RESPONSE}).encode()),
        ]
        with self.running():
            for reply in failures:
                self.upstream.reply = reply
                self.voice(status=502)
            self.assertEqual(len(self.upstream.calls), len(failures))
            self.assertEqual(self.sync()["changes"], [])

    def test_busy_does_not_block_normal_sync(self):
        with self.running(), ThreadPoolExecutor(max_workers=1) as pool:
            self.upstream.ready.clear()
            job = pool.submit(self.voice)
            try:
                self.assertTrue(self.upstream.started.wait(timeout=3))
                self.voice(audio=b"concurrent", status=429)
                self.assertEqual(self.sync()["changes"], [])
            finally:
                self.upstream.ready.set()
            job.result(timeout=3)
            self.voice()
            self.assertEqual(len(self.upstream.calls), 1)

    def test_database_failure_never_reports_success(self):
        with self.running():
            with closing(sqlite3.connect(self.path)) as db:
                db.execute("CREATE TRIGGER reject BEFORE INSERT ON snapshots "
                           "BEGIN SELECT RAISE(FAIL, 'test only'); END")
                self.voice(status=503)
                self.assertEqual(self.sync()["changes"], [])
                db.execute("DROP TRIGGER reject")
            self.voice()
            self.assertEqual(len(self.sync()["changes"]), 1)

    def test_only_named_shortcuts_downloadable(self):
        with self.running():
            self.request("/iphone/", status=404)
            for folder, name in (("iphone", "Handover Voice.shortcut"), ("iphone", "Handover Sync.shortcut"),
                                 ("windows", "Handover-Setup.exe")):
                directory = self.public / folder
                directory.mkdir(exist_ok=True, parents=True)
                (directory / name).write_bytes(b"download")
                headers, body = self.request("/" + folder + "/" + quote(name))
                self.assertEqual(headers["Content-Type"], "application/octet-stream")
                self.assertEqual(headers["Content-Disposition"], f'attachment; filename="{name}"')
                self.assertEqual(body, b"download")
            (self.public / "iphone/index.html").write_bytes(b"guide")
            (self.public / "iphone/Other.shortcut").write_bytes(b"unlisted")
            self.request("/iphone/Other.shortcut", status=404)
            self.assertEqual(self.request("/iphone/")[1], b"guide")


if __name__ == "__main__":
    unittest.main()
