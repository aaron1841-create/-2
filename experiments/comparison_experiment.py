"""Compare separate chaining and linear probing search costs."""

import csv
import random
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable  # noqa: E402
from linear_probing_hash_table import LinearProbingHashTable  # noqa: E402


SEED = 2026
CAPACITY = 20_000
SAMPLES_PER_SEARCH = 50_000
LOAD_FACTORS = tuple(step / 10 for step in range(1, 10))
OUTPUT_DIRECTORY = Path(__file__).resolve().parent
CSV_PATH = OUTPUT_DIRECTORY / "comparison_results.csv"
SVG_PATH = OUTPUT_DIRECTORY / "comparison_results.svg"


class ComparisonResult(NamedTuple):
    load_factor: float
    capacity: int
    entries: int
    samples_per_search: int
    chaining_success_measured: float
    chaining_success_theory: float
    chaining_failure_measured: float
    chaining_failure_theory: float
    linear_success_measured: float
    linear_success_theory: float
    linear_failure_measured: float
    linear_failure_theory: float


class FixedCapacityChainingTable(HashTable):
    """Keep the bucket count fixed and count key comparisons per lookup."""

    def __init__(self, capacity):
        super().__init__()
        self._buckets = [[] for _ in range(capacity)]
        self.last_probe_count = 0

    def _resize(self):
        """Disable automatic expansion for this controlled experiment."""

    def get(self, key):
        self._validate_key(key)
        bucket = self._buckets[self.bucket_index(key)]
        self.last_probe_count = 0
        for stored_key, value in bucket:
            self.last_probe_count += 1
            if stored_key == key:
                return value
        return None


class FixedCapacityLinearProbingTable(LinearProbingHashTable):
    """Keep the bucket count fixed and count visited slots per lookup."""

    def __init__(self, capacity):
        super().__init__()
        self._buckets = [None] * capacity
        self.last_probe_count = 0

    def _resize(self):
        """Disable automatic expansion for this controlled experiment."""

    def _find_slot(self, key):
        start = self.bucket_index(key)
        self.last_probe_count = 0
        for offset in range(self.capacity):
            index = (start + offset) % self.capacity
            self.last_probe_count += 1
            entry = self._buckets[index]
            if entry is None or entry[0] == key:
                return index
        return None


def _make_keys(count):
    key_rng = random.Random(SEED)
    return [
        f"key-{index:08d}-{key_rng.getrandbits(64):016x}"
        for index in range(count)
    ]


def _make_queries(entry_count, sample_count, seed):
    query_rng = random.Random(seed)
    successful_indices = [
        query_rng.randrange(entry_count) for _ in range(sample_count)
    ]
    missing_keys = [
        f"missing-{index:08d}-{query_rng.getrandbits(64):016x}"
        for index in range(sample_count)
    ]
    return successful_indices, missing_keys


def run_experiments():
    max_entry_count = int(CAPACITY * LOAD_FACTORS[-1])
    keys = _make_keys(max_entry_count)
    results = []

    for load_index, requested_load_factor in enumerate(LOAD_FACTORS):
        entry_count = int(CAPACITY * requested_load_factor)
        chaining_table = FixedCapacityChainingTable(CAPACITY)
        linear_table = FixedCapacityLinearProbingTable(CAPACITY)

        for key_index in range(entry_count):
            key = keys[key_index]
            chaining_table.put(key, key_index)
            linear_table.put(key, key_index)

        if (
            chaining_table.capacity != CAPACITY
            or linear_table.capacity != CAPACITY
            or chaining_table.size != entry_count
            or linear_table.size != entry_count
        ):
            raise RuntimeError("두 실험 테이블의 용량 또는 항목 수가 다릅니다")

        successful_indices, missing_keys = _make_queries(
            entry_count,
            SAMPLES_PER_SEARCH,
            SEED + load_index + 1,
        )
        chaining_success_total = 0
        chaining_failure_total = 0
        linear_success_total = 0
        linear_failure_total = 0

        for key_index, missing_key in zip(successful_indices, missing_keys):
            key = keys[key_index]

            chaining_value = chaining_table.get(key)
            linear_value = linear_table.get(key)
            if chaining_value != key_index or linear_value != key_index:
                raise RuntimeError("성공 탐색에서 삽입된 항목을 찾지 못했습니다")
            chaining_success_total += chaining_table.last_probe_count
            linear_success_total += linear_table.last_probe_count

            chaining_value = chaining_table.get(missing_key)
            linear_value = linear_table.get(missing_key)
            if chaining_value is not None or linear_value is not None:
                raise RuntimeError("실패 탐색 키가 테이블에 존재합니다")
            chaining_failure_total += chaining_table.last_probe_count
            linear_failure_total += linear_table.last_probe_count

        actual_load_factor = entry_count / CAPACITY
        results.append(
            ComparisonResult(
                load_factor=actual_load_factor,
                capacity=CAPACITY,
                entries=entry_count,
                samples_per_search=SAMPLES_PER_SEARCH,
                chaining_success_measured=(
                    chaining_success_total / SAMPLES_PER_SEARCH
                ),
                chaining_success_theory=1 + actual_load_factor / 2,
                chaining_failure_measured=(
                    chaining_failure_total / SAMPLES_PER_SEARCH
                ),
                chaining_failure_theory=actual_load_factor,
                linear_success_measured=(
                    linear_success_total / SAMPLES_PER_SEARCH
                ),
                linear_success_theory=(
                    1 + 1 / (1 - actual_load_factor)
                )
                / 2,
                linear_failure_measured=(
                    linear_failure_total / SAMPLES_PER_SEARCH
                ),
                linear_failure_theory=(
                    1 + 1 / (1 - actual_load_factor) ** 2
                )
                / 2,
            )
        )

    return results


def write_csv(results, path=CSV_PATH):
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(
            (
                "load_factor",
                "capacity",
                "entries",
                "samples_per_search",
                "chaining_success_measured",
                "chaining_success_theory",
                "chaining_failure_measured",
                "chaining_failure_theory",
                "linear_success_measured",
                "linear_success_theory",
                "linear_failure_measured",
                "linear_failure_theory",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.load_factor:.1f}",
                    result.capacity,
                    result.entries,
                    result.samples_per_search,
                    f"{result.chaining_success_measured:.6f}",
                    f"{result.chaining_success_theory:.6f}",
                    f"{result.chaining_failure_measured:.6f}",
                    f"{result.chaining_failure_theory:.6f}",
                    f"{result.linear_success_measured:.6f}",
                    f"{result.linear_success_theory:.6f}",
                    f"{result.linear_failure_measured:.6f}",
                    f"{result.linear_failure_theory:.6f}",
                )
            )


def _append_chart(
    parts,
    results,
    title,
    chart_top,
    chart_bottom,
    max_cost,
    tick_step,
    measured_chaining_field,
    theory_chaining_field,
    measured_linear_field,
    theory_linear_field,
):
    left = 96
    right = 960
    chart_height = chart_bottom - chart_top
    chart_width = right - left

    def x_position(index):
        if len(results) == 1:
            return (left + right) / 2
        return left + chart_width * index / (len(results) - 1)

    def y_position(value):
        return chart_bottom - chart_height * value / max_cost

    parts.append(
        f'<text x="{(left + right) / 2:.1f}" y="{chart_top - 28}" '
        'text-anchor="middle" font-family="sans-serif" font-size="17" '
        f'font-weight="700">{title}</text>'
    )

    tick_count = int(max_cost / tick_step)
    for tick in range(tick_count + 1):
        value = tick * tick_step
        y = y_position(value)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" '
            'stroke="#e2e6ed"/>'
        )
        parts.append(
            f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" '
            'font-family="sans-serif" font-size="11">'
            f"{value:g}</text>"
        )

    parts.extend(
        (
            f'<line x1="{left}" y1="{chart_top}" x2="{left}" '
            f'y2="{chart_bottom}" stroke="#333"/>',
            f'<line x1="{left}" y1="{chart_bottom}" x2="{right}" '
            f'y2="{chart_bottom}" stroke="#333"/>',
            f'<text x="{(left + right) / 2:.1f}" '
            f'y="{chart_bottom + 25}" text-anchor="middle" '
            'font-family="sans-serif" font-size="12">Load factor (alpha)</text>',
            f'<text x="24" y="{(chart_top + chart_bottom) / 2:.1f}" '
            'text-anchor="middle" font-family="sans-serif" font-size="12" '
            f'transform="rotate(-90 24 {(chart_top + chart_bottom) / 2:.1f})">'
            "Average search cost</text>",
        )
    )

    for index, result in enumerate(results):
        x = x_position(index)
        parts.append(
            f'<text x="{x:.1f}" y="{chart_bottom + 15}" '
            'text-anchor="middle" font-family="sans-serif" font-size="10">'
            f"{result.load_factor:.1f}</text>"
        )

    series = (
        ("Chaining measured", "#1769aa", "", measured_chaining_field),
        ("Chaining theory", "#1769aa", "7 5", theory_chaining_field),
        ("Linear measured", "#d05a00", "", measured_linear_field),
        ("Linear theory", "#d05a00", "7 5", theory_linear_field),
    )
    for _, color, dash, field in series:
        points = " ".join(
            f"{x_position(index):.1f},{y_position(getattr(result, field)):.1f}"
            for index, result in enumerate(results)
        )
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            f'stroke-width="2"{dash_attribute}/>'
        )
        for index, result in enumerate(results):
            parts.append(
                f'<circle cx="{x_position(index):.1f}" '
                f'cy="{y_position(getattr(result, field)):.1f}" '
                f'r="3" fill="{color}"/>'
            )


def write_svg(results, path=SVG_PATH):
    width = 1050
    height = 1000
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<title>Hash table search cost comparison</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="525" y="32" text-anchor="middle" '
        'font-family="sans-serif" font-size="20" font-weight="700">'
        "Separate chaining vs. linear probing</text>",
    ]

    _append_chart(
        parts,
        results,
        "Successful search",
        86,
        390,
        6,
        1,
        "chaining_success_measured",
        "chaining_success_theory",
        "linear_success_measured",
        "linear_success_theory",
    )
    _append_chart(
        parts,
        results,
        "Unsuccessful search (empty slots included)",
        550,
        850,
        55,
        10,
        "chaining_failure_measured",
        "chaining_failure_theory",
        "linear_failure_measured",
        "linear_failure_theory",
    )

    legend_y = 947
    legend_positions = (110, 340, 570, 790)
    legend_series = (
        ("Chaining measured", "#1769aa", ""),
        ("Chaining theory", "#1769aa", "7 5"),
        ("Linear measured", "#d05a00", ""),
        ("Linear theory", "#d05a00", "7 5"),
    )
    for (label, color, dash), x in zip(legend_series, legend_positions):
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<line x1="{x}" y1="{legend_y}" x2="{x + 25}" '
            f'y2="{legend_y}" stroke="{color}" stroke-width="2"'
            f'{dash_attribute}/>'
        )
        parts.append(
            f'<text x="{x + 32}" y="{legend_y + 4}" '
            'font-family="sans-serif" font-size="11">'
            f"{label}</text>"
        )

    parts.append("</svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main():
    results = run_experiments()
    write_csv(results)
    write_svg(results)

    for result in results:
        print(
            f"alpha={result.load_factor:.1f}: "
            f"chaining success={result.chaining_success_measured:.4f} "
            f"(theory {result.chaining_success_theory:.4f}), "
            f"failure={result.chaining_failure_measured:.4f} "
            f"(theory {result.chaining_failure_theory:.4f}); "
            f"linear success={result.linear_success_measured:.4f} "
            f"(theory {result.linear_success_theory:.4f}), "
            f"failure={result.linear_failure_measured:.4f} "
            f"(theory {result.linear_failure_theory:.4f})"
        )
    print(f"CSV: {CSV_PATH}")
    print(f"SVG: {SVG_PATH}")


if __name__ == "__main__":
    main()
