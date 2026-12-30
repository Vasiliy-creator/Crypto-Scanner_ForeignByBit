# -*- coding: utf-8 -*-
# Бэктест паттерна "консолидация -> пробой" по всей вселенной Bybit с делением train/test.
import csv, os, logging
import config as C
import market_data as md

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
log = logging.getLogger("backtest")

HORIZONS = C.HORIZONS

def main():
    os.makedirs(C.DATA_DIR, exist_ok=True)
    ex = md.get_exchange()
    universe = md.fetch_universe(ex, C.QUOTE, C.MIN_QUOTE_VOLUME_USD, C.STABLECOINS)
    log.info("Вселенная: %d пар", len(universe))

    trades = []  # строки журнала
    for symbol in universe:
        candles = md.fetch_ohlcv(ex, symbol, C.TIMEFRAME, C.LOOKBACK_DAYS)
        if len(candles) < C.MIN_HISTORY_DAYS:
            log.info("%s: истории только %d дн. (<%d) - пропускаю", symbol, len(candles), C.MIN_HISTORY_DAYS)
            continue
        o = [x[1] for x in candles]; h = [x[2] for x in candles]
        l = [x[3] for x in candles]; c = [x[4] for x in candles]
        cutoff = int(len(candles) * C.TRAIN_FRACTION)
        import datetime as dt
        d_train = dt.datetime.utcfromtimestamp(candles[cutoff][0] / 1000).strftime("%Y-%m-%d")
        log.info("%s: свечей %d; train до %s", symbol, len(candles), d_train)
        for cons_days in C.GRID_CONS_DAYS:
            for cons_pct in C.GRID_CONS_PCT:
                for bo in C.GRID_BREAKOUT_PCT:
                    for idx in md.find_patterns_full(o, c, h, l, cons_days, cons_pct, bo):
                        res = md.simulate_trade(candles, idx, HORIZONS, C.COST_PCT)
                        trades.append({
                            "symbol": symbol,
                            "split": "train" if idx < cutoff else "test",
                            "date": dt.datetime.utcfromtimestamp(candles[idx][0] / 1000).strftime("%Y-%m-%d"),
                            "cons_days": cons_days, "cons_pct": cons_pct, "breakout_pct": bo,
                            **res,
                        })

    if not trades:
        log.info("Сделок нет - проверьте фильтры вселенной (этапы 1-3 в логе выше).")
        return
    log.info("Всего сделок: %d", len(trades))

    cols = ["symbol", "split", "date", "cons_days", "cons_pct", "breakout_pct",
            "max_drawdown_pct", "pnl_1d_pct", "pnl_3d_pct", "pnl_7d_pct", "pnl_14d_pct"]
    with open(os.path.join(C.DATA_DIR, "backtest_trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(trades)

    # свёртка
    groups = {}
    for t in trades:
        key = (t["symbol"], t["split"], t["cons_days"], t["cons_pct"], t["breakout_pct"])
        groups.setdefault(key, []).append(t)
    summary = []
    for (sym, split, cd, cp, bo), rows in groups.items():
        row = {"symbol": sym, "split": split, "cons_days": cd, "cons_pct": cp,
               "breakout_pct": bo, "n_trades": len(rows)}
        for hzn in HORIZONS:
            vals = [r[f"pnl_{hzn}d_pct"] for r in rows if r[f"pnl_{hzn}d_pct"] is not None]
            row[f"winrate_{hzn}d_pct"] = round(100 * sum(v > 0 for v in vals) / len(vals), 1) if vals else None
            row[f"avg_pnl_{hzn}d_pct"] = round(sum(vals) / len(vals), 3) if vals else None
        dds = [r["max_drawdown_pct"] for r in rows]
        row["avg_max_drawdown_pct"] = round(sum(dds) / len(dds), 2)
        summary.append(row)
    with open(os.path.join(C.DATA_DIR, "backtest_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)

    # топ-K по train и их проверка на test
    key_metric = C.RANK_BY
    train_rows = [s for s in summary if s["split"] == "train" and s["n_trades"] >= C.MIN_TRADES]
    train_rows.sort(key=lambda r: r.get(key_metric) or -1e9, reverse=True)
    print(f"\nТоп-{C.TOP_K} наборов по train ({key_metric}, минимум {C.MIN_TRADES} сделок) и их проверка на test:")
    for r in train_rows[:C.TOP_K]:
        test = [s for s in summary if s["split"] == "test" and
                (s["symbol"], s["cons_days"], s["cons_pct"], s["breakout_pct"]) ==
                (r["symbol"], r["cons_days"], r["cons_pct"], r["breakout_pct"])]
        t = test[0] if test else None
        if t:
            print(f"  {r['symbol']} cons_days={r['cons_days']} cons_pct={r['cons_pct']} "
                  f"breakout_pct={r['breakout_pct']} | train: {r['n_trades']} сделок, "
                  f"{key_metric}={r[key_metric]}% | test: сделок {t['n_trades']}, "
                  f"avg_pnl_3d={t.get('avg_pnl_3d_pct')}, winrate_3d={t.get('winrate_3d_pct')}%")
        else:
            print(f"  {r['symbol']} cons_days={r['cons_days']} cons_pct={r['cons_pct']} "
                  f"breakout_pct={r['breakout_pct']} | train: {r['n_trades']} сделок, "
                  f"{key_metric}={r[key_metric]}% | test: сделок нет")
    print(f"\nФайлы: {C.DATA_DIR}/backtest_trades.csv, {C.DATA_DIR}/backtest_summary.csv")

if __name__ == "__main__":
    main()
