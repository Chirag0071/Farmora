import os

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

from utils.charts import build_price_3d_chart, build_market_map


load_dotenv()


API_BASE = os.environ.get(
    "FARMORA_API_BASE",
    "http://127.0.0.1:8000"
).rstrip("/")


# ============================================================
# GET PREDICTION DATA
# ============================================================

prediction = st.session_state.get(
    "prediction"
)


if not prediction:

    st.warning(
        "No prediction details found."
    )

    if st.button(
        "Back to Prediction",
        type="primary"
    ):

        st.switch_page(
            "pages/predict.py"
        )

    st.stop()


state = prediction[
    "state"
]

district = prediction[
    "district"
]

crop = prediction[
    "crop"
]

production_cost = float(
    prediction[
        "production_cost"
    ]
)

arrival_date = prediction.get(
    "arrival_date"
)


# ============================================================
# HEADER
# ============================================================

st.markdown(
    """
    <div class="glass-card">
        <h1>📊 Your Crop Price Report</h1>
        <p>
            How your crop has sold in your district, and where its price may be heading over the next 12 months.
        </p>
    </div>
    """,
    unsafe_allow_html=True
)


# ============================================================
# SELECTED DETAILS
# ============================================================

st.write(
    "### Your Crop at a Glance"
)


c1, c2, c3, c4 = st.columns(4)


c1.metric(
    "State",
    state
)

c2.metric(
    "District",
    district
)

c3.metric(
    "Crop",
    crop
)

c4.metric(
    "Production Cost",
    f"₹{production_cost:,.0f}/qtl"
)


# ============================================================
# FETCH PRICE DATA
# ============================================================

with st.spinner(
    "Fetching your prices from AGMARKNET. A new crop or district can take a few minutes..."
):

    try:

        response = requests.post(

            f"{API_BASE}/price-history",

            json={

                "state":
                    state,

                "district":
                    district,

                "crop":
                    crop,

                "arrival_date":
                    arrival_date,

                "forecast_months":
                    12
            },

            timeout=180
        )

    except requests.exceptions.RequestException as exc:

        st.error(
            "We couldn't reach the Farmora backend. Please make sure it is running and try again."
        )

        st.code(
            str(exc)
        )

        st.stop()


if response.status_code != 200:

    try:

        detail = response.json().get(
            "detail",
            response.text
        )

    except Exception:

        detail = response.text

    st.error(
        f"We could not get your prices: {detail}"
    )

    st.stop()


price_data = response.json()


# ============================================================
# CURRENT PRICE
# ============================================================

latest = price_data.get(
    "latest"
)


if latest:

    st.write(
        "### 💰 Latest Mandi Price"
    )

    m1, m2, m3 = st.columns(3)

    def _fmt(value):
        try:
            return f"{float(value):,.0f}"
        except (TypeError, ValueError):
            return "N/A"

    m1.metric("Lowest (₹/qtl)", _fmt(latest.get("min_price")))
    m2.metric("Most Common (₹/qtl)", _fmt(latest.get("modal_price")))
    m3.metric("Highest (₹/qtl)", _fmt(latest.get("max_price")))

    st.caption(
        f"Reported by {latest['market']} mandi on {latest['date']}. "
        f"The most common price is the one most sales were made at (also called the modal price)."
    )


# ============================================================
# HISTORICAL DATE RESULT
# ============================================================

if arrival_date:

    st.write(
        f"### 📅 Prices on {arrival_date}"
    )

    selected_records = price_data.get(
        "selected_date_records",
        []
    )

    if selected_records:

        date_df = pd.DataFrame(
            selected_records
        )

        display_columns = [

            "market",

            "variety",

            "grade",

            "arrival_date",

            "min_price",

            "modal_price",

            "max_price"
        ]

        available = [
            column
            for column in display_columns
            if column in date_df.columns
        ]

        st.dataframe(
            date_df[available],
            width="stretch",
            hide_index=True
        )

    else:

        latest_date = latest["date"] if latest else None
        st.info(
            "No mandi reported a price for this crop in this district on that date. "
            "Mandis do not report every day, and today's prices appear only after they are uploaded. "
            + (f"The latest price we have is from {latest_date}." if latest_date else "")
        )


# ============================================================
# PAST, PRESENT AND FUTURE PRICE LINE GRAPH
# ============================================================

st.write("### 📈 Price Journey: Past, Present and the Next 12 Months")

history = pd.DataFrame(price_data.get("monthly_history", []))
forecast = pd.DataFrame(price_data.get("forecast", []))

for frame in (history, forecast):
    if not frame.empty:
        frame["date"] = pd.to_datetime(frame.get("date"), errors="coerce")
        frame["modal_price"] = pd.to_numeric(frame.get("modal_price"), errors="coerce")
        frame.dropna(subset=["date", "modal_price"], inplace=True)

present_point = None
if latest and latest.get("date") and latest.get("modal_price") is not None:
    present_date = pd.to_datetime(latest.get("date"), errors="coerce")
    present_price = pd.to_numeric(latest.get("modal_price"), errors="coerce")
    if pd.notna(present_date) and pd.notna(present_price):
        present_point = {"date": present_date, "modal_price": float(present_price)}

chart = build_price_3d_chart(history, present_point, forecast)

if chart is not None:
    st.plotly_chart(chart, width="stretch")
    st.caption(
        "Blue = the typical price of each past month, amber = the latest price, "
        "green = our estimate for the next 12 months. "
        "The estimate comes from past prices only. It is a guide, not a guaranteed market price."
    )

    info = price_data.get("forecast_info") or {}
    chosen = info.get("chosen_mape")
    if chosen is not None:
        better = info.get("better_than_naive_pct")
        coverage = info.get("interval_coverage")
        line = f"**How reliable is this estimate?** When we tested this method on past years, its estimates were off by about {chosen:.1f}% on average, looking 1 to 12 months ahead (method: {info.get('model')})."
        if better is not None:
            line += (f" That is {abs(better):.0f}% {'better' if better >= 0 else 'worse'} "
                     f"than simply assuming the price stays the same.")
        if coverage:
            line += f" The white bars on the green columns show the likely range: in our tests about {coverage}% of real prices landed inside such a range. A wider bar means a less certain estimate."
        st.info(line)
    elif forecast.shape[0]:
        st.caption("There is not enough price history to measure how reliable the estimate is for this crop and district.")
else:
    st.info("We do not have enough price data to draw a chart for this selection.")


# ============================================================
# MARKET LOCATIONS (keep locations; do not display coordinates)
# ============================================================

st.write("### 🗺️ Mandis Near You")
st.caption("The mandis of your district that report prices. A market marked “(town area)” is shown at its town centre, because the exact mandi is not mapped yet.")

locations = []
with st.spinner("Finding the mandis on the map. The first time can take a minute..."):
    try:
        map_response = requests.post(
            f"{API_BASE}/market-locations",
            json={"state": state, "district": district, "crop": crop},
            timeout=300,
        )
        if map_response.status_code == 200:
            locations = map_response.json().get("locations", [])
        else:
            st.info("The map is not available right now. Your price report is not affected.")
    except requests.exceptions.RequestException:
        st.info("We could not reach the map service. Your price report is not affected.")

if locations:
    locations_df = pd.DataFrame(locations)

    # Normalize coordinate field names for map rendering only.
    if "latitude" in locations_df.columns and "lat" not in locations_df.columns:
        locations_df.rename(columns={"latitude": "lat"}, inplace=True)
    if "longitude" in locations_df.columns and "lon" not in locations_df.columns:
        locations_df.rename(columns={"longitude": "lon"}, inplace=True)

    # Coordinates are used internally for the map but are never shown in a table.
    if "lat" in locations_df.columns and "lon" in locations_df.columns:
        locations_df["lat"] = pd.to_numeric(locations_df["lat"], errors="coerce")
        locations_df["lon"] = pd.to_numeric(locations_df["lon"], errors="coerce")
        valid_map = locations_df.dropna(subset=["lat", "lon"])
        if not valid_map.empty:
            st.pydeck_chart(build_market_map(valid_map), height=480)
            st.caption(
                f"{len(valid_map)} mandis found in {district}. "
                "Hover over a red dot to see the market name."
            )
        else:
            st.info("We could not find the positions of these mandis.")
    else:
        st.info("We could not find the positions of these mandis.")
else:
    st.info("We could not find any mandi locations for this district.")


# ============================================================
# PROFIT / LOSS
# ============================================================

if (
    not forecast.empty
    and production_cost > 0
):

    predicted_average = float(
        forecast[
            "modal_price"
        ].mean()
    )

    predicted_final = float(
        forecast[
            "modal_price"
        ].iloc[-1]
    )

    average_difference = (
        predicted_average
        - production_cost
    )

    final_difference = (
        predicted_final
        - production_cost
    )

    st.write(
        "### 💵 Will It Pay? Estimated Profit / Loss"
    )

    p1, p2, p3 = st.columns(3)

    p1.metric(
        "Production Cost",
        f"₹{production_cost:,.0f}/qtl"
    )

    p2.metric(
        "Average Estimated Price",
        f"₹{predicted_average:,.0f}/qtl"
    )

    p3.metric(
        "Profit / Loss (per qtl)",
        f"₹{average_difference:,.0f}/qtl"
    )

    if average_difference >= 0:

        st.success(
            f"Good news: on average, the estimated price is ₹{average_difference:,.2f}/qtl "
            f"above your production cost."
        )

    else:

        st.warning(
            f"Heads up: on average, the estimated price is ₹{abs(average_difference):,.2f}/qtl "
            f"below your production cost. Compare the months on the chart, or look at other crops below."
        )

    st.caption(
        f"This uses the average of the next 12 months. In the last month of the estimate "
        f"the difference is ₹{final_difference:,.2f}/qtl. "
        f"These are estimates, not a guaranteed profit or loss."
    )


# ============================================================
# SUGGESTIONS PAGE LINK
# ============================================================

st.write("### 🌱 Looking for Other Options?")
st.caption("See which other crops are trading actively in your district.")
if st.button("View Crop Suggestions →", type="primary", width="stretch"):
    st.switch_page("pages/suggestions.py")


# ============================================================
# BACK
# ============================================================

st.write("")


if st.button(
    "← Check Another Crop",
    width="stretch"
):

    st.switch_page(
        "pages/predict.py"
    )