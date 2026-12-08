from __future__ import annotations

import logging
import threading
import warnings
from collections import OrderedDict

import numpy as np
import pandas as pd

try:
    from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor

    SKLEARN_AVAILABLE = True
except ImportError:  # keeps the API alive even if scikit-learn is missing
    SKLEARN_AVAILABLE = False


COLUMNS = ["date", "modal_price"]

MIN_ML_MONTHS = 16          # below this, trees have too few rows to learn from
SEASONAL_MIN_MONTHS = 30    # need >= 2.5 years before using seasonal features
MAX_GAP_MONTHS = 2          # longer gaps cut the series (we never invent data)
MAX_MONTHLY_MOVE = 0.20     # one month may not move the price by more than ~20 %
RANGE_MARGIN = 0.35         # forecast stays within observed log-range +/- 35 %
BACKTEST_ORIGINS = 16
BACKTEST_STEP = 3
BACKTEST_HORIZON = 12
MIN_TRAIN_ROWS = 8
RANDOM_STATE = 42

INTERVAL_COVERAGE = 0.80     # low/high band holds ~80 % of past backtest errors
MIN_INTERVAL_SAMPLES = 4
INTERVAL_INFLATION = 1.5     # backtest errors are optimistic (model was picked on them) -> widen
MAX_LOG_HALFWIDTH = 1.0      # band never wider than x/÷ 2.7
CACHE_SIZE = 64

logger = logging.getLogger(__name__)
_CACHE: OrderedDict = OrderedDict()
_CACHE_LOCK = threading.Lock()


# ============================================================
# Series preparation
# ============================================================

def _prepare_series(history: pd.DataFrame) -> pd.Series:
    """Monthly price series with a continuous month index (short gaps interpolated)."""
    data = history.copy()
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["modal_price"] = pd.to_numeric(data["modal_price"], errors="coerce")
    data = data.dropna(subset=COLUMNS)
    data = data[data["modal_price"] > 0]
    if data.empty:
        return pd.Series(dtype=float)

    data["date"] = data["date"].dt.to_period("M").dt.to_timestamp()
    series = data.groupby("date")["modal_price"].mean().sort_index()

    # Keep only the latest stretch with no gap longer than MAX_GAP_MONTHS.
    months = (series.index.year * 12 + series.index.month).to_numpy()
    breaks = np.where(np.diff(months) > MAX_GAP_MONTHS + 1)[0]
    if len(breaks):
        series = series.iloc[breaks[-1] + 1:]

    full_index = pd.date_range(series.index[0], series.index[-1], freq="MS")
    series = series.reindex(full_index).interpolate(method="linear")
    return series.astype(float)


def _clip_outliers(log_values: np.ndarray) -> np.ndarray:
    """Clip extreme spikes (data-entry errors) using a wide IQR fence in log space."""
    if len(log_values) < 8:
        return log_values
    q1, q3 = np.percentile(log_values, [25, 75])
    iqr = q3 - q1
    if iqr == 0:
        return log_values
    return np.clip(log_values, q1 - 3 * iqr, q3 + 3 * iqr)


# ============================================================
# Feature engineering
# ============================================================

def _seasonal_index(x: np.ndarray, months: np.ndarray) -> dict[int, float]:
    """Average log-deviation of each calendar month from its trailing 12-month mean."""
    deviations: dict[int, list[float]] = {}
    for i in range(11, len(x)):
        deviations.setdefault(int(months[i]), []).append(x[i] - x[i - 11:i + 1].mean())
    return {m: float(np.mean(v)) for m, v in deviations.items()}


def _features(x: np.ndarray, months: np.ndarray, next_month: int, seasonal: bool) -> list[float]:
    """Features describing the history `x` (log prices, with calendar `months`) used to predict the next change."""
    last = x[-1]
    diffs = np.diff(x)
    row = [
        diffs[-1],                              # last month's move
        diffs[-2],
        diffs[-3],
        last - x[-3:].mean(),                   # distance from short / medium / long averages
        last - x[-6:].mean(),
        last - x[-min(12, len(x)):].mean(),
        diffs[-6:].std(),                       # recent volatility
        x[-3:].mean() - x[-6:-3].mean(),        # 3-month trend
    ]
    if seasonal:
        index = _seasonal_index(x, months)
        row += [
            np.sin(2 * np.pi * next_month / 12),
            np.cos(2 * np.pi * next_month / 12),
            x[-12] - last,                      # price a year ago (same calendar month) vs now
            index.get(next_month, 0.0),         # usual seasonal high/low of the coming month
            index.get(int(months[-1]), 0.0),    # ... and of the current month
        ]
    return row


def _build_training_set(x: np.ndarray, months: np.ndarray, seasonal: bool):
    start = 12 if seasonal else 6
    rows, targets, weights = [], [], []
    for t in range(start, len(x)):
        rows.append(_features(x[:t], months[:t], months[t], seasonal))
        targets.append(x[t] - x[t - 1])
        weights.append(0.5 ** ((len(x) - 1 - t) / 12))      # recent months matter more
    return np.array(rows), np.array(targets), np.array(weights)


# ============================================================
# Models
# ============================================================

def _new_forest(kind: str):
    common = dict(n_estimators=150, min_samples_leaf=2, max_features=0.7,
                  random_state=RANDOM_STATE, n_jobs=1)
    return RandomForestRegressor(**common) if kind == "random_forest" else ExtraTreesRegressor(**common)


class _TreeModel:
    """Random Forest, Extra Trees or the average of both."""

    def __init__(self, kind: str):
        self.kinds = ["random_forest", "extra_trees"] if kind == "rf_et_blend" else [kind]
        self.models = []

    def fit(self, X, y, w):
        self.models = [_new_forest(k).fit(X, y, sample_weight=w) for k in self.kinds]
        return self

    def predict_one(self, row) -> float:
        return float(np.mean([m.predict([row])[0] for m in self.models]))


def _recursive_forecast(model: _TreeModel, x: np.ndarray, months: np.ndarray, months_ahead: list[int], seasonal: bool) -> np.ndarray:
    lo, hi = x.min() - RANGE_MARGIN, x.max() + RANGE_MARGIN
    history, hist_months = list(x), list(months)
    for month in months_ahead:
        change = model.predict_one(_features(np.array(history), np.array(hist_months), month, seasonal))
        change = float(np.clip(change, -MAX_MONTHLY_MOVE, MAX_MONTHLY_MOVE))
        history.append(float(np.clip(history[-1] + change, lo, hi)))
        hist_months.append(month)
    return np.array(history[len(x):])


def _seasonal_naive(values: np.ndarray, periods: int) -> np.ndarray:
    """Same month last year, shifted to today's price level (half of the recent year-on-year change)."""
    x = np.log(values)
    shift = 0.5 * (x[-3:].mean() - x[-15:-12].mean())
    extended = list(x)
    for _ in range(periods):
        extended.append(extended[-12] + shift)
    return np.exp(np.array(extended[len(x):]))


def _holt_run(values: np.ndarray, alpha: float, beta: float, phi: float):
    """One pass of damped Holt smoothing. Returns (final level, final trend, one-step squared error)."""
    level, trend = float(values[0]), float(values[1] - values[0])
    sse = 0.0
    for y in values[1:]:
        sse += (float(y) - (level + phi * trend)) ** 2
        previous = level
        level = alpha * float(y) + (1 - alpha) * (level + phi * trend)
        trend = beta * (level - previous) + (1 - beta) * phi * trend
    return level, trend, sse


def _damped_trend(values: np.ndarray, periods: int, phi: float = 0.8) -> np.ndarray:
    """Damped Holt smoothing: follows the RECENT level and trend (old months fade out), and the
    trend dies out over time so the forecast cannot run away. The smoothing speed (alpha, beta)
    is chosen from the series itself: whichever predicted its own next month best."""
    if len(values) < 3:
        return np.repeat(values[-1], periods)
    best = None
    for alpha in (0.3, 0.5, 0.7, 0.9):
        for beta in (0.1, 0.3):
            level, trend, sse = _holt_run(values, alpha, beta, phi)
            if best is None or sse < best[2]:
                best = (level, trend, sse)
    level, trend, _ = best
    limit = abs(level) * 0.05                                   # at most 5 % per month
    trend = float(np.clip(trend, -limit, limit))
    return np.array([max(0.0, level + trend * sum(phi ** k for k in range(1, h + 1)))
                     for h in range(1, periods + 1)])


# ============================================================
# Backtest + selection
# ============================================================

def _month_numbers(index: pd.DatetimeIndex) -> np.ndarray:
    return index.month.to_numpy()


def _seasonal_holt(series: pd.Series, periods: int) -> np.ndarray:
    """Remove the yearly pattern (log-space, centred 12-month average), forecast the
    de-seasonalised level with damped Holt, then put the seasonal pattern back."""
    x = np.log(series.to_numpy())
    months = _month_numbers(series.index)
    ma = pd.Series(x).rolling(12, center=True, min_periods=12).mean()
    ma = (ma + ma.shift(-1)) / 2                       # 2x12 centred moving average
    dev = pd.Series(x - ma.to_numpy())
    idx = dev.groupby(months).mean().reindex(range(1, 13)).fillna(0.0)
    idx = idx - idx.mean()
    seasonal = idx.reindex(months).to_numpy()
    level_fc = _damped_trend(np.exp(x - seasonal), periods)
    future = pd.date_range(series.index[-1] + pd.offsets.MonthBegin(1), periods=periods, freq="MS")
    return level_fc * np.exp(idx.reindex(future.month).to_numpy())


def _forecast_with(name: str, series: pd.Series, periods: int, seasonal: bool) -> np.ndarray:
    """Forecast `periods` months after the end of `series` (prices, not logs)."""
    values = series.to_numpy()
    if name == "naive":
        return np.repeat(values[-1], periods)
    if name == "damped_trend":
        return _damped_trend(values, periods)
    if name == "seasonal_naive":
        return _seasonal_naive(values, periods)
    if name == "seasonal_holt":
        return _seasonal_holt(series, periods)

    x = _clip_outliers(np.log(values))
    months = _month_numbers(series.index)
    X, y, w = _build_training_set(x, months, seasonal)
    model = _TreeModel(name).fit(X, y, w)
    future = pd.date_range(series.index[-1] + pd.offsets.MonthBegin(1), periods=periods, freq="MS")
    log_pred = _recursive_forecast(model, x, months, list(future.month), seasonal)
    return np.exp(log_pred)


def _backtest(series: pd.Series, candidates: list[str], seasonal: bool):
    """Rolling-origin backtest spread over the whole history.

    Returns (mape, preds, actuals):
      mape[name]   mean absolute % error of each candidate
      preds[name]  {origin: predicted array}
      actuals      {origin: actual array}
    """
    start_rows = 12 if seasonal else 6
    first_origin = start_rows + MIN_TRAIN_ROWS
    last_origin = len(series) - 1
    # Test from many different points in history (every BACKTEST_STEP months), each with a full
    # BACKTEST_HORIZON months of real future. Testing only the latest months would judge the
    # model on one single market phase and on 1-month-ahead errors only.
    newest = len(series) - BACKTEST_HORIZON
    origins = sorted(range(newest, first_origin - 1, -BACKTEST_STEP))[-BACKTEST_ORIGINS:]
    if not origins:
        origins = list(range(max(first_origin, last_origin - 3), last_origin + 1))
    preds: dict[str, dict[int, np.ndarray]] = {name: {} for name in candidates}
    actuals: dict[int, np.ndarray] = {}

    for origin in origins:
        actual = series.iloc[origin:origin + BACKTEST_HORIZON].to_numpy()
        if len(actual) == 0:
            continue
        actuals[origin] = actual
        train = series.iloc[:origin]
        for name in candidates:
            try:
                preds[name][origin] = np.asarray(
                    _forecast_with(name, train, len(actual), seasonal), dtype=float)
            except Exception:  # one failed fit must not break the forecast
                continue

    mape = {}
    for name, by_origin in preds.items():
        errors = [float(np.mean(np.abs(p - actuals[o]) / actuals[o])) * 100
                  for o, p in by_origin.items()]
        if errors:
            mape[name] = float(np.mean(errors))
    return mape, preds, actuals


def _combo_errors(names: list[str], preds: dict, actuals: dict):
    """Backtest errors of the (averaged) forecast made by `names`.
    Returns ({horizon: [abs log errors]}, MAPE %)."""
    by_horizon: dict[int, list[float]] = {}
    pct = []
    for origin, actual in actuals.items():
        parts = [preds[n][origin] for n in names if origin in preds[n]]
        if len(parts) != len(names):
            continue
        predicted = np.mean(parts, axis=0)
        pct.append(float(np.mean(np.abs(predicted - actual) / actual)) * 100)
        for h, (p, a) in enumerate(zip(predicted, actual)):
            if p > 0 and a > 0:
                by_horizon.setdefault(h, []).append(abs(float(np.log(a / p))))
    return by_horizon, (float(np.mean(pct)) if pct else None)


def _interval_halfwidths(by_horizon: dict, periods: int):
    """Half-width (in log space) of the INTERVAL_COVERAGE interval for every forecast month,
    taken from the backtest errors. Months beyond the backtest horizon are widened by sqrt(time)."""
    pooled_errors = [e for errors in by_horizon.values() for e in errors]
    if len(pooled_errors) < MIN_INTERVAL_SAMPLES:
        return None
    pooled = float(np.quantile(pooled_errors, INTERVAL_COVERAGE))
    widths: list[float] = []
    for h in range(periods):
        errors = by_horizon.get(h, [])
        if h < BACKTEST_HORIZON:
            w = float(np.quantile(errors, INTERVAL_COVERAGE)) if len(errors) >= MIN_INTERVAL_SAMPLES else pooled
        else:
            w = widths[BACKTEST_HORIZON - 1] * float(np.sqrt((h + 1) / BACKTEST_HORIZON))
        widths.append(w)
    # A later month can never be more certain than an earlier one; cap absurdly wide bands.
    widths = np.maximum.accumulate(np.array(widths)) * INTERVAL_INFLATION
    return np.minimum(widths, MAX_LOG_HALFWIDTH)


# ============================================================
# Public API
# ============================================================

def _run_forecast(series: pd.Series, periods: int):
    n = len(series)
    future_dates = pd.date_range(series.index[-1] + pd.offsets.MonthBegin(1), periods=periods, freq="MS")
    info = {
        "months_used": n,
        "model": None,
        "backtest_mape": {},
        "chosen_mape": None,          # typical % error of the chosen model (1-12 months ahead)
        "naive_mape": None,           # same for "price stays as today"
        "better_than_naive_pct": None,
        "interval_coverage": None,    # e.g. 80 -> low/high hold ~80 % of past backtest errors
    }
    widths = None

    if n < 3:
        predictions = np.repeat(series.iloc[-1], periods)
        info["model"] = "last_value"

    elif n < MIN_ML_MONTHS:
        predictions = _damped_trend(series.to_numpy(), periods)
        info["model"] = "damped_trend"

    else:
        seasonal = n >= SEASONAL_MIN_MONTHS
        candidates = ["damped_trend"]
        if SKLEARN_AVAILABLE:
            candidates += ["random_forest", "extra_trees", "rf_et_blend"]
        if seasonal:
            candidates += ["seasonal_naive", "seasonal_holt"]

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            scores, preds, actuals = _backtest(series, candidates + ["naive"], seasonal)
            selectable = {k: v for k, v in scores.items() if k != "naive"}
            ranked = sorted(selectable, key=selectable.get)
            best = ranked[0] if ranked else "damped_trend"
            used = [best]
            predictions = _forecast_with(best, series, periods, seasonal)
            # Averaging the two best models is usually steadier than trusting one.
            if len(ranked) >= 2 and selectable[ranked[1]] <= selectable[ranked[0]] * 1.15:
                second = _forecast_with(ranked[1], series, periods, seasonal)
                predictions = (np.asarray(predictions) + np.asarray(second)) / 2
                used.append(ranked[1])

        by_horizon, chosen_mape = _combo_errors(used, preds, actuals)
        widths = _interval_halfwidths(by_horizon, periods)
        naive_mape = scores.get("naive")
        info.update(
            model="+".join(used),
            seasonal=seasonal,
            backtest_mape={k: round(v, 2) for k, v in scores.items()},
            chosen_mape=round(chosen_mape, 2) if chosen_mape is not None else None,
            naive_mape=round(naive_mape, 2) if naive_mape is not None else None,
        )
        if chosen_mape is not None and naive_mape:
            info["better_than_naive_pct"] = round((naive_mape - chosen_mape) / naive_mape * 100, 1)

    predictions = np.maximum(np.asarray(predictions, dtype=float), 0.0)
    out = pd.DataFrame({"date": future_dates, "modal_price": np.round(predictions, 2)})
    if widths is not None:
        out["low"] = np.round(predictions * np.exp(-widths), 2)
        out["high"] = np.round(predictions * np.exp(widths), 2)
        info["interval_coverage"] = int(INTERVAL_COVERAGE * 100)

    logger.info("Forecast: model=%s months_used=%s chosen_mape=%s naive_mape=%s",
                info["model"], n, info["chosen_mape"], info["naive_mape"])
    return out, info


def forecast_with_info(monthly_history: pd.DataFrame, periods: int = 12):
    """Forecast monthly modal prices.

    Returns (forecast, info):
      forecast  DataFrame with date, modal_price (+ low, high when enough history for a band)
      info      model name, backtest errors and how much better it is than "price stays the same"
    Results are cached, so repeated requests for the same history are instant.
    """
    empty = pd.DataFrame(columns=COLUMNS)
    if monthly_history is None or monthly_history.empty or periods <= 0:
        return empty, {}

    series = _prepare_series(monthly_history)
    if series.empty:
        return empty, {}

    key = (tuple(np.round(series.to_numpy(), 2)), str(series.index[0]), periods)
    with _CACHE_LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            cached_df, cached_info = _CACHE[key]
            return cached_df.copy(), dict(cached_info)

    forecast, info = _run_forecast(series, periods)

    with _CACHE_LOCK:
        _CACHE[key] = (forecast, info)
        while len(_CACHE) > CACHE_SIZE:
            _CACHE.popitem(last=False)
    return forecast.copy(), dict(info)


def forecast_prices(monthly_history: pd.DataFrame, periods: int = 12) -> pd.DataFrame:
    """Backward-compatible wrapper: only the forecast table."""
    return forecast_with_info(monthly_history, periods)[0]