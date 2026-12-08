import html
import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


API_BASE = os.getenv(
    "FARMORA_API_BASE",
    "http://127.0.0.1:8000",
)


def app():

    st.markdown(
        """
        <h1 style="text-align:center;">
            🌱 Crop Suggestions
        </h1>
        """,
        unsafe_allow_html=True,
    )

    if "prediction" not in st.session_state:

        st.warning(
            "Check a crop first, and we will show you what else is trading actively in that district."
        )

        if st.button(
            "Check a Crop First",
            width="content",
        ):

            st.switch_page(
                "pages/predict.py"
            )

        return

    prediction = st.session_state[
        "prediction"
    ]

    state = prediction.get("state", "")
    district = prediction.get("district", "")
    selected_crop = prediction.get("crop", "")

    st.markdown(
        f"""
        <div class="glass-card">
            <h3>📍 {district}, {state}</h3>
            <p>
                You checked:
                <b>{selected_crop}</b>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    payload = {
        "state": state,
        "district": district,
        "selected_crop": selected_crop,
    }

    try:

        with st.spinner(
            "Looking through the mandi records of your district..."
        ):

            response = requests.post(
                f"{API_BASE}/crop-suggestions",
                json=payload,
                timeout=180,
            )

            response.raise_for_status()

            response_data = response.json()
            suggestions = response_data.get("suggestions", [])

    except requests.exceptions.RequestException as exc:

        st.error(
            f"We could not load the suggestions. Please check that the Farmora backend is running and try again. ({exc})"
        )

        return

    except Exception as exc:

        st.error(
            f"Something went wrong while loading the suggestions: {exc}"
        )

        return

    if not suggestions:

        st.info(
            "We could not find enough market activity to suggest crops for this district right now. "
            "Please try a nearby district or check again later."
        )

        return

    st.subheader("🌾 Crops Trading Actively in Your District")
    st.caption("Ranked from the AGMARKNET mandi records of your district: how many mandis trade the crop, how often it is reported and how its price has been moving. This shows market activity, not guaranteed demand, and it is not farming advice.")

    for index, item in enumerate(
        suggestions,
        start=1,
    ):

        crop_name = html.escape(str(item.get(
            "crop",
            "Unknown",
        )))

        average_price = item.get(
            "average_price",
            0,
        )

        market_count = item.get(
            "market_count",
            0,
        )

        observations = item.get(
            "observations",
            0,
        )

        card = (
            '<div class="glass-card">'
            f"<h3>{index}. 🌱 {crop_name}</h3>"
            f"<p>Average price: <b>₹{average_price:,.0f}</b> per quintal</p>"
            f"<p>Mandis trading it: <b>{market_count}</b></p>"
            f"<p>Price records used: <b>{observations}</b></p>"
            "</div>"
        )

        st.markdown(card, unsafe_allow_html=True)


# --------------------------------------------------
# IMPORTANT: Run the Page
# --------------------------------------------------

app()