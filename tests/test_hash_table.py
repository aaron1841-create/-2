import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable  # noqa: E402


def expected_bucket_index(key, capacity):
    value = 0
    for char in key:
        value = (31 * value + ord(char)) % capacity
    return value


class TestHashTable(unittest.TestCase):
    def test_empty_table(self):
        table = HashTable()

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.size, 0)
        self.assertEqual(table.load_factor, 0)
        self.assertIsNone(table.get("https://example.com"))

    def test_put_and_overwrite_same_key(self):
        table = HashTable()

        table.put("key", "first")
        table.put("key", "updated")

        self.assertEqual(table.get("key"), "updated")
        self.assertEqual(table.size, 1)

    def test_horner_collision_at_initial_capacity_eight(self):
        table = HashTable()
        url_a = "https://example.com/a"
        url_i = "https://example.com/i"

        self.assertEqual(table.capacity, 8)
        expected_a = expected_bucket_index(url_a, 8)
        expected_i = expected_bucket_index(url_i, 8)
        self.assertEqual(expected_a, expected_i)
        self.assertEqual(table.bucket_index(url_a), expected_a)
        self.assertEqual(table.bucket_index(url_i), expected_i)

        table.put(url_a, "code-a")
        table.put(url_i, "code-i")

        self.assertEqual(table.get(url_a), "code-a")
        self.assertEqual(table.get(url_i), "code-i")
        self.assertEqual(table.size, 2)

    def test_google_and_yonsei_collide_at_bucket_three(self):
        table = HashTable()
        google_url = "https://google.com"
        yonsei_url = "https://yonsei.ac.kr"

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.bucket_index(google_url), 3)
        self.assertEqual(table.bucket_index(yonsei_url), 3)

        table.put(google_url, "google-code")
        table.put(yonsei_url, "yonsei-code")

        self.assertEqual(table.get(google_url), "google-code")
        self.assertEqual(table.get(yonsei_url), "yonsei-code")
        self.assertEqual(table.size, 2)

    def test_resize_only_after_load_factor_exceeds_point_75(self):
        table = HashTable()

        for index in range(6):
            table.put(f"key-{index}", f"value-{index}")

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.load_factor, 0.75)

        table.put("key-6", "value-6")

        self.assertEqual(table.capacity, 16)
        self.assertEqual(table.size, 7)
        self.assertEqual(table.load_factor, 7 / 16)
        for index in range(7):
            self.assertEqual(table.get(f"key-{index}"), f"value-{index}")


if __name__ == "__main__":
    unittest.main()
