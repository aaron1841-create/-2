import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from base62 import encode  # noqa: E402
from hash_table import HashTable  # noqa: E402
from linear_probing_hash_table import LinearProbingHashTable  # noqa: E402
from shortener import Shortener  # noqa: E402


class TestShortenerStrategies(unittest.TestCase):
    def test_shortening_behaves_the_same_with_both_table_strategies(self):
        for strategy in ("chaining", "linear_probing"):
            with self.subTest(strategy=strategy):
                shortener = Shortener(strategy=strategy)
                self.assertIsInstance(
                    shortener._url_to_code,
                    HashTable if strategy == "chaining" else LinearProbingHashTable,
                )
                self.assertIsInstance(
                    shortener._code_to_url,
                    HashTable if strategy == "chaining" else LinearProbingHashTable,
                )

                first_url = "https://google.com"
                colliding_url = "https://yonsei.ac.kr"
                first_code = shortener.shorten(first_url)
                self.assertEqual(first_code, "1")
                self.assertEqual(shortener.expand(first_code), first_url)
                self.assertEqual(shortener.shorten(first_url), first_code)

                second_code = shortener.shorten(colliding_url)
                self.assertEqual(second_code, "2")
                self.assertNotEqual(second_code, first_code)
                self.assertEqual(shortener.expand(second_code), colliding_url)

                third_url = "https://example.com/next"
                third_code = shortener.shorten(third_url)
                self.assertEqual(third_code, "3")
                self.assertEqual(shortener.expand(third_code), third_url)

    def test_sequential_base62_codes_with_both_table_strategies(self):
        for strategy in ("chaining", "linear_probing"):
            with self.subTest(strategy=strategy):
                shortener = Shortener(strategy=strategy)
                for serial in range(1, 63):
                    url = f"https://example.com/{serial}"
                    code = shortener.shorten(url)
                    self.assertEqual(code, encode(serial))
                    self.assertEqual(shortener.expand(code), url)

    def test_url_validation_and_unknown_codes_with_both_strategies(self):
        invalid_urls = ("", None, " https://example.com", "ftp://example.com")
        for strategy in ("chaining", "linear_probing"):
            with self.subTest(strategy=strategy):
                shortener = Shortener(strategy=strategy)
                for url in invalid_urls:
                    with self.subTest(url=url), self.assertRaises(ValueError):
                        shortener.shorten(url)
                for code in ("", "not/valid", "2"):
                    with self.subTest(code=code), self.assertRaises(ValueError):
                        shortener.expand(code)

    def test_invalid_strategy_is_rejected(self):
        with self.assertRaises(ValueError):
            Shortener(strategy="unknown")


if __name__ == "__main__":
    unittest.main()
