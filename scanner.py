# -*- coding: utf-8 -*-
# Ежедневный скан: ищет текущие консолидации во всей вселенной Bybit.
# Каждая монета печатается ОДИН раз - с самой длинной текущей консолидацией.
import csv, os, logging, json, datetime as dt
import config as C
import market_data as md

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
log = logging.getLogger("scanner")

def main():
    now = dt.datetime.now(dt.timezone.utc)
    log.info("Сканер запущен: %s", now.strftime("%Y-%m-%d %H:%M"))
    ex = md.get_exchange()
    universe = md.fetch_universe(ex, C.QUOTE, C.MIN_QUOTE_VOLUME_USD, C.STABLECOINS)
    log.info("Вселенная: %d пар", len(universe))

    candidates = []
    for symbol in universe:
        candles = md.fetch_ohlcv(ex, symbol, C.TIMEFRAME, 30)
        if len(candles) < C.SCAN_MIN_CONS_DAYS + 2:
            continue
        run, ceiling = md.recent_consolidation(candles, C.SCAN_CONS_PCT)
        if run < C.SCAN_MIN_CONS_DAYS:
            continue
        last_close = candles[-1][4]
        dist = (ceiling / last_close - 1) * 100 if ceiling else None
        if dist is not None and dist <= C.SCAN_APPROACH_PCT:
            candidates.append({"symbol": symbol, "cons_days": run,
                               "ceiling": ceiling, "dist_pct": round(dist, 2)})
        else:
            log.info("%s: консолидация %d дн., до верха зоны %.2f%% - не кандидат",
                     symbol, run, dist if dist is not None else -1)

    print(f"\nСканер запущен: {now.strftime('%Y-%m-%d %H:%M')}, вселенная: {len(universe)} пар")
    if not candidates:
        print("Кандидатов нет - это норма, паттерн встречается не каждый день.")
    else:
        print(f"Найдено кандидатов: {len(candidates)}")
        for r in sorted(candidates, key=lambda x: x["dist_pct"]):
            print(f"  {r['symbol']}: консолидация {r['cons_days']} дн., "
                  f"верх зоны {r['ceiling']}, до пробоя {r['dist_pct']}%")

    os.makedirs(C.DATA_DIR, exist_ok=True)
    path = os.path.join(C.DATA_DIR, "scanner_candidates.csv")
    today = now.strftime("%Y-%m-%d")
    new_rows = [{"date": today, **r} for r in candidates]
    old_rows = []
    if os.path.exists(path):
        with open(path, newline="") as f:
            old_rows = [row for row in csv.DictReader(f) if row["date"] != today]

    combined = old_rows + new_rows
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "symbol", "cons_days", "ceiling", "dist_pct"])
        w.writeheader()
        w.writerows(combined)

    # with open(path, "w", newline="") as f:
    #     w = csv.DictWriter(f, fieldnames=["date", "symbol", "cons_days", "ceiling", "dist_pct"])
    #     w.writeheader()
    #     for r in candidates:
    #         w.writerow({"date": now.strftime("%Y-%m-%d"), **r})

    if candidates:
        msg = "Кандидаты {}:\n".format(now.strftime("%d.%m")) + \
              "\n".join(f"{r['symbol']}: {r['cons_days']} дн., до пробоя {r['dist_pct']}%" for r in candidates)
        md.send_telegram(C.TELEGRAM_TOKEN, C.TELEGRAM_CHAT_ID, msg)

    # События дня для конвейера: journal.py прочитает и запишет строку дня
    events = {
        "date": today,
        "universe": len(universe),
        "candidates": [r["symbol"] for r in candidates],
        "verdicts": [],
        "fills": [],
    }
    with open(os.path.join(C.DATA_DIR, "last_run.json"), "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False)

if __name__ == "__main__":
    main()
