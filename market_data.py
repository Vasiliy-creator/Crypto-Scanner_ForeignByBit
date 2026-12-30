# -*- coding: utf-8 -*-
# Общая логика данных: вселенная пар, загрузка свечей, детектор паттерна, симуляция сделки.
import time, logging
import ccxt

log = logging.getLogger("crypto_v2")

def get_exchange():
    return getattr(ccxt, __import__("config").EXCHANGE_ID)({"enableRateLimit": True})

# ---------- вселенная пар ----------

def _volume_usd(ticker):
    v = ticker.get("quoteVolume")
    if v is None:
        info = ticker.get("info") or {}
        v = info.get("turnover24h")
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0

def build_universe(markets, tickers, quote, min_volume, stablecoins):
    """Чистая функция фильтра: принимает словари рынков и тикеров, возвращает список символов.
    Позволяет тестировать логику фильтров без сети."""
    quote = quote.upper()
    stage1 = [s for s, m in markets.items()
              if m.get("spot") and m.get("active") and s.endswith("/" + quote)]
    stage2 = [s for s in stage1 if s.split("/")[0].upper() not in stablecoins]
    universe = [s for s in stage2 if _volume_usd(tickers.get(s, {})) >= min_volume]
    log.info("Этап 1: активных пар %s/%s: %d", quote, quote, len(stage1))
    log.info("Этап 2: после исключения стейблкоинов: %d", len(stage2))
    log.info("Этап 3: после фильтра по обороту >= %s$: %d", f"{min_volume:,}", len(universe))
    return sorted(universe)

# def fetch_universe(exchange, quote, min_volume, stablecoins):
#     exchange.load_markets()
#     markets = {s: m for s, m in exchange.markets.items()}
#     tickers = exchange.fetch_tickers() or {}
#     return build_universe(markets, tickers, quote, min_volume, stablecoins)

def fetch_universe(ex, quote, min_quote_volume_usd, stablecoins):
    """Активные спот-пары */{quote} с суточным оборотом не ниже порога.

    Оборот берётся из fetch_tickers (свежие данные биржи): у Bybit это
    поле turnover24h в сыром ответе, ccxt обычно маппит его в quoteVolume.
    Если тикеры недоступны, пробуем те же поля из load_markets.
    Возвращает список символов, например ['BTC/USDT', 'ETH/USDT', ...].
    """
    stablecoins = {s.upper() for s in stablecoins}

    def _num(value):
        try:
            f = float(value)
            return f if f > 0 else None
        except (TypeError, ValueError):
            return None

    # --- сбор оборотов ---
    vols = {}
    try:
    #     tickers = ex.fetch_tickers()
    #     log.info("Тикеры получены: %d шт.", len(tickers))
        try:
            tickers = ex.fetch_tickers(params={"type": "spot"})
            log.info("Тикеры (спот) получены: %d шт.", len(tickers))
        except Exception:
            tickers = ex.fetch_tickers()
            log.info("Тикеры (общие) получены: %d шт.", len(tickers))
        for sym, t in tickers.items():
            qv = _num(t.get("quoteVolume"))
            if qv is None:
                info = t.get("info") or {}
                for key in ("turnover24h", "turnover_24h", "quoteVolume",
                            "volume24h", "vol24h", "turnover"):
                    qv = _num(info.get(key))
                    if qv is not None:
                        break
            if qv is not None:
                vols[sym] = qv
    except Exception as e:
        log.warning("fetch_tickers не удался (%s) -- пробуем поля из load_markets", e)

    for sym, m in (ex.markets or {}).items():
        if sym in vols:
            continue
        qv = _num(m.get("quoteVolume"))
        if qv is None:
            info = m.get("info") or {}
            for key in ("turnover24h", "turnover_24h", "quoteVolume",
                        "volume24h", "vol24h", "turnover"):
                qv = _num(info.get(key))
                if qv is not None:
                    break
        if qv is not None:
            vols[sym] = qv

    log.info("Оборот известен для %d пар из %d", len(vols), len(ex.symbols or {}))

    # --- этап 1: активные спот-пары с нужной квотой ---
    active = []
    for sym, m in (ex.markets or {}).items():
        if not m.get("spot", False):
            continue
        if (m.get("quote") or "").upper() != quote.upper():
            continue
        if m.get("active") is False:
            continue
        active.append(sym)
    log.info("Этап 1: активных спот-пар */%s: %d", quote.upper(), len(active))

    # --- этап 2: исключаем стейблкоины ---
    no_stable = [s for s in active
                 if s.split("/")[0].upper() not in stablecoins]
    log.info("Этап 2: после исключения стейблкоинов: %d", len(no_stable))

    # --- этап 3: фильтр по обороту ---
    universe, no_volume = [], 0
    for sym in no_stable:
        vol = vols.get(sym)
        if vol is None:
            no_volume += 1
            continue
        if vol >= min_quote_volume_usd:
            universe.append(sym)
    log.info("Этап 3: после фильтра по обороту >= %s$: %d (без оборота: %d)",
             f"{min_quote_volume_usd:,}", len(universe), no_volume)

    # --- контрольные монеты: сразу видно, читается ли оборот ---
    for probe in ("BTC/" + quote.upper(), "ETH/" + quote.upper()):
        if probe in vols:
            log.info("Контроль: оборот %s = $%.0f", probe, vols[probe])
        else:
            log.info("Контроль: оборот %s неизвестен", probe)

    universe.sort()
    return universe


# ---------- свечи ----------

def fetch_ohlcv(exchange, symbol, timeframe, days, retries=3):
    """Возвращает список свечей [ts, open, high, low, close], БЕЗ последней (незакрытой)."""
    since = exchange.milliseconds() - days * 24 * 3600 * 1000
    out = []
    for attempt in range(retries):
        try:
            out = exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
            break
        except Exception as e:
            log.warning("%s: попытка %d/%d не удалась: %s", symbol, attempt + 1, retries, e)
            time.sleep(2 * (attempt + 1))
    return out[:-1] if out else []

# ---------- детектор паттерна ----------

def find_patterns_full(o, c, h, l, cons_days, cons_pct, breakout_pct):
    """Основная версия: консолидация по (high-low)/open, пробой по закрытиям."""
    out = []
    for i in range(cons_days, len(c)):
        if all((h[j] - l[j]) / o[j] * 100 <= cons_pct for j in range(i - cons_days, i)) \
           and (c[i] - c[i - 1]) / c[i - 1] * 100 >= breakout_pct:
            out.append(i)
    return out

# ---------- симуляция сделки ----------

def simulate_trade(candles, idx, horizons, cost_pct, max_dd_window=14):
    """candles: [ts, o, h, l, c]. Вход - закрытие дня пробоя idx.
    Просадка считается ТОЛЬКО со следующего дня (до входа цена уже не изменилась)."""
    entry = candles[idx][4]
    n = len(candles)
    res = {"pnl_1d_pct": None, "pnl_3d_pct": None, "pnl_7d_pct": None, "pnl_14d_pct": None,
           "max_drawdown_pct": None}
    worst = None
    for j in range(idx + 1, min(idx + 1 + max_dd_window, n)):
        dd = (candles[j][3] / entry - 1) * 100          # минимум дня относительно входа
        if dd < 0:
            worst = dd if worst is None else min(worst, dd)
    res["max_drawdown_pct"] = worst if worst is not None else 0.0
    for hzn in horizons:
        if idx + hzn < n:
            pnl = (candles[idx + hzn][4] / entry - 1) * 100 - cost_pct
            res[f"pnl_{hzn}d_pct"] = round(pnl, 3)
    return res

# ---------- сканер: текущая консолидация ----------

def recent_consolidation(candles, cons_pct):
    """Длина самой длинной цепочки тихих дней, заканчивающейся на последней закрытой свече,
    и верх этой зоны (максимум максимумов). Возвращает (run_len, ceiling)."""
    run = 0
    for i in range(len(candles) - 1, -1, -1):
        ts, o, h, l, c = candles[i][:5]
        if (h - l) / o * 100 <= cons_pct:
            run += 1
        else:
            break
    if run == 0:
        return 0, None
    ceiling = max(candles[i][2] for i in range(len(candles) - run, len(candles)))
    return run, ceiling

# ---------- телеграм ----------

def send_telegram(token, chat_id, text):
    if not token or not chat_id:
        return
    import requests
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      json={"chat_id": chat_id, "text": text}, timeout=10)
    except Exception as e:
        log.warning("Telegram не отправился: %s", e)
