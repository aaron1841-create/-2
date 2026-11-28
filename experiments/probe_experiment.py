"""Measure separate-chaining search probes at several load factors."""

import csv
import random
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable  # noqa: E402


SEED = 2026
CAPACITY = 20_000
SAMPLES_PER_SEARCH = 50_000
LOAD_FACTORS = (0.25, 0.5, 1, 2, 4)
OUTPUT_DIRECTORY = Path(__file__).resolve().parent
CSV_PATH = OUTPUT_DIRECTORY / "probe_results.csv"
SVG_PATH = OUTPUT_DIRECTORY / "probe_results.svg"


class ExperimentResult(NamedTuple):
    load_factor: float
    capacity: int
    entries: int
    samples_per_search: int
    successful_measured: float
    successful_theory: float
    unsuccessful_measured: float
    unsuccessful_theory: float


class FixedCapacityHashTable(HashTable):
    """Keep the bucket count fixed and record nodes visited by each lookup."""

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


def run_experiments():
    results = []

    for load_factor in LOAD_FACTORS:
        entry_count = int(CAPACITY * load_factor)
        table = FixedCapacityHashTable(CAPACITY)
        key_rng = random.Random(SEED)

        keys = []
        for index in range(entry_count):
            key = f"key-{index:08d}-{key_rng.getrandbits(64):016x}"
            keys.append(key)
            table.put(key, index)

        if table.capacity != CAPACITY or table.size != entry_count:
            raise RuntimeError("실험 테이블의 용량 또는 항목 수가 예상과 다릅니다")

        query_rng = random.Random(SEED + 1)
        successful_probe_total = 0
        unsuccessful_probe_total = 0

        for sample_index in range(SAMPLES_PER_SEARCH):
            key_index = query_rng.randrange(entry_count)
            if table.get(keys[key_index]) != key_index:
                raise RuntimeError("성공 탐색에서 삽입된 항목을 찾지 못했습니다")
            successful_probe_total += table.last_probe_count

            missing_key = (
                f"missing-{sample_index:08d}-{query_rng.getrandbits(64):016x}"
            )
            if table.get(missing_key) is not None:
                raise RuntimeError("실패 탐색 키가 테이블에 존재합니다")
            unsuccessful_probe_total += table.last_probe_count

        actual_load_factor = table.size / table.capacity
        results.append(
            ExperimentResult(
                load_factor=actual_load_factor,
                capacity=table.capacity,
                entries=table.size,
                samples_per_search=SAMPLES_PER_SEARCH,
                successful_measured=successful_probe_total / SAMPLES_PER_SEARCH,
                successful_theory=1 + actual_load_factor / 2,
                unsuccessful_measured=unsuccessful_probe_total / SAMPLES_PER_SEARCH,
                unsuccessful_theory=actual_load_factor,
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
                "successful_measured",
                "successful_theory",
                "unsuccessful_measured",
                "unsuccessful_theory",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.load_factor:.2f}",
                    result.capacity,
                    result.entries,
                    result.samples_per_search,
                    f"{result.successful_measured:.6f}",
                    f"{result.successful_theory:.6f}",
                    f"{result.unsuccessful_measured:.6f}",
                    f"{result.unsuccessful_theory:.6f}",
                )
            )


def write_svg(results, path=SVG_PATH):
    width = 900
    height = 540
    left = 82
    right = 840
    top = 48
    bottom = 410
    max_probes = 4.5
    chart_height = bottom - top
    chart_width = right - left

    def x_position(index):
        return left + chart_width * index / (len(results) - 1)

    def y_position(value):
        return bottom - chart_height * value / max_probes

    series = (
        ("Successful measured", "#1769aa", "", "successful_measured"),
        ("Successful theory: 1 + alpha/2", "#1769aa", "7 5", "successful_theory"),
        ("Unsuccessful measured", "#d05a00", "", "unsuccessful_measured"),
        ("Unsuccessful theory: alpha", "#d05a00", "7 5", "unsuccessful_theory"),
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<title>Average hash-table search probes by load factor</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="450" y="27" text-anchor="middle" '
        'font-family="sans-serif" font-size="18">'
        "Average search probes by load factor</text>",
    ]

    for tick in range(10):
        value = tick * 0.5
        y = y_position(value)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" '
            'stroke="#dddddd"/>'
        )
        parts.append(
            f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" '
            'font-family="sans-serif" font-size="12">'
            f"{value:.1f}</text>"
        )

    parts.extend(
        (
            f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" '
            'stroke="#333333"/>',
            f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" '
            'stroke="#333333"/>',
            f'<text x="{(left + right) / 2:.1f}" y="455" text-anchor="middle" '
            'font-family="sans-serif" font-size="14">Load factor (alpha)</text>',
            f'<text x="22" y="{(top + bottom) / 2:.1f}" text-anchor="middle" '
            'font-family="sans-serif" font-size="14" '
            f'transform="rotate(-90 22 {(top + bottom) / 2:.1f})">'
            "Average nodes visited</text>",
        )
    )

    for index, result in enumerate(results):
        x = x_position(index)
        parts.append(
            f'<text x="{x:.1f}" y="{bottom + 22}" text-anchor="middle" '
            'font-family="sans-serif" font-size="12">'
            f"{result.load_factor:g}</text>"
        )

    for label, color, dash, field in series:
        values = [getattr(result, field) for result in results]
        points = " ".join(
            f"{x_position(index):.1f},{y_position(value):.1f}"
            for index, value in enumerate(values)
        )
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            f'stroke-width="2"{dash_attribute}/>'
        )
        for index, value in enumerate(values):
            parts.append(
                f'<circle cx="{x_position(index):.1f}" '
                f'cy="{y_position(value):.1f}" r="3.5" fill="{color}"/>'
            )

    legend_y = 490
    legend_positions = (110, 300, 520, 705)
    for (label, color, dash, _), x in zip(series, legend_positions):
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<line x1="{x}" y1="{legend_y}" x2="{x + 25}" y2="{legend_y}" '
            f'stroke="{color}" stroke-width="2"{dash_attribute}/>'
        )
        parts.append(
            f'<text x="{x + 31}" y="{legend_y + 4}" '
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
            f"alpha={result.load_factor:g}: "
            f"successful={result.successful_measured:.4f} "
            f"(theory {result.successful_theory:.4f}), "
            f"unsuccessful={result.unsuccessful_measured:.4f} "
            f"(theory {result.unsuccessful_theory:.4f})"
        )
    print(f"CSV: {CSV_PATH}")
    print(f"SVG: {SVG_PATH}")


if __name__ == "__main__":
    main()
