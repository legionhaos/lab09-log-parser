"""Автоматизированная демонстрация и проверка упражнений № 2, 4, 5, 6, 8А и 8Б."""

import csv
import os
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from parse_log import FMT, parse_event, process
from summary import summarize


def parse_event_with_critical(line: str) -> tuple[str, str, str, str]:
    """Расширенная версия parse_event для упражнения № 6 (уровень CRITICAL)."""
    parts = line.split("|", 3)
    if len(parts) != 4:
        raise ValueError("не хватает полей")
    stamp, level, well, message = (x.strip() for x in parts)
    level = level.upper()

    try:
        dt = datetime.strptime(stamp, FMT)
    except ValueError:
        raise ValueError("неверное время") from None
    if dt.isoformat(sep=" ") != stamp:
        raise ValueError("неверное время")
    if level not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("неизвестный уровень")
    digits = well[2:]
    if not (
        well.startswith("W-")
        and len(digits) == 2
        and digits.isascii()
        and digits.isdigit()
    ):
        raise ValueError("неверный код")
    if not message:
        raise ValueError("пустое сообщение")
    return stamp, level, well, message


def process_filtered(
    path: Path,
    target: set[str],
    well_filter: set[str] | None = None,
    parser=parse_event,
) -> tuple[Counter, list[int], list[tuple[int, str]]]:
    """Потоковая обработка с настраиваемым фильтром без изменения корневых CSV."""
    counts = Counter(total=0, blank=0, bad=0, skipped=0, saved=0)
    saved_lines: list[int] = []
    rejected_lines: list[tuple[int, str]] = []
    with path.open("r", encoding="utf-8-sig") as source:
        for number, raw in enumerate(source, start=1):
            counts["total"] += 1
            line = raw.rstrip("\r\n")
            if not line.strip():
                counts["blank"] += 1
                continue
            try:
                event = parser(line)
            except ValueError as exc:
                counts["bad"] += 1
                rejected_lines.append((number, str(exc)))
                continue
            if event[1] not in target:
                counts["skipped"] += 1
                continue
            if well_filter is not None and event[2] not in well_filter:
                counts["skipped"] += 1
                continue
            counts["saved"] += 1
            saved_lines.append(number)
    return counts, saved_lines, rejected_lines


def run_exercise_2() -> None:
    print("=== Упражнение № 2: Проверка parse_event ===")
    cases = [
        ("Уровень с пробелами", "2026-03-15 08:01:00| warning |W-01|Рост давления"),
        ("29 февраля 2024 (високосный)", "2024-02-29 08:01:00| warning |W-01|Рост давления"),
        ("29 февраля 2025 (невисокосный)", "2025-02-29 08:01:00| warning |W-01|Рост давления"),
        ("Неверный код W-1", "2026-03-15 08:01:00| warning |W-1|Рост давления"),
    ]
    for label, sample in cases:
        try:
            res = parse_event(sample)
            print(f"  {label}: {res}")
        except ValueError as exc:
            print(f"  {label}: ValueError('{exc}')")


def run_exercise_4() -> None:
    print("\n=== Упражнение № 4: Настройка фильтра ===")
    log_path = Path("events.log")

    c1, lines1, _ = process_filtered(log_path, target={"ERROR"})
    print(f"  Только ERROR: {dict(c1)}, строки={lines1}")

    c2, lines2, _ = process_filtered(log_path, target={"ERROR"}, well_filter={"W-01"})
    print(f"  ERROR + W-01: {dict(c2)}, строки={lines2}")


def run_exercise_5() -> None:
    print("\n=== Упражнение № 5: Граничные случаи ===")
    orig_cwd = Path.cwd()
    cases = [
        ("Пустой файл", ""),
        ("Одна строка из пробелов", "     "),
        ("Один ERROR без \\n в конце", "2026-03-15 09:00:00|ERROR|W-05|Отказ датчика"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        os.chdir(tmp_path)
        try:
            for idx, (label, content) in enumerate(cases, start=1):
                sample = tmp_path / f"case_{idx}.log"
                sample.write_text(content, encoding="utf-8")
                counts = process(sample)
                with open("events.csv", encoding="utf-8-sig", newline="") as f:
                    ev_rows = list(csv.reader(f, delimiter=";"))
                with open("rejects.csv", encoding="utf-8-sig", newline="") as f:
                    rj_rows = list(csv.reader(f, delimiter=";"))
                print(
                    f"  {label}: {dict(counts)} | "
                    f"строк в events.csv={len(ev_rows)}, rejects.csv={len(rj_rows)}"
                )
        finally:
            os.chdir(orig_cwd)


def run_exercise_6() -> None:
    print("\n=== Упражнение № 6: Расширение формата (CRITICAL) ===")
    extra_path = Path("extra.log")
    counts, saved_lines, rejected = process_filtered(
        extra_path,
        target={"WARNING", "ERROR", "CRITICAL"},
        parser=parse_event_with_critical,
    )
    print(f"  Счётчики extra.log: {dict(counts)}")
    print(f"  Сохранённые строки: {saved_lines}")
    print(f"  Отклонённые строки: {rejected}")


def run_exercise_8a_empty() -> None:
    print("\n=== Упражнение № 8А: Проверка summary.py на пустом CSV (только заголовок) ===")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        empty_events = tmp_path / "empty_events.csv"
        empty_summary = tmp_path / "empty_summary.csv"
        empty_events.write_text("line;time;level;well;message\n", encoding="utf-8-sig")
        summarize(empty_events, empty_summary)


def run_exercise_8b_large() -> None:
    print("\n=== Упражнение № 8Б: Обработка большого журнала (5000 копий) ===")
    orig_cwd = Path.cwd()
    block = Path("events.log").read_text(encoding="utf-8") + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        big_log = tmp_path / "repeat.log"
        with big_log.open("w", encoding="utf-8") as dst:
            for _ in range(5000):
                dst.write(block)
        os.chdir(tmp_path)
        try:
            counts = process(big_log)
            last_line = None
            saved_rows = 0
            with open("events.csv", encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f, delimiter=";")
                next(reader)
                for row in reader:
                    saved_rows += 1
                    last_line = row[0]
            print(f"  Счётчики repeat.log: {dict(counts)}")
            print(f"  Записей в events.csv (без заголовка): {saved_rows}")
            print(f"  Номер последнего сохранённого события: {last_line}")
        finally:
            os.chdir(orig_cwd)


if __name__ == "__main__":
    run_exercise_2()
    run_exercise_4()
    run_exercise_5()
    run_exercise_6()
    run_exercise_8a_empty()
    run_exercise_8b_large()
