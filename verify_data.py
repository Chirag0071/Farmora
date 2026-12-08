"""python verify_data.py"""
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
from backend.services.agmarknet import get_price_history, get_monthly_history

STATE, DISTRICT, CROP = "Uttar Pradesh", "Mathura", "Potato"

df = get_price_history(state=STATE, district=DISTRICT, crop=CROP)
print(f"rows: {len(df)} | {df['arrival_date'].min().date()} se {df['arrival_date'].max().date()}")

df["month"] = df["arrival_date"].dt.to_period("M")
raw = df.groupby("month").agg(rows=("modal_price", "size"), markets=("market", "nunique"),
                              raw_median=("modal_price", "median"),
                              raw_min=("modal_price", "min"), raw_max=("modal_price", "max"))

chart = get_monthly_history(df)
chart["month"] = chart["date"].dt.to_period("M")
chart = chart.set_index("month")["modal_price"]

months = pd.period_range(chart.index.min(), chart.index.max(), freq="M")
audit = raw.reindex(months)
audit["rows"] = audit["rows"].fillna(0).astype(int)
audit["chart_price"] = chart.reindex(months)
audit["interpolated"] = audit["rows"] < 3                       # chart mein ye month bhara gaya hai
audit["changed_by_filter"] = (audit["raw_median"] - audit["chart_price"]).abs() > 1   # spike filter ne badla

pd.set_option("display.max_rows", None, "display.width", 160)
print(audit.round(0).to_string())
print(f"\nmonths: {len(audit)} | interpolated (rows<3): {int(audit['interpolated'].sum())} "
      f"| filter ne badle: {int(audit['changed_by_filter'].sum())}")
audit.to_csv("monthly_audit.csv")
print("saved: monthly_audit.csv")