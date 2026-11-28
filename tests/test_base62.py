import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from base62 import decode, encode  # noqa: E402


class TestEncode(unittest.TestCase):
    def test_zero_and_alphabet_boundaries(self):
        self.assertEqual(encode(0), "0")
        self.assertEqual(encode(9), "9")
        self.assertEqual(encode(10), "a")
        self.assertEqual(encode(35), "z")
        self.assertEqual(encode(36), "A")
        self.assertEqual(encode(61), "Z")

    def test_carry_boundaries(self):
        self.assertEqual(encode(62), "10")
        self.assertEqual(encode(62**2 - 1), "ZZ")
        self.assertEqual(encode(62**2), "100")

    def test_large_integer(self):
        self.assertEqual(decode(encode(2**64)), 2**64)

    def test_negative_and_non_integer(self):
        with self.assertRaises(ValueError):
            encode(-1)
        for value in ("12", True, 1.5):
            with self.subTest(value=value), self.assertRaises(TypeError):
                encode(value)


class TestDecode(unittest.TestCase):
    def test_round_trip(self):
        for value in (0, 1, 61, 62, 12345, 62**5, 2**64):
            with self.subTest(value=value):
                self.assertEqual(decode(encode(value)), value)

    def test_case_sensitive(self):
        self.assertNotEqual(decode("a"), decode("A"))

    def test_empty_or_non_string(self):
        for value in ("", None, 123):
            with self.subTest(value=value), self.assertRaises(ValueError):
                decode(value)

    def test_invalid_characters(self):
        for value in ("-", "a b", "ab/", "한"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                decode(value)


if __name__ == "__main__":
    unittest.main()
