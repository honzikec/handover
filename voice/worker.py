"""Private, single-request Whisper worker. No persistence or access to the notebook."""
import json
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


MAX_BYTES = 12 * 1024 * 1024
MAX_SECONDS = 120
SAMPLE_RATE = 16000


def audio_format(data):
    if data[4:8] == b"ftyp":
        return "mov"
    if data[:4] == b"caff":
        return "caf"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    raise ValueError("Unsupported recording")


def transcribe(data):
    fmt = audio_format(data)
    # Some phone recordings put their index at the end and require seeking.
    # This directory is a size-limited tmpfs in the container.
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        path = Path(directory, "recording")
        path.write_bytes(data)
        pcm = subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-xerror", "-threads", "1",
            "-protocol_whitelist", "file", "-f", fmt, "-i", str(path),
            "-map", "0:a:0", "-vn", "-sn", "-dn", "-t", str(MAX_SECONDS + 1),
            "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1"
        ], check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10).stdout
    # Reject long notes instead of returning a successful partial transcript.
    if not 0 < len(pcm) <= MAX_SECONDS * SAMPLE_RATE * 4:
        raise ValueError("Invalid duration")
    result = subprocess.run(
        ["./transcribe"], input=pcm, check=True, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=85,
    )
    text = result.stdout.decode("utf-8").strip()
    if not 0 < len(text) <= 8000:
        raise ValueError("No transcript")
    return text


class Worker(BaseHTTPRequestHandler):
    timeout = 12

    def log_message(self, *args):
        pass  # Never include recordings or model output in server logs.

    def reply(self, status, result):
        body = json.dumps(result, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        self.reply(404, {})

    def do_POST(self):
        if self.path != "/transcribe":
            return self.reply(404, {})
        length = self.headers.get("Content-Length", "")
        if ("Transfer-Encoding" in self.headers or not length.isascii() or not length.isdigit()
                or len(length) > 9 or not 0 < int(length) <= MAX_BYTES):
            return self.reply(400, {})
        try:
            data = self.rfile.read(int(length))
            if len(data) != int(length):
                raise ValueError("Short read")
            text = transcribe(data)
        except (ValueError, subprocess.SubprocessError, OSError):
            return self.reply(422, {"error": "Could not transcribe recording"})
        self.reply(200, {"text": text})


if __name__ == "__main__":
    with HTTPServer(("0.0.0.0", 8090), Worker) as httpd:
        httpd.serve_forever()
