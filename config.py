"""
Конфигурация проекта crypto_v2 (Bybit, спот).
Все управляемые параметры собраны здесь; менять можно только значения,
не трогая имена переменных -- на них завязаны остальные модули.
"""

# --- Биржа и данные ---
EXCHANGE_ID = "bybit"          # биржа-источник свечей (ccxt)
QUOTE = "USDT"                 # базовая валюта пар для вселенной
TIMEFRAME = "1d"               # размер свечи; вся логика живёт в днях
LOOKBACK_DAYS = 730            # глубина истории для бэктеста (2 года)
MIN_HISTORY_DAYS = 400         # монеты с историей короче пропускаются

# --- Вселенная (фильтр вместо CoinGecko) ---
MIN_QUOTE_VOLUME_USD = 5_000_000   # мин. дневной оборот пары, $
STABLECOINS = {                      # стейблкоины исключаются всегда
    "USDC", "FDUSD", "USDE", "RLUSD", "DAI", "USDT", "TUSD",
    "USDP", "PYUSD", "USDS", "USD1", "USDF", "AEUR", "EURC",
    "EURT", "GYEN", "PAXG", "XUSD", "USDX", "USDA", "USDA+", "USDFI",
}

# --- Издержки, % на одну сторону ---
COMMISSION_PCT = 0.10          # комиссия Bybit спот
SLIPPAGE_PCT = 0.05            # проскальзывание + спред
COST_PCT = 2 * (COMMISSION_PCT + SLIPPAGE_PCT)   # 0.3% на круг сделки

# --- Сетка параметров паттерна ---
CONS_DAYS_RANGE = [2, 3, 4, 5, 6, 7]      # сколько тихих дней подряд
CONS_PCT_CHOICES = [3.0, 5.0]             # порог "тихого дня" (размах, %)
BREAKOUT_PCT_CHOICES = [3.0, 5.0]         # порог пробоя (рост закрытия, %)
# --- псевдонимы сетки (совместимость имён) ---
GRID_CONS_DAYS = CONS_DAYS_RANGE
GRID_CONS_PCT = CONS_PCT_CHOICES
GRID_BREAKOUT_PCT = BREAKOUT_PCT_CHOICES

HORIZONS = [1, 3, 7, 14]                  # горизонты оценки, дней

# --- Бэктест: честность ---
TRAIN_FRACTION = 0.5           # доля истории на train (остальное -- test)
MIN_TRADES = 10                # мин. сделок на train, иначе набор не ранжируем
TOP_K = 5                      # сколько лучших наборов печатать
RANK_BY = "avg_pnl_3d_pct"     # колонка, по которой выбираем лучших

# --- Сканер ---
SCAN_CONS_PCT = 5.0            # порог "тихого дня" для сканера, %
SCAN_BREAKOUT_PCT = 3.0        # порог пробоя для сканера, %; было 5.0 — совпадает с набором SOL 2/5/3
SCAN_APPROACH_PCT = 2.0        # ближе чем на столько % к границе -> кандидат
SCAN_MIN_CONS_DAYS = 2         # минимальная длина консолидации для отчёта сканера

# --- Telegram (необязательно) ---
TELEGRAM_TOKEN = ""            # токен от BotFather
TELEGRAM_CHAT_ID = ""          # ваш chat_id (узнать: @userinfobot)

DATA_DIR = "data"              # сюда падают CSV
