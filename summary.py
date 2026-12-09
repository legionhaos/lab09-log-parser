import csv
from collections import defaultdict
from pathlib import Path


def summarize(
    source_path: Path = Path("events.csv"),
    output_path: Path = Path("summary.csv"),
) -> dict[str, dict[str, int]]:
    stats: dict[str, dict[str, int]] = defaultdict(lambda: {"WARNING": 0, "ERROR": 0})
    with source_path.open("r", encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src, delimiter=";")
        for row in reader:
            well = row["well"]
            level = row["level"]
            if level in ("WARNING", "ERROR"):
                stats[well][level] += 1

    if not stats:
        print("Нет событий")
        with output_path.open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out, delimiter=";")
            writer.writerow(["well", "WARNING", "ERROR", "total"])
        return {}

    sorted_wells = sorted(stats.keys())
    grand_warning = 0
    grand_error = 0
    grand_total = 0

    with output_path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, delimiter=";")
        writer.writerow(["well", "WARNING", "ERROR", "total"])
        for well in sorted_wells:
            warn_cnt = stats[well]["WARNING"]
            err_cnt = stats[well]["ERROR"]
            total_cnt = warn_cnt + err_cnt
            grand_warning += warn_cnt
            grand_error += err_cnt
            grand_total += total_cnt
            writer.writerow([well, warn_cnt, err_cnt, total_cnt])
            print(f"{well}: WARNING={warn_cnt}, ERROR={err_cnt}, total={total_cnt}")

    max_well = max(
        sorted_wells,
        key=lambda w: stats[w]["WARNING"] + stats[w]["ERROR"],
    )
    max_total = stats[max_well]["WARNING"] + stats[max_well]["ERROR"]
    print(f"Итого: WARNING={grand_warning}, ERROR={grand_error}, total={grand_total}")
    print(f"Максимум событий: {max_well} ({max_total})")
    return dict(stats)


if __name__ == "__main__":
    summarize()
