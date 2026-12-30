# Проверка кандидатов
import csv
import datetime as dt
import json
import os
import pandas as pd, market_data as md, config as C

CAND_PATH = "data/scanner_candidates.csv"
SIGNALS_PATH = "data/signals.csv"
EVENTS_PATH = "data/last_run.json"

def load_events():
    if os.path.exists(EVENTS_PATH):
        try:
            with open(EVENTS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            data.setdefault("verdicts", [])
            data.setdefault("fills", [])
            return data
        except Exception:
            pass
    return {"date": dt.datetime.now(dt.timezone.utc).date().isoformat(),
            "universe": 0, "candidates": [], "verdicts": [], "fills": []}

def save_events(events):
    with open(EVENTS_PATH, "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False)

def main():
    events = load_events()
    ex = md.get_exchange()
    now_ms = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    cand = pd.read_csv(CAND_PATH)
    if cand.empty:
        print("Проверяю 0 кандидатов:")
        save_events(events)
        return
    latest = cand.sort_values("date").groupby("symbol", as_index=False).last()
    syms = ", ".join(latest["symbol"])
    print(f"Проверяю {len(latest)} кандидатов: {syms}")
    remove_symbols = []
    for _, row in latest.iterrows():
        day_open = int(dt.datetime.fromisoformat(row["date"])
                       .replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
        verdict = None
        for c in md.fetch_ohlcv(ex, row["symbol"], C.TIMEFRAME, 10):
            if c[0] == day_open and c[0] + 24 * 3600 * 1000 <= now_ms:
                verdict = c[4]
        if verdict is None:
            print(f"{row['symbol']}: свеча за {row['date']} ещё не закрылась — ждём")
        elif verdict > row["ceiling"]:
            print(f"ПРОБОЙ {row['symbol']}: close {verdict} > ceiling {row['ceiling']} — пишем в signals.csv")
            events["verdicts"].append(
                f"{row['symbol']}: ПРОБОЙ (свеча {row['date']}, close {verdict} > {row['ceiling']})")
            remove_symbols.append(row["symbol"])
            with open(SIGNALS_PATH, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow([row["date"], row["symbol"], row["ceiling"], verdict,
                                        "", "", "", "", ""])
        else:
            print(f"{row['symbol']}: свеча {row['date']} закрылась под потолком — кандидат снят")
            events["verdicts"].append(
                f"{row['symbol']}: снят (свеча {row['date']} закрылась под потолком)")
            remove_symbols.append(row["symbol"])

    if remove_symbols:
        kept = cand[~cand["symbol"].isin(remove_symbols)]
        kept.to_csv(CAND_PATH, index=False)
        removed = ", ".join(remove_symbols)
        print(f"Удалил из наблюдения: {removed}")

    save_events(events)

if __name__ == "__main__":
    main()
