"""Overall accuracy of Farmora's forecasts across many crops and districts.

Run from the project root (backend venv, .env with AGMARKNET_API_KEY):
    python evaluate_all.py

It goes through CANDIDATES one by one. For each (state, district, crop) it downloads the price
history, builds the monthly series, runs the SAME rolling backtest the app uses (up to 16 start
points, 1 to 12 months ahead) and records MAE (Rs/qtl) and MAPE (%) of the method the app would
choose, next to the "price stays the same" baseline. It stops after TARGET pairs have been
evaluated (pairs with too little data or a failed download are skipped and the next candidate
is tried), then prints the overall numbers and saves evaluation_results.csv. """


import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from backend.services.agmarknet import get_monthly_history, get_price_history
import backend.services.forecasting as F

warnings.simplefilter("ignore")

TARGET = 25           # stop after this many pairs have been evaluated
MIN_MONTHS = 48        # need at least 4 years of monthly prices for a meaningful backtest
HORIZONS = (1, 3, 6, 12)
CACHE_DIR = Path("eval_cache")

# (state, district, crop): well-known mandi districts, steady and volatile crops, many states.
CANDIDATES = [
    ("Uttar Pradesh", "Agra", "Bajra(Pearl Millet)"),
    ("Uttar Pradesh", "Mathura", "Potato"),
    ("Uttar Pradesh", "Agra", "Potato"),
    ("Uttar Pradesh", "Farrukhabad", "Potato"),
    ("Uttar Pradesh", "Lucknow", "Potato"),
    ("Madhya Pradesh", "Indore", "Wheat"),
    ("Madhya Pradesh", "Indore", "Soyabean"),
    ("Madhya Pradesh", "Mandsaur", "Garlic"),
    ("Madhya Pradesh", "Vidisha", "Gram(Chana)"),
    ("Haryana", "Karnal", "Wheat"),
    ("Haryana", "Karnal", "Paddy(Dhan)(Common)"),
    ("Punjab", "Ludhiana", "Paddy(Dhan)(Common)"),
    ("Rajasthan", "Kota", "Wheat"),
    ("Rajasthan", "Alwar", "Mustard"),
    ("Maharashtra", "Nashik", "Onion"),
    ("Maharashtra", "Pune", "Tomato"),
    ("Maharashtra", "Latur", "Soyabean"),
    ("Maharashtra", "Solapur", "Jowar(Sorghum)"),
    ("Gujarat", "Rajkot", "Cotton"),
    ("Gujarat", "Rajkot", "Groundnut"),
    ("Gujarat", "Ahmedabad", "Wheat"),
    ("West Bengal", "Hooghly", "Potato"),
    ("Karnataka", "Kolar", "Tomato"),
    ("Karnataka", "Davangere", "Maize"),
    ("Telangana", "Nizamabad", "Turmeric"),
    ("Tamil Nadu", "Erode", "Turmeric"),
    ("Andhra Pradesh", "Guntur", "Green Chilli"),
    ("Bihar", "Patna", "Potato"),
]


def load_monthly(state, district, crop):
    """Monthly price series, downloaded once and then read from eval_cache/."""
    CACHE_DIR.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", f"{state}_{district}_{crop}".lower()).strip("_")
    path = CACHE_DIR / f"{slug}.csv"
    if path.exists():
        return pd.read_csv(path, parse_dates=["date"])
    monthly = get_monthly_history(get_price_history(state, district, crop))
    if not monthly.empty:
        monthly.to_csv(path, index=False)
    return monthly


def evaluate(monthly):
    series = F._prepare_series(monthly)
    n = len(series)
    if n < max(MIN_MONTHS, F.MIN_ML_MONTHS):
        return None

    seasonal = n >= F.SEASONAL_MIN_MONTHS
    candidates = ["damped_trend"]
    if F.SKLEARN_AVAILABLE:
        candidates += ["random_forest", "extra_trees", "rf_et_blend"]
    if seasonal:
        candidates += ["seasonal_naive", "seasonal_holt"]

    scores, preds, actuals = F._backtest(series, candidates + ["naive"], seasonal)
    selectable = {k: v for k, v in scores.items() if k != "naive"}
    ranked = sorted(selectable, key=selectable.get)
    used = [ranked[0]]
    if len(ranked) > 1 and selectable[ranked[1]] <= selectable[ranked[0]] * 1.15:
        used.append(ranked[1])

    def metrics(names):
        abs_err, pct_err = [], []
        by_h = {h: [] for h in range(F.BACKTEST_HORIZON)}
        for origin, actual in actuals.items():
            parts = [preds[x][origin] for x in names if origin in preds[x]]
            if len(parts) != len(names):
                continue
            predicted = np.mean(parts, axis=0)
            abs_err += list(np.abs(predicted - actual))
            pct_err += list(np.abs(predicted - actual) / actual * 100)
            for h, (p, a) in enumerate(zip(predicted, actual)):
                by_h[h].append(abs(p - a) / a * 100)
        return np.mean(abs_err), np.mean(pct_err), {h: np.mean(v) for h, v in by_h.items() if v}

    mae, mape, by_h = metrics(used)
    n_mae, n_mape, _ = metrics(["naive"])

    row = {
        "months": n,
        "test_points": len(actuals),
        "method": "+".join(used),
        "avg_price": round(float(series.mean()), 0),
        "MAE_rs_qtl": round(mae, 1),
        "MAPE_pct": round(mape, 1),
        "naive_MAE_rs_qtl": round(n_mae, 1),
        "naive_MAPE_pct": round(n_mape, 1),
        "better_than_naive_pct": round((n_mape - mape) / n_mape * 100, 1),
    }
    for h in HORIZONS:
        row[f"MAPE_{h}m"] = round(by_h.get(h - 1, np.nan), 1)
    return row


def main():
    rows = []
    for state, district, crop in CANDIDATES:
        if len(rows) >= TARGET:
            break
        print(f"\n[{len(rows)}/{TARGET}] {crop} | {district}, {state}", flush=True)
        try:
            result = evaluate(load_monthly(state, district, crop))
        except Exception as exc:
            print("   skipped:", exc)
            continue
        if result is None:
            print(f"   skipped: fewer than {MIN_MONTHS} months of history")
            continue
        rows.append({"state": state, "district": district, "crop": crop, **result})
        print(f"   {result['method']}: MAE Rs {result['MAE_rs_qtl']}/qtl, MAPE {result['MAPE_pct']}% "
              f"(baseline {result['naive_MAPE_pct']}%)", flush=True)
        pd.DataFrame(rows).to_csv("evaluation_results.csv", index=False)   # safe even if stopped early

    if not rows:
        print("\nNo results.")
        return

    df = pd.DataFrame(rows)
    df.to_csv("evaluation_results.csv", index=False)

    pd.set_option("display.width", 220)
    print("\n" + df[["crop", "district", "months", "method", "MAE_rs_qtl", "MAPE_pct",
                      "naive_MAPE_pct", "better_than_naive_pct"]].to_string(index=False))

    better = int((df.better_than_naive_pct > 0).sum())
    print("\n===== OVERALL =====")
    print(f"Crop-district pairs evaluated : {len(df)}")
    print(f"Mean MAPE                     : {df.MAPE_pct.mean():.1f}%   (median {df.MAPE_pct.median():.1f}%)")
    print(f"Mean MAE                      : Rs {df.MAE_rs_qtl.mean():,.0f}/qtl   (median Rs {df.MAE_rs_qtl.median():,.0f})")
    print(f"Baseline mean MAPE            : {df.naive_MAPE_pct.mean():.1f}%   (median {df.naive_MAPE_pct.median():.1f}%)")
    print(f"Pairs better than baseline    : {better} of {len(df)}")
    print("Mean MAPE by months ahead     : " + ", ".join(f"{h}m {df[f'MAPE_{h}m'].mean():.1f}%" for h in HORIZONS))
    print("\nSaved: evaluation_results.csv  (monthly series cached in eval_cache/)")


if __name__ == "__main__":
    main()