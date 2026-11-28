import http.client
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from server import create_server  # noqa: E402


class TestServerStrategies(unittest.TestCase):
    def setUp(self):
        self.server = create_server("127.0.0.1", 0)
        self.server_thread = threading.Thread(
            target=self.server.serve_forever, daemon=True
        )
        self.server_thread.start()
        host, port = self.server.server_address
        self.connection = http.client.HTTPConnection(host, port, timeout=3)

    def tearDown(self):
        self.connection.close()
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=3)

    def request(self, method, path, body=None):
        self.connection.putrequest(method, path)
        if body is not None:
            self.connection.putheader("Content-Type", "application/json")
            self.connection.putheader("Content-Length", str(len(body)))
        self.connection.endheaders(body)
        response = self.connection.getresponse()
        return response.status, response.getheaders(), response.read()

    @staticmethod
    def shorten_body(url, strategy):
        return (
            '{"url":'
            + json.dumps(url)
            + ',"strategy":'
            + json.dumps(strategy)
            + "}"
        ).encode("utf-8")

    def test_homepage_exposes_strategy_selection_and_preserves_choice(self):
        status, _, body = self.request("GET", "/?strategy=linear_probing")

        self.assertEqual(status, 200)
        page = body.decode("utf-8")
        self.assertIn('id="strategy-input"', page)
        self.assertIn('value="chaining"', page)
        self.assertIn('value="linear_probing" selected', page)
        self.assertIn("strategy: strategyInput.value", page)

    def test_shortener_data_and_redirects_are_isolated_by_strategy(self):
        chaining_url = "https://example.com/chaining"
        linear_url = "https://example.com/linear"
        chaining_next_url = "https://example.com/chaining-next"

        status, _, body = self.request(
            "POST", "/shorten", self.shorten_body(chaining_url, "chaining")
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"code":"1"', body)

        status, _, body = self.request(
            "POST", "/shorten", self.shorten_body(linear_url, "linear_probing")
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"code":"1"', body)

        status, _, body = self.request(
            "POST",
            "/shorten",
            self.shorten_body(chaining_next_url, "chaining"),
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"code":"2"', body)

        status, headers, _ = self.request("GET", "/1")
        self.assertEqual(status, 302)
        self.assertIn(("Location", chaining_url), headers)

        status, headers, _ = self.request(
            "GET", "/1?strategy=linear_probing"
        )
        self.assertEqual(status, 302)
        self.assertIn(("Location", linear_url), headers)

        status, headers, _ = self.request("GET", "/2")
        self.assertEqual(status, 302)
        self.assertIn(("Location", chaining_next_url), headers)

        status, _, _ = self.request("GET", "/2?strategy=linear_probing")
        self.assertEqual(status, 404)

    def test_linear_table_shows_live_probe_path_and_horner_trace(self):
        naver_url = "https://naver.com"
        google_url = "https://google.com"
        yonsei_url = "https://yonsei.ac.kr"
        urls = (naver_url, google_url, yonsei_url)

        for url in urls:
            status, _, _ = self.request(
                "POST",
                "/shorten",
                self.shorten_body(url, "linear_probing"),
            )
            self.assertEqual(status, 200)

        status, _, body = self.request(
            "GET", "/table?strategy=linear_probing"
        )

        self.assertEqual(status, 200)
        page = body.decode("utf-8")
        for index in range(8):
            self.assertIn(f'data-bucket-index="{index}"', page)
        self.assertIn('data-slot-index="3"', page)
        self.assertIn('data-slot-index="4"', page)
        self.assertIn('data-slot-index="5"', page)
        self.assertIn('data-original-hash="3"', page)
        self.assertIn("3 → 4 → 5", page)
        self.assertIn('data-collision="true"', page)
        self.assertIn("호너 해시값", page)
        self.assertIn("실제 저장 위치", page)
        self.assertIn("탐지 경로", page)
        self.assertIn("U+0068", page)
        self.assertIn(naver_url, page)
        self.assertIn(google_url, page)
        self.assertIn(yonsei_url, page)

    def test_invalid_strategy_is_rejected(self):
        status, _, _ = self.request(
            "POST",
            "/shorten",
            self.shorten_body("https://example.com", "unknown"),
        )
        self.assertEqual(status, 400)

        status, _, _ = self.request("GET", "/1?strategy=unknown")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
