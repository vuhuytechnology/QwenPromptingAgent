"""Kiểm số đo và kiểm soát việc lộ nhãn, không tải model."""

import unittest

from scripts.inference.e00 import AREA, messages, percentile, read_json, settings, summaries


class TestE00(unittest.TestCase):
    def test_linear_percentiles(self) -> None:
        self.assertEqual(percentile([20, 0, 10, 30], 0.95), 28.5)
        self.assertEqual(percentile([1], 0.50), 1)
        with self.assertRaises(ValueError):
            percentile([], 0.50)

    def test_development_inputs(self) -> None:
        pilot, decoding, _, _ = settings()
        cases = read_json(AREA / "development.json")["cases"]
        self.assertEqual(len({c["id"] for c in cases}), 8)
        self.assertEqual({c["language"] for c in cases}, {"vi", "en"})
        self.assertNotIn("marketing", {c["domain"] for c in cases})
        self.assertEqual(decoding["max_input_tokens"] + decoding["max_new_tokens"], 1024)
        for case in cases:
            turns = messages(pilot["system_prompt"], case["prompt"])
            self.assertEqual(
                turns,
                [
                    {"role": "system", "content": pilot["system_prompt"]},
                    {"role": "user", "content": case["prompt"]},
                ],
            )

    def test_summary_does_not_count_repeats_as_cases(self) -> None:
        base = dict(
            case_id="x",
            input_tokens=20,
            new_tokens=5,
            generate_ms=100,
            total_ms=105,
            allocated_mib=100,
            reserved_mib=120,
            stop="eos",
            tokens_sha256="one",
        )
        rows = [base, dict(base, generate_ms=400, tokens_sha256="two", stop="length")]
        metric = summaries(rows)
        self.assertEqual(metric["n_cases"], 1)
        self.assertEqual(metric["n_requests"], 2)
        self.assertEqual(metric["generate_ms"]["p50"], 250)
        self.assertEqual(metric["tokens_per_second"], 20)
        self.assertEqual(metric["cases_with_stable_ids"], 0)
        self.assertEqual(metric["length_stops"], 1)
