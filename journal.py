import json, csv, os

data = json.load(open("data/last_run.json", encoding="utf-8"))
day = data["date"]

PATH = "data/journal.csv"
if os.path.exists(PATH):
    with open(PATH, newline="", encoding="utf-8") as f:
        if any(r and r[0] == day for r in csv.reader(f)):
            print(f"Запись за {day} уже есть — journal не дублируем")
            raise SystemExit

parts = []
if data["candidates"]:
    parts.append("кандидаты: " + ", ".join(data["candidates"]))
parts += data.get("verdicts", []) + data.get("fills", [])
note = "автозапуск; " + "; ".join(parts) if parts else "автозапуск"

row = [day, str(data["universe"]), str(len(data["candidates"])), ";".join(data["candidates"]), note]
with open(PATH, "a", newline="", encoding="utf-8") as f:
    csv.writer(f).writerow(row)
print("journal:", row)