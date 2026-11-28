import http.client
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from server import create_server  # noqa: E402


class TestServer(unittest.TestCase):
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
    def json_url_body(url):
        return ('{"url":' + json.dumps(url) + "}").encode("utf-8")

    def test_homepage_has_url_input_and_shortening_form(self):
        status, headers, body = self.request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn(
            "text/html",
            next(value for name, value in headers if name.lower() == "content-type"),
        )
        page = body.decode("utf-8")
        self.assertIn('<form id="shorten-form"', page)
        self.assertIn('id="url-input"', page)
        self.assertIn('id="shorten-result"', page)
        self.assertIn('fetch("/shorten"', page)

    def test_shorten_and_redirect(self):
        url = "https://example.com/a?b=c"
        status, _, body = self.request(
            "POST", "/shorten", self.json_url_body(url)
        )

        self.assertEqual(status, 200)
        payload = json.loads(body.decode("utf-8"), object_pairs_hook=tuple)
        self.assertEqual(payload, (("code", "1"),))

        status, headers, _ = self.request("GET", "/1")

        self.assertEqual(status, 302)
        self.assertIn(("Location", url), headers)

    def test_invalid_json_and_url_return_bad_request(self):
        invalid_bodies = (
            b'{"url":',
            self.json_url_body("ftp://example.com"),
            b'["https://example.com"]',
        )

        for body in invalid_bodies:
            with self.subTest(body=body):
                status, _, _ = self.request("POST", "/shorten", body)
                self.assertEqual(status, 400)

    def test_invalid_or_unknown_short_code_returns_not_found(self):
        for path in ("/missing!", "/2", "/not/a/code"):
            with self.subTest(path=path):
                status, _, _ = self.request("GET", path)
                self.assertEqual(status, 404)

    def test_table_shows_all_buckets_and_live_collision_trace(self):
        google_url = "https://google.com"
        yonsei_url = "https://yonsei.ac.kr"
        self.assertEqual(
            self.request("POST", "/shorten", self.json_url_body(google_url))[0],
            200,
        )
        self.assertEqual(
            self.request("POST", "/shorten", self.json_url_body(yonsei_url))[0],
            200,
        )

        status, _, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        page = body.decode("utf-8")
        for index in range(8):
            self.assertIn(f'data-bucket-index="{index}"', page)
        self.assertIn('class="bucket has-collision" data-bucket-index="3"', page)
        self.assertIn('data-chain-length="2"', page)
        self.assertIn(google_url, page)
        self.assertIn(yonsei_url, page)
        self.assertIn("호너 해시값", page)
        self.assertIn("실제 저장 위치", page)
        self.assertIn("충돌", page)
        self.assertIn("U+0068", page)
        self.assertIn("(31 × 0 + 104) % 8 = 0", page)


if __name__ == "__main__":
    unittest.main()
