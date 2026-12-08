import streamlit as st


st.markdown(
    """
    <div class="glass-card">

    <h1>ℹ️ About Farmora</h1>

    <p>
    Every season, farmers decide what to grow and when to sell with very little to go on.
    Farmora puts the numbers in your hands. It takes the official mandi prices published by
    the Government of India and turns them into a clear picture: what your crop has sold for,
    how its price rises and falls through the year, and where it may be heading next.
    </p>

    <h2>🎯 Our mission</h2>
    <p>
    To help every farmer plan with facts instead of guesswork, so that a good crop also
    turns into a good price.
    </p>

    <h2>✨ What you can do with Farmora</h2>
    <ul>
        <li><b>See today's price.</b> Check the latest lowest, most common and highest mandi price for your crop and district.</li>
        <li><b>Look back in time.</b> Pick any past date and see what every mandi paid that day.</li>
        <li><b>Understand the seasons.</b> View the price of your crop month by month since 2015 and spot when it usually rises and falls.</li>
        <li><b>Look ahead.</b> Get an estimate for the next 12 months, with a range that shows how certain it is.</li>
        <li><b>Check if it pays.</b> Compare the estimated price with your production cost to see a possible profit or loss per quintal.</li>
        <li><b>Find your mandis.</b> See the mandis of your district on a map.</li>
        <li><b>Explore other crops.</b> Discover which other crops are trading actively near you.</li>
    </ul>

    <h2>🔄 How it works</h2>
    <ol>
        <li><b>You tell us</b> your state, district, crop and production cost.</li>
        <li><b>We fetch the prices</b> from AGMARKNET on data.gov.in, the government's own record of daily mandi prices.
            The prices are shown exactly as published.</li>
        <li><b>We summarise</b> the daily prices into one typical price for every month, starting from 2015.</li>
        <li><b>We learn the pattern.</b> Farmora studies the long-term trend and the yearly seasonal pattern of your crop
            in your district. Several forecasting methods are tried on past years, and the one that
            predicted best is used for your estimate.</li>
        <li><b>We show how reliable it is.</b> The typical error found in that test is shown right next to the result,
            so you always know how much to trust it.</li>
    </ol>

    <h2>🛠️ Built with</h2>
    <p>
    Python • Streamlit • FastAPI • Pandas • NumPy • scikit-learn • Plotly • pydeck •
    AGMARKNET (data.gov.in) • OpenStreetMap
    </p>

    <h2>⚠️ Good to know</h2>
    <ul>
        <li>Estimates are based on past mandi prices only. Weather, crop arrivals, government policy and exports are not included, so real prices can differ.</li>
        <li>Some crops are steadier than others. A crop whose price swings sharply, such as potato, is harder to predict, and the result page tells you how much to trust each estimate.</li>
        <li>The further ahead we look, the less certain the estimate. That is why the range widens over time.</li>
        <li>In some districts only a few mandis report prices, so the data can be thin.</li>
        <li>Map positions come from OpenStreetMap. When the exact market is not mapped, the town centre is shown.</li>
        <li>Crop suggestions are based on market activity, not on soil or farming advice.</li>
        <li>Farmora is a planning aid, not financial advice. Please confirm prices at your local mandi before you decide.</li>
    </ul>

    <h2>👨‍💻 Meet the developer</h2>
    <p>
    Farmora is built by <b>Chirag</b> –
    <a href="https://github.com/Chirag0071" style="color:#ffb703">github.com/Chirag0071</a><br>
    Open source under the MIT License.
    </p>

    </div>
    """,
    unsafe_allow_html=True
)