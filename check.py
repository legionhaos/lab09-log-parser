import csv

with open("events.csv", encoding="utf-8-sig", newline="") as f:
    reader = csv.reader(f, delimiter=";")
    header = next(reader)
    assert header == ["line", "time", "level", "well", "message"]
    last_line = None
    for row in reader:
        assert len(row) == 5
        if row[0] == "3":
            assert row[4] == "Нет связи | повтор через 5 с"
        if row[0] == "10":
            assert row[4] == 'Код 7; узел "А"'
        last_line = row[0]
        print(row[0], row[4])
    assert last_line == "12"
    print("Последняя запись: строка", last_line)
