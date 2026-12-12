"""Serve Handover on localhost, optionally with a single private sync store."""

import hashlib
import http.client
import json
import os
import re
import secrets
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import NAMESPACE_URL, UUID, uuid5


ROOT = Path(__file__).resolve().parent
PAGE_SIZE = 50
MAX_REQUEST = 5 * 1024 * 1024
MAX_RECORDING = 12 * 1024 * 1024
MAX_TRANSCRIPT_RESPONSE = 128 * 1024
VOICE_DEVICE = "iPhone Voice"
VOICE_TYPES = {
    "audio/mp4", "audio/x-mp4", "audio/m4a", "audio/x-m4a",
    "audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave",
    "audio/caf", "audio/x-caf", "application/octet-stream",
}
# Match String.trim() in store.js so a pasted note accepted offline can sync.
JS_WHITESPACE = (
    "\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007"
    "\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".webmanifest": "application/manifest+json",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".webp": "image/webp",
    ".txt": "text/plain; charset=utf-8",
    ".zip": "application/zip",
}
DOWNLOADS = {
    "/windows/Handover-Setup.exe",
    "/iphone/Handover Voice.shortcut",
    "/iphone/Handover Sync.shortcut",
}


class RequestError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


def initialize(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                revision INTEGER PRIMARY KEY AUTOINCREMENT,
                id TEXT UNIQUE NOT NULL,
                text TEXT NOT NULL,
                device TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                deleted INTEGER NOT NULL
            )
        """)


def valid_string(value, limit):
    return isinstance(value, str) and len(value) <= limit and bool(value.strip(JS_WHITESPACE))


def parse_batch(body):
    try:
        data = json.loads(body.decode("utf-8"))
        cursor, changes = data["cursor"], data["changes"]
        if type(cursor) is not int or not 0 <= cursor <= 2**53 - 1:
            raise ValueError
        if not isinstance(changes, list) or len(changes) > PAGE_SIZE:
            raise ValueError
        for item in changes:
            if not isinstance(item["id"], str) or str(UUID(item["id"])) != item["id"]:
                raise ValueError
            if type(item["createdAt"]) is not int or not 1 <= item["createdAt"] <= 8640000000000000:
                raise ValueError
            if type(item["deleted"]) is not bool or not valid_string(item["device"], 64):
                raise ValueError
            if item["deleted"]:
                item["text"] = ""
            elif not valid_string(item["text"], 8000):
                raise ValueError
            # JSON escapes may encode unpaired surrogates that SQLite can't store.
            item["text"].encode("utf-8")
            item["device"].encode("utf-8")
        return cursor, changes
    except (ValueError, KeyError, TypeError, RecursionError):
        raise RequestError(400, "Invalid sync request.") from None


def sync(path, cursor, changes):
    # Keep one row per ID. Deleting replaces its content with a tombstone at a
    # fresh revision, so even clients that already saw the note see its deletion.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA secure_delete = ON")
        db.execute("BEGIN IMMEDIATE" if changes else "BEGIN")
        latest = db.execute("SELECT COALESCE(MAX(revision), 0) FROM snapshots").fetchone()[0]
        if cursor > latest:
            raise RequestError(409, "Server history is older than this device.")
        for item in changes:
            existing = db.execute(
                "SELECT text, device, created_at, deleted FROM snapshots WHERE id = ?",
                (item["id"],),
            ).fetchone()
            values = (item["text"], item["device"], item["createdAt"], item["deleted"])
            if existing:
                if existing[3] or existing == values:
                    continue
                if not item["deleted"]:
                    raise RequestError(409, "Snapshot ID already has different content.")
            db.execute(
                "INSERT OR REPLACE INTO snapshots (id, text, device, created_at, deleted) "
                "VALUES (?, ?, ?, ?, ?)",
                (item["id"], *values),
            )

        rows = db.execute(
            "SELECT revision, id, text, device, created_at, deleted FROM snapshots "
            "WHERE revision > ? ORDER BY revision LIMIT ?",
            (cursor, PAGE_SIZE + 1),
        ).fetchall()
    page = rows[:PAGE_SIZE]
    return {
        "cursor": page[-1][0] if page else cursor,
        "more": len(rows) > PAGE_SIZE,
        "changes": [
            {"id": uid, "text": text, "device": device, "createdAt": created, "deleted": bool(deleted)}
            for _, uid, text, device, created, deleted in page
        ],
    }


def recording_time(name):
    match = re.fullmatch(
        r"([0-9]{8}-[0-9]{6}-[0-9]{3}-[+-][0-9]{4})(?:\.(?:m4a|wav|caf))?",
        name.removeprefix("Handover-"), re.I,
    )
    if match:
        try:
            stamp = datetime.strptime(match[1], "%Y%m%d-%H%M%S-%f-%z")
            epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
            millis = (stamp - epoch) // timedelta(milliseconds=1)
            if millis > 0:
                return millis
        except ValueError:
            pass
    raise RequestError(400, "Invalid recording timestamp.")


class Voice:
    """Upload-only access to the notebook, with one recording in memory at a time."""

    def __init__(self, digest, url, sync_key):
        if not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
            raise ValueError("Invalid HANDOVER_VOICE_KEY_SHA256.")
        self.digest = bytes.fromhex(digest)
        if secrets.compare_digest(self.digest, hashlib.sha256(sync_key.encode()).digest()):
            raise ValueError("Voice uploads require a separate key.")
        endpoint = urlsplit(url)
        if (endpoint.scheme not in ("http", "https") or not endpoint.hostname
                or endpoint.username is not None or endpoint.port == 0
                or "#" in url or any(c.isspace() for c in url)):
            raise ValueError("Invalid HANDOVER_VOICE_URL.")
        self.connection = (http.client.HTTPSConnection if endpoint.scheme == "https"
                           else http.client.HTTPConnection)
        self.host = endpoint.netloc
        self.target = endpoint.path or "/"
        if "?" in url:
            self.target += "?" + endpoint.query
        self.lock = threading.Lock()

    def authenticate(self, authorization):
        token = re.fullmatch(rb"Bearer ([!-~]+)", authorization)
        if not token or not secrets.compare_digest(hashlib.sha256(token[1]).digest(), self.digest):
            raise RequestError(401, "Invalid upload key.")

    def transcribe(self, audio):
        # A direct HTTP connection avoids following redirects or passing along
        # the user's authorization header, filename or other request metadata.
        try:
            with closing(self.connection(self.host, timeout=100)) as client:
                client.request("POST", self.target, audio, {"Content-Type": "application/octet-stream"})
                with client.getresponse() as response:
                    if response.status != 200:
                        raise ValueError
                    body = response.read(MAX_TRANSCRIPT_RESPONSE + 1)
                    if len(body) > MAX_TRANSCRIPT_RESPONSE or response.length:
                        raise ValueError
            text = json.loads(body.decode("utf-8"))["text"]
            if not valid_string(text, 8000):
                raise ValueError
            text.encode("utf-8")
            return text.strip(JS_WHITESPACE)
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, RecursionError):
            raise RequestError(502, "Transcription unavailable or invalid.") from None

    def save(self, path, audio, created):
        # Recover an acknowledgement lost in transit, even after a restart.
        # Renaming the file or representing the same instant in another zone
        # must not create another snapshot.
        uid = str(uuid5(NAMESPACE_URL, f"handover:voice:{created}:{hashlib.sha256(audio).hexdigest()}"))
        with closing(sqlite3.connect(path)) as db, db:
            existing = db.execute("SELECT device, created_at FROM snapshots WHERE id = ?", (uid,)).fetchone()
            # A matching tombstone means this recording was already processed
            # and deliberately removed. Acknowledge it without restoring text.
            if existing == (VOICE_DEVICE, created):
                return
            if existing:
                raise RequestError(409, "Recording no longer available.")
            # Do not lock SQLite during transcription. A concurrent sync can
            # commit a deletion in the meantime, so never overwrite on conflict.
            text = self.transcribe(audio)
            inserted = db.execute(
                "INSERT OR IGNORE INTO snapshots (id, text, device, created_at, deleted) "
                "VALUES (?, ?, ?, ?, 0)", (uid, text, VOICE_DEVICE, created)
            )
            if inserted.rowcount != 1:
                raise RequestError(409, "Recording no longer available.")


class Handler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = "Handover"
    sys_version = ""

    def respond(self, status, body, content_type, attachment=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
        private = self.command == "POST" or content_type == "application/json"
        self.send_header("Cache-Control", "no-store" if private else "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
            "object-src 'none'; form-action 'self'; img-src 'self' data: blob:; "
            "style-src 'self' 'unsafe-inline'",
        )
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, status, data):
        self.respond(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        try:
            path = unquote(urlsplit(self.path).path)
            if path == "/api/status":
                return self.json(200, {"sync": bool(self.server.key)})
            if path.startswith("/api/"):
                return self.json(404, {"error": "Unknown API route."})
            if path == "/iphone/":
                path += "index.html"
            root = self.server.public
            file = (root / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
            content_type = TYPES.get(file.suffix)
            attachment = None
            if path in DOWNLOADS and file == root / path[1:]:
                content_type = "application/octet-stream"
                attachment = file.name
            if not file.is_relative_to(root) or not content_type or not file.is_file():
                raise FileNotFoundError
            body = file.read_bytes()
        except (OSError, ValueError, RuntimeError):
            return self.json(404, {"error": "File not found."})
        self.respond(200, body, content_type, attachment)

    do_HEAD = do_GET

    def read_body(self, limit):
        length = self.headers.get("Content-Length", "")
        if (len(self.headers.get_all("Content-Length", [])) != 1
                or not length.isascii() or not length.isdigit() or "Transfer-Encoding" in self.headers):
            raise RequestError(411, "Content-Length required.")
        if len(length) > 10 or int(length) > limit:
            raise RequestError(413, "Request too large.")
        body = self.rfile.read(int(length))
        if not body or len(body) != int(length):
            raise RequestError(400, "Missing or incomplete request body.")
        return body

    def upload_voice(self, token):
        voice = self.server.voice
        if not voice:
            raise RequestError(503, "Voice uploads are disabled.")
        voice.authenticate(token)
        if (self.headers.get_content_type() not in VOICE_TYPES
                or self.headers.get("Content-Encoding", "identity").lower() != "identity"):
            raise RequestError(415, "Expected raw audio.")
        names = self.headers.get_all("X-Handover-Recording", [])
        if len(names) != 1:
            raise RequestError(400, "Expected one recording timestamp.")
        created = recording_time(names[0])
        if not voice.lock.acquire(blocking=False):
            raise RequestError(429, "Voice processing busy. Try again.")
        try:
            voice.save(self.server.db_path, self.read_body(MAX_RECORDING), created)
        finally:
            voice.lock.release()
        self.respond(200, b"saved", "text/plain")

    def do_POST(self):
        try:
            if self.path not in ("/api/sync", "/api/voice"):
                raise RequestError(404, "Unknown API route.")
            if not self.server.key:
                raise RequestError(503, "Sync is disabled.")
            auth = self.headers.get_all("Authorization", [])
            token = auth[0].encode("latin-1") if len(auth) == 1 else b""
            if self.path == "/api/voice":
                return self.upload_voice(token)
            if not secrets.compare_digest(token, self.server.key):
                raise RequestError(401, "Invalid sync key.")
            if self.headers.get_content_type() != "application/json":
                raise RequestError(415, "Expected application/json.")
            cursor, changes = parse_batch(self.read_body(MAX_REQUEST))
            result = sync(self.server.db_path, cursor, changes)
        except RequestError as error:
            return self.json(error.status, {"error": error.message})
        except sqlite3.Error:
            self.log_error("Sync database unavailable")
            return self.json(503, {"error": "Sync database unavailable."})
        self.json(200, result)

    def log_request(self, code="-", size="-"):
        # Don't log URLs or the regular polling traffic.
        if int(code) >= 500:
            self.log_error("HTTP %s", code)


def create_server(address, key="", db_path=ROOT / "data" / "handover.sqlite3", public=ROOT / "public"):
    public = Path(public).resolve()
    db_path = Path(db_path).resolve()
    voice = None
    if key:
        if len(key) < 24 or not key.isascii() or not key.isprintable() or " " in key:
            raise ValueError("HANDOVER_KEY needs at least 24 printable ASCII characters without spaces.")
        if db_path.is_relative_to(public):
            raise ValueError("HANDOVER_DB must be outside the public directory.")
        digest = os.getenv("HANDOVER_VOICE_KEY_SHA256")
        url = os.getenv("HANDOVER_VOICE_URL")
        if digest and url:
            voice = Voice(digest, url, key)
        initialize(db_path)
    server = ThreadingHTTPServer(address, Handler)
    server.voice = voice
    server.key = ("Bearer " + key).encode("ascii") if key else None
    server.db_path = db_path
    server.public = public
    return server


if __name__ == "__main__":
    os.umask(0o077)
    host = os.getenv("HANDOVER_HOST", "127.0.0.1")
    key = os.getenv("HANDOVER_KEY", "")
    database = os.getenv("HANDOVER_DB", ROOT / "data" / "handover.sqlite3")
    try:
        port = int(os.getenv("HANDOVER_PORT", "8765"))
        with create_server((host, port), key, database) as server:
            mode = "sync enabled" if key else "local only"
            print(f"Handover at http://{host}:{server.server_port}/ ({mode})", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, OverflowError, OSError, sqlite3.Error) as error:
        raise SystemExit(f"Cannot start Handover: {error}") from None
