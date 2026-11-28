import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from base62 import encode  # noqa: E402
from shortener import Shortener  # noqa: E402


class TestShortener(unittest.TestCase):
    def test_first_url_and_expand(self):
        shortener = Shortener()
        url = "https://example.com/path?query=value#section"

        code = shortener.shorten(url)

        self.assertEqual(code, "1")
        self.assertEqual(shortener.expand(code), url)

    def test_duplicate_url_reuses_code_without_consuming_id(self):
        shortener = Shortener()
        url = "https://example.com/same"

        first_code = shortener.shorten(url)
        duplicate_code = shortener.shorten(url)
        next_code = shortener.shorten("https://example.com/next")

        self.assertEqual(first_code, "1")
        self.assertEqual(duplicate_code, first_code)
        self.assertEqual(next_code, "2")

    def test_distinct_urls_receive_sequential_base62_codes(self):
        shortener = Shortener()

        for serial in range(1, 63):
            with self.subTest(serial=serial):
                url = f"https://example.com/{serial}"
                self.assertEqual(shortener.shorten(url), encode(serial))

    def test_distinct_urls_expand_independently(self):
        shortener = Shortener()
        url_a = "https://example.com/a"
        url_b = "https://example.com/b"

        code_a = shortener.shorten(url_a)
        code_b = shortener.shorten(url_b)

        self.assertNotEqual(code_a, code_b)
        self.assertEqual(shortener.expand(code_a), url_a)
        self.assertEqual(shortener.expand(code_b), url_b)

    def test_invalid_urls_raise_value_error(self):
        shortener = Shortener()

        invalid_urls = (
            "",
            None,
            " https://example.com",
            "https://example.com ",
            "ftp://example.com",
            "mailto:user@example.com",
            "https:///missing-host",
            "https://example.com/\npath",
        )
        for url in invalid_urls:
            with self.subTest(url=url), self.assertRaises(ValueError):
                shortener.shorten(url)

    def test_invalid_or_unknown_codes_raise_value_error(self):
        shortener = Shortener()

        for code in ("", "not/valid", "2"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                shortener.expand(code)


if __name__ == "__main__":
    unittest.main()
