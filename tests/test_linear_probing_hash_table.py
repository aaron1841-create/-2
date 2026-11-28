import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from linear_probing_hash_table import LinearProbingHashTable  # noqa: E402


def expected_bucket_index(key, capacity):
    value = 0
    for char in key:
        value = (31 * value + ord(char)) % capacity
    return value


class FullCapacityLinearProbingHashTable(LinearProbingHashTable):
    MAX_LOAD_FACTOR = 1.0


class TestLinearProbingHashTable(unittest.TestCase):
    def assert_completes(self, operation, timeout=1):
        outcome = []

        def run_operation():
            try:
                outcome.append((True, operation()))
            except BaseException as error:
                outcome.append((False, error))

        worker = threading.Thread(target=run_operation, daemon=True)
        worker.start()
        worker.join(timeout)
        self.assertFalse(worker.is_alive(), "해시 테이블 연산이 끝나지 않았습니다")
        succeeded, result = outcome[0]
        if not succeeded:
            raise result
        return result

    def test_empty_table_and_initial_capacity(self):
        table = LinearProbingHashTable()

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.size, 0)
        self.assertEqual(table.load_factor, 0)
        self.assertIsNone(table.get("https://example.com"))

    def test_put_get_and_overwrite_same_key(self):
        table = LinearProbingHashTable()

        table.put("key", "first")
        table.put("key", "updated")

        self.assertEqual(table.get("key"), "updated")
        self.assertEqual(table.size, 1)

    def test_horner_hash_and_linear_collision_preserve_values(self):
        table = LinearProbingHashTable()
        url_a = "https://example.com/a"
        url_i = "https://example.com/i"
        expected_a = expected_bucket_index(url_a, 8)
        expected_i = expected_bucket_index(url_i, 8)

        self.assertEqual(table.bucket_index(url_a), expected_a)
        self.assertEqual(table.bucket_index(url_i), expected_i)
        self.assertEqual(expected_a, expected_i)

        trace = table.hash_trace(url_a)
        expected_trace = []
        value = 0
        for char in url_a:
            value = (31 * value + ord(char)) % 8
            expected_trace.append(value)
        self.assertEqual(trace, expected_trace)

        table.put(url_a, "code-a")
        table.put(url_i, "code-i")

        self.assertEqual(table.get(url_a), "code-a")
        self.assertEqual(table.get(url_i), "code-i")
        self.assertEqual(table.size, 2)

    def test_wraps_from_last_bucket_to_zero(self):
        table = LinearProbingHashTable()
        first_key = "wrap-2"
        second_key = "wrap-15"

        self.assertEqual(table.bucket_index(first_key), 7)
        self.assertEqual(table.bucket_index(second_key), 7)

        table.put(first_key, "last")
        table.put(second_key, "wrapped")

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.get(first_key), "last")
        self.assertEqual(table.get(second_key), "wrapped")
        self.assertEqual(table._buckets[7][0], first_key)
        self.assertEqual(table._buckets[0][0], second_key)

    def test_naver_google_yonsei_probe_sequence_is_three_four_five(self):
        table = LinearProbingHashTable()
        naver_url = "https://naver.com"
        google_url = "https://google.com"
        yonsei_url = "https://yonsei.ac.kr"

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.bucket_index(naver_url), 4)
        self.assertEqual(table.bucket_index(google_url), 3)
        self.assertEqual(table.bucket_index(yonsei_url), 3)

        table.put(naver_url, "naver")
        table.put(google_url, "google")
        table.put(yonsei_url, "yonsei")

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.get(naver_url), "naver")
        self.assertEqual(table.get(google_url), "google")
        self.assertEqual(table.get(yonsei_url), "yonsei")
        self.assertEqual(table._buckets[3][0], google_url)
        self.assertEqual(table._buckets[4][0], naver_url)
        self.assertEqual(table._buckets[5][0], yonsei_url)

    def test_resize_after_load_factor_exceeds_point_75_preserves_entries(self):
        table = LinearProbingHashTable()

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

    def test_full_table_lookup_terminates_and_new_insert_resizes(self):
        table = FullCapacityLinearProbingHashTable()
        for index in range(8):
            table.put(f"full-{index}", f"value-{index}")

        self.assertEqual(table.capacity, 8)
        self.assertEqual(table.size, 8)
        self.assertEqual(table.load_factor, 1)
        self.assertIsNone(self.assert_completes(lambda: table.get("not-present")))

        self.assert_completes(lambda: table.put("full-8", "value-8"))

        self.assertEqual(table.capacity, 16)
        self.assertEqual(table.size, 9)
        for index in range(9):
            self.assertEqual(table.get(f"full-{index}"), f"value-{index}")

    def test_overwriting_colliding_key_does_not_duplicate_entry(self):
        table = LinearProbingHashTable()
        table.put("https://google.com", "first")
        table.put("https://yonsei.ac.kr", "yonsei")
        table.put("https://google.com", "updated")

        self.assertEqual(table.get("https://google.com"), "updated")
        self.assertEqual(table.get("https://yonsei.ac.kr"), "yonsei")
        self.assertEqual(table.size, 2)
        self.assertEqual(
            sum(1 for key, _ in table.items() if key == "https://google.com"),
            1,
        )


if __name__ == "__main__":
    unittest.main()
