"""Start the local-only app or reuse a running copy on this computer."""

import errno
import http.client
import json
import webbrowser
from contextlib import closing

from server import create_server


ADDRESS = ("127.0.0.1", 8765)
URL = "http://%s:%d/" % ADDRESS


def already_running():
    try:
        with closing(http.client.HTTPConnection(*ADDRESS, timeout=2)) as conn:
            conn.request("GET", "/api/status")
            response = conn.getresponse()
            return (response.status == 200 and
                    response.getheader("Server", "").strip() == "Handover" and
                    type(json.loads(response.read(256))["sync"]) is bool)
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError):
        return False


def main():
    try:
        server = create_server(ADDRESS)
    except OSError as error:
        if error.errno == errno.EADDRINUSE and already_running():
            webbrowser.open(URL)
            return
        raise SystemExit(f"Could not start Handover on {URL} ({error})") from None

    with server:
        print(f"Handover is running at {URL} (local only).")
        print("Keep this window open. Press Ctrl+C to stop the server.")
        webbrowser.open(URL)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
