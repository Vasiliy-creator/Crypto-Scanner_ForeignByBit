import subprocess, sys, csv, os
import datetime as dt

JOURNAL = "data/journal.csv"
today = dt.datetime.now(dt.timezone.utc).date().isoformat()
rows = []
if os.path.exists(JOURNAL):
    with open(JOURNAL, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.reader(f) if r]
if any(r and r[0] == today for r in rows):
    print(f"Сегодня ({today}) уже запускались — выходим")
    sys.exit(0)

for script in ["scanner.py", "check_candidates.py", "control_signals.py", "journal.py"]:
    print(f"\n=== {script} ===")
    subprocess.run([sys.executable, script], check=True)