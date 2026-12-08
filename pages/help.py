import streamlit as st


st.markdown(
    """
    <div class="glass-card">

    <h1>❓ Help Centre</h1>

    <p>New here? You can be looking at your first price report in under a minute.</p>

    <h2>🚀 Get started in 7 steps</h2>
    <ol>
        <li>On the <b>Home</b> page, click <b>Check My Crop Price</b>, or open <b>Predict</b> from the menu.</li>
        <li><b>Choose your state</b> from the list.</li>
        <li><b>Choose your district.</b> If the list does not load, just type the name.</li>
        <li><b>Choose your crop.</b></li>
        <li><b>Enter your production cost</b>, roughly what it costs you to grow one quintal (100 kg).</li>
        <li><b>Optional:</b> pick a past date to see what each mandi paid on that day.
            Your chart and estimate will then use only the data up to that date.</li>
        <li>Click <b>Show My Price Outlook</b>.</li>
    </ol>

    <h2>📊 Understanding your report</h2>
    <ul>
        <li><b>Latest Mandi Price</b> – the most recent price found for your crop.
            <i>Lowest</i> and <i>Highest</i> are the extremes, and <i>Most Common</i> (called the modal price) is what most sales were made at.
            All prices are in ₹ per quintal.</li>
        <li><b>Prices on your chosen date</b> – every mandi that reported that day, with variety, grade and price.
            If nobody reported, we show the latest date that has data.</li>
        <li><b>Price Journey chart</b> – one column for every month:
            <span style="color:#4da3ff"><b>blue</b></span> is the past,
            <span style="color:#ffb703"><b>amber</b></span> is the latest price, and
            <span style="color:#2ecc71"><b>green</b></span> is our estimate for the next 12 months.
            The <b>white bars</b> show the likely range. The wider the bar, the less certain the estimate.
            Hover over any column to see its exact value.</li>
        <li><b>How reliable is this estimate?</b> – how far off our method was, on average, when we tested it on past years.
            A smaller number means you can lean on the estimate more.</li>
        <li><b>Mandis Near You</b> – red dots mark the mandis of your district. Hover for the name, drag to move the map and scroll to zoom.</li>
        <li><b>Will It Pay?</b> – the average estimated price minus your production cost, per quintal.
            Green means an estimated profit, orange means an estimated loss.</li>
        <li><b>Crop Suggestions</b> – other crops that are trading actively in your district.</li>
    </ul>

    <h2>🛠️ Something not working? Quick fixes</h2>
    <ul>
        <li><b>"Couldn't reach the Farmora backend"</b> – the backend is not running. Start it with
            <code>uvicorn backend.main:app --port 8000</code> and try again.</li>
        <li><b>"AGMARKNET_API_KEY is missing"</b> – add your data.gov.in key to the <code>.env</code> file and restart the backend.</li>
        <li><b>"No price data found"</b> – your crop may not be traded in that district, or it is listed under another name.
            Try another crop or a nearby district.</li>
        <li><b>No price for my date</b> – mandis do not report every day, and today's prices appear only after they are uploaded. Try a nearby date.</li>
        <li><b>The first report is slow</b> – we are downloading the full price history from the government. A new crop and district can take a few minutes. Repeat visits are much faster.</li>
        <li><b>The map is slow</b> – the first time, each market is looked up one by one. After that it loads quickly while the app is running.</li>
        <li><b>A mandi is missing from the map</b> – if we cannot find its real position, we leave it out rather than show it in the wrong place.
            A market marked “(town area)” is shown at its town centre because the exact mandi is not mapped yet.</li>
        <li><b>The government server is busy</b> – it sometimes slows down or limits requests. Wait a minute and try again.</li>
    </ul>

    <h2>💡 Tips for the best results</h2>
    <ul>
        <li>Enter a realistic production cost. It decides whether your report shows a profit or a loss.</li>
        <li>Check the reliability note under the chart before you rely on an estimate.</li>
        <li>Use the estimate as one input, and compare it with your local mandi rate before you decide.</li>
    </ul>

    </div>
    """,
    unsafe_allow_html=True
)