import csv
import os
import tempfile
import unittest
from pathlib import Path

from exercises import parse_event_with_critical, process_filtered
from parse_log import parse_event, process
from summary import summarize

ROOT = Path(__file__).resolve().parent.parent


class TestParseEvent(unittest.TestCase):
    def test_valid_warning_with_spaces(self) -> None:
        res = parse_event("2026-03-15 08:01:00| warning |W-01| Рост давления ")
        self.assertEqual(res, ("2026-03-15 08:01:00", "WARNING", "W-01", "Рост давления"))

    def test_message_with_pipe_preserved(self) -> None:
        res = parse_event("2026-03-15 08:02:00|ERROR|W-02|Нет связи | повтор через 5 с")
        self.assertEqual(res[3], "Нет связи | повтор через 5 с")

    def test_leap_year_2024_valid(self) -> None:
        res = parse_event("2024-02-29 08:01:00|INFO|W-01|Високосный год")
        self.assertEqual(res[0], "2024-02-29 08:01:00")

    def test_non_leap_year_2025_invalid(self) -> None:
        with self.assertRaisesRegex(ValueError, "неверное время"):
            parse_event("2025-02-29 08:01:00|INFO|W-01|Невисокосный год")

    def test_missing_leading_zero_in_date_invalid(self) -> None:
        with self.assertRaisesRegex(ValueError, "неверное время"):
            parse_event("2026-3-15 08:01:00|INFO|W-01|Нет ведущего нуля")

    def test_invalid_level(self) -> None:
        with self.assertRaisesRegex(ValueError, "неизвестный уровень"):
            parse_event("2026-03-15 08:05:00|DEBUG|W-01|Проверка")

    def test_invalid_well_code(self) -> None:
        with self.assertRaisesRegex(ValueError, "неверный код"):
            parse_event("2026-03-15 08:06:00|ERROR|W-2|Сбой")

    def test_empty_message(self) -> None:
        with self.assertRaisesRegex(ValueError, "пустое сообщение"):
            parse_event("2026-03-15 08:07:00|INFO|W-01|   ")

    def test_missing_fields(self) -> None:
        with self.assertRaisesRegex(ValueError, "не хватает полей"):
            parse_event("2026-03-15 08:08:00|ERROR|W-03")

    def test_first_error_priority(self) -> None:
        with self.assertRaisesRegex(ValueError, "неверное время"):
            parse_event("t|DEBUG|W-2|")


class TestProcessAndBalance(unittest.TestCase):
    def test_control_journal_balance_and_csv(self) -> None:
        orig_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                counts = process(ROOT / "events.log")
                self.assertEqual(
                    dict(counts),
                    {"total": 12, "blank": 1, "bad": 5, "skipped": 2, "saved": 4},
                )
                self.assertEqual(
                    counts["total"],
                    counts["blank"] + counts["bad"] + counts["skipped"] + counts["saved"],
                )
                with open("events.csv", encoding="utf-8-sig", newline="") as f:
                    rows = list(csv.reader(f, delimiter=";"))
                self.assertEqual(len(rows), 5)  # 1 header + 4 records
                self.assertEqual(rows[2][0], "3")
                self.assertEqual(rows[2][4], "Нет связи | повтор через 5 с")
                self.assertEqual(rows[3][0], "10")
                self.assertEqual(rows[3][4], 'Код 7; узел "А"')
                self.assertEqual(rows[-1][0], "12")
            finally:
                os.chdir(orig_cwd)

    def test_boundary_files(self) -> None:
        orig_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            os.chdir(tmp_path)
            try:
                empty_file = tmp_path / "empty.log"
                empty_file.write_text("", encoding="utf-8")
                c_empty = process(empty_file)
                self.assertEqual(dict(c_empty), {"total": 0, "blank": 0, "bad": 0, "skipped": 0, "saved": 0})
                with open("events.csv", encoding="utf-8-sig", newline="") as f:
                    self.assertEqual(len(list(csv.reader(f, delimiter=";"))), 1)

                spaces_file = tmp_path / "spaces.log"
                spaces_file.write_text("    ", encoding="utf-8")
                c_spaces = process(spaces_file)
                self.assertEqual(dict(c_spaces), {"total": 1, "blank": 1, "bad": 0, "skipped": 0, "saved": 0})

                single_file = tmp_path / "single.log"
                single_file.write_text("2026-03-15 09:00:00|ERROR|W-05|Отказ датчика", encoding="utf-8")
                c_single = process(single_file)
                self.assertEqual(dict(c_single), {"total": 1, "blank": 0, "bad": 0, "skipped": 0, "saved": 1})
            finally:
                os.chdir(orig_cwd)

    def test_critical_extension(self) -> None:
        counts, saved_lines, rejected = process_filtered(
            ROOT / "extra.log",
            target={"WARNING", "ERROR", "CRITICAL"},
            parser=parse_event_with_critical,
        )
        self.assertEqual(
            dict(counts),
            {"total": 14, "blank": 1, "bad": 6, "skipped": 2, "saved": 5},
        )
        self.assertIn(13, saved_lines)
        self.assertIn((14, "неверный код"), rejected)

    def test_summary_and_empty_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_csv = tmp_path / "summary.csv"
            stats = summarize(ROOT / "events.csv", out_csv)
            self.assertEqual(stats["W-01"], {"WARNING": 1, "ERROR": 1})
            self.assertEqual(stats["W-02"], {"WARNING": 0, "ERROR": 1})
            self.assertEqual(stats["W-03"], {"WARNING": 1, "ERROR": 0})
            total = sum(v["WARNING"] + v["ERROR"] for v in stats.values())
            self.assertEqual(total, 4)

            empty_in = tmp_path / "empty.csv"
            empty_out = tmp_path / "empty_summary.csv"
            empty_in.write_text("line;time;level;well;message\n", encoding="utf-8-sig")
            self.assertEqual(summarize(empty_in, empty_out), {})


if __name__ == "__main__":
    unittest.main()
