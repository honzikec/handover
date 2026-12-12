import http.client
import json
import tempfile
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from server import create_server


KEY = "test-key-not-for-deployments"


def snapshot(**fields):
    return {
        "id": str(uuid.uuid4()),
        "device": "Mac",
        "text": "  čaj 🫖\nfinish the formatting\n",
        "createdAt": 1750000000000,
        "deleted": False,
        **fields,
    }


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.database = root / "data" / "notes.sqlite"
        self.public = root / "public"
        self.public.mkdir()
        (self.public / "index.html").write_text("app")
        (root / "private.txt").write_text("private")

    @contextmanager
    def running(self, key=KEY):
        with create_server(("127.0.0.1", 0), key, self.database, self.public) as server:
            self.port = server.server_port
            thread = threading.Thread(target=server.serve_forever, args=(0.02,))
            thread.start()
            try:
                yield
            finally:
                server.shutdown()
                thread.join()

    def request(self, method, path, body=None, key=KEY, status=200):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        try:
            conn.request(method, path, body, headers)
            response = conn.getresponse()
            data = response.read()
            self.assertEqual(response.status, status, data[:256])
            if response.getheader("Content-Type") == "application/json":
                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                return json.loads(data)
            return data
        finally:
            conn.close()

    def exchange(self, cursor=0, changes=(), **options):
        body = json.dumps({"cursor": cursor, "changes": changes}).encode()
        return self.request("POST", "/api/sync", body, **options)

    def test_local_only(self):
        with self.running(""):
            self.assertEqual(self.request("GET", "/api/status"), {"sync": False})
            self.exchange(changes=[snapshot()], status=503)
            self.assertFalse(self.database.exists())
            self.assertEqual(self.request("GET", "/?v=1"), b"app")
            self.request("GET", "/%2e%2e/private.txt", status=404)
            self.request("GET", "/%00", status=404)

    def test_optional_installer_download(self):
        setup = "/windows/Handover-Setup.exe"
        with self.running(""):
            self.request("GET", setup, status=404)
            folder = self.public / "windows"
            folder.mkdir()
            (folder / "Handover-Setup.exe").write_bytes(b"setup")
            (folder / "other.exe").write_bytes(b"other")
            self.assertEqual(self.request("GET", setup), b"setup")
            self.request("GET", "/windows/other.exe", status=404)

    def test_sync_requires_key(self):
        with self.assertRaises(ValueError), self.running("too-short"):
            pass
        with self.running():
            self.assertEqual(self.request("GET", "/api/status", key=None), {"sync": True})
            self.exchange(changes=[snapshot()], key=None, status=401)
            self.exchange(changes=[snapshot()], key="wrong", status=401)
            self.assertEqual(self.exchange(), {"cursor": 0, "changes": [], "more": False})

    def test_retry_and_restart(self):
        first, second = snapshot(), snapshot(device="Windows")
        with self.running():
            ack = self.exchange(changes=[first])
            self.assertEqual(self.exchange(changes=[first]), ack)
            self.assertEqual(self.exchange(ack["cursor"], [first])["changes"], [])
        with self.running():
            self.assertEqual(self.exchange(changes=[second])["changes"], [first, second])
            self.assertEqual(self.exchange(ack["cursor"])["changes"], [second])

    def test_deleted_text_wiped_and_stale_update_never_restores_it(self):
        first, second = snapshot(), snapshot()
        tombstone = dict(first, text="", deleted=True)
        with self.running():
            ack = self.exchange(changes=[first])
            result = self.exchange(ack["cursor"], [dict(first, deleted=True)])
            self.assertEqual(result["changes"], [tombstone])
            self.assertGreater(result["cursor"], ack["cursor"])
            self.assertEqual(self.exchange(changes=[first, tombstone]), result)
            other = dict(second, text="", deleted=True)
            self.assertEqual(self.exchange(changes=[other, second])["changes"], [tombstone, other])

    def test_invalid_requests_and_collisions_are_atomic(self):
        first, second = snapshot(), snapshot()
        with self.running():
            for bad in [
                {"id": "../"}, {"text": " "}, {"text": "a" * 8001}, {"device": "a" * 65},
                {"createdAt": True}, {"deleted": 1}, {"text": "\udc00"},
            ]:
                self.exchange(changes=[first, snapshot(**bad)], status=400)
            self.exchange(changes=[first] * 51, status=400)
            self.exchange(-1, status=400)
            self.exchange(10, [first], status=409)
            self.request("POST", "/api/sync", "invalid", status=400)
            self.assertEqual(self.exchange()["changes"], [])
            self.exchange(changes=[first])
            self.exchange(changes=[second, dict(first, text="new")], status=409)
            self.assertEqual(self.exchange()["changes"], [first])

    def test_page_boundary(self):
        batch = [snapshot() for _ in range(50)]
        last = snapshot(device="Windows")
        with self.running():
            self.exchange(changes=batch)
            first = self.exchange(changes=[last])
            self.assertTrue(first["more"])
            self.assertEqual(first["changes"], batch)
            second = self.exchange(first["cursor"])
            self.assertFalse(second["more"])
            self.assertEqual(second["changes"], [last])

    def test_character_limits_count_code_points(self):
        with self.running():
            note = snapshot(text="🫖" * 8000, device="🍎" * 64)
            self.exchange(changes=[snapshot(text=" \ufeff")], status=400)
            self.assertEqual(self.exchange(changes=[note])["changes"], [note])

    def test_concurrent_devices(self):
        notes = [snapshot(device=f"Device {i}") for i in range(12)]
        with self.running(), ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda item: self.exchange(changes=[item]), notes))
            self.assertCountEqual(self.exchange()["changes"], notes)


if __name__ == "__main__":
    unittest.main()
