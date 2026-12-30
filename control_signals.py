# Контроль сигналов: дозаполняет price_Nd в signals.csv
import datetime as dt
import json, os
import pandas as pd
import market_data as md
import config as C

PATH = "data/signals.csv"
HORIZONS = [("price_1d", 1), ("price_3d", 3), ("price_7d", 7), ("price_14d", 14)]
EVENTS = "data/last_run.json"

def load_events():
    if os.path.exists(EVENTS):
        return json.load(open(EVENTS, encoding="utf-8"))
    return {"date": dt.datetime.now(dt.timezone.utc).date().isoformat(),
            "universe": None, "candidates": [], "verdicts": [], "fills": []}

def save_events(events):
    with open(EVENTS, "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False)

def main():
    ex = md.get_exchange()
    now_ms = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    sig = pd.read_csv(PATH)
    events = load_events()
    changed = False
    for i, row in sig.iterrows():
        base = dt.datetime.fromisoformat(row["date_signal"]).replace(tzinfo=dt.timezone.utc)
        for col, n in HORIZONS:
            if pd.notna(row[col]):
                continue
            target = base + dt.timedelta(days=n)
            t_ms = int(target.timestamp() * 1000)
            for c in md.fetch_ohlcv(ex, row["symbol"], C.TIMEFRAME, 30):
                if c[0] == t_ms and c[0] + 24 * 3600 * 1000 <= now_ms:
                    sig.at[i, col] = c[4]
                    line = f"{row['symbol']} {col}={c[4]}"
                    print(f"{row['symbol']} {col}: закрытие свечи {target.date()} = {c[4]}")
                    events["fills"].append(line)
                    changed = True
                    break
            else:
                if t_ms < now_ms:
                    print(f"{row['symbol']} {col}: свеча {target.date()} ещё не закрылась")
    if changed:
        sig.to_csv(PATH, index=False)
        print("Файл обновлён")
    save_events(events)

if __name__ == "__main__":
    main()
