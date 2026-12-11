import http.server
import threading
import unittest
from unittest.mock import patch

import launch


class LaunchTests(unittest.TestCase):
    def check_reuse(self, service, handover):
        with service, patch.object(launch, "ADDRESS", service.server_address), \
                patch.object(launch.webbrowser, "open") as browser:
            thread = threading.Thread(target=service.serve_forever, args=(.02,))
            thread.start()
            try:
                if handover:
                    launch.main()
                    browser.assert_called_once_with(launch.URL)
                else:
                    with self.assertRaises(SystemExit):
                        launch.main()
                    browser.assert_not_called()
            finally:
                service.shutdown()
                thread.join()

    def test_existing_widget(self):
        self.check_reuse(launch.create_server(("127.0.0.1", 0)), True)

    def test_unrelated_server(self):
        self.check_reuse(http.server.HTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler), False)
