# 🌾 Farmora: Crop Price Forecasting for Indian Farmers

Farmora helps farmers plan what to grow and when to sell using real mandi prices. Choose a state, district and crop, enter your production cost, and Farmora shows the latest price, the price history since 2015, an estimate for the next 12 months, a possible profit or loss per quintal, and the mandis of your district on a map.

All prices come from the official **AGMARKNET** dataset on [data.gov.in](https://data.gov.in). Farmora never invents a price. The forecast is built only from those past prices and comes with an honest accuracy figure.

> **Disclaimer:** estimates are based on past mandi prices only (no weather, arrivals or policy data). They are not guaranteed prices, financial advice or farming advice. Always confirm with your local mandi.

---

## Features

| Feature | What it does |
|---|---|
| **Latest mandi price** | Lowest, most common (modal) and highest price in ₹ per quintal |
| **Past-date lookup** | Optional: prices on a chosen date, per market, variety and grade. The chart and forecast then use only data up to that date |
| **Price journey chart** | One column per month since 2015: past (blue), latest price (amber), next 12 months (green) with a range bar on each forecast month |
| **Forecast reliability note** | Typical error of the chosen method, found by testing it on past years, and how it compares with "the price stays the same" |
| **Profit / loss estimate** | Average estimated price compared with your production cost |
| **Mandi map** | Mandis of the district on a map (OpenStreetMap). A market whose position is not found is left out, never placed at a made-up spot |
| **Crop suggestions** | Other crops in the district ranked by market activity |

---

## How it works

```
 Predict page ──▶ Result page ──▶ FastAPI backend ──▶ data.gov.in (AGMARKNET)
 (state, district,   │               │                  OpenStreetMap
  crop, cost, date)  │               ├─ /price-history     (Nominatim + Overpass)
                     │               ├─ /market-locations
                     └─▶ Suggestions ├─ /crop-suggestions
                                     └─ /locations/states, /locations/districts
```

1. **Fetch.** The backend downloads all daily records for the crop and district from two AGMARKNET datasets (live and historical archive, back to 2002). Pages are fetched in parallel with a shared rate-limit cool-down and a time limit. A page skipped by the time limit is counted as failed and reported.
2. **Clean.** Rows with missing dates or non-positive prices are dropped. Daily prices become one **median modal price per month** (from 2015). A month with fewer than 3 records is treated as missing and interpolated. Only isolated spikes far from their neighbours are pulled back to the local level. No month is removed.
3. **Learn the pattern.** Several methods are tried: damped Holt trend, seasonal Holt, seasonal naive, Random Forest, Extra Trees and a Random Forest and Extra Trees blend.
4. **Choose by testing.** Each method is tested on past years using a **rolling backtest** (up to 16 start points, every 3 months, each with a full 12-month future). The method with the lowest error is used. If the two best are close, they are averaged.
5. **Show the uncertainty.** The backtest errors set the low and high range for every forecast month (about 80 % of past errors fall inside it). The typical error and the comparison with the "price stays the same" baseline are shown on the result page.

### Crop suggestions
For each crop in the district over the last 12 months: `score = 0.30·records + 0.25·(markets·5) + 0.25·(average price/100) + 0.20·trend %` (each term capped). It is a market-activity indicator, not a recommendation of what to grow.

---

## Tested results

Measured by the app's own backtest on real AGMARKNET data (December 2026). Numbers change as new prices arrive.

| Crop, district | Typical error (1 to 12 months ahead) | Versus "price stays the same" |
|---|---|---|
| Bajra, Agra (steady price) | about ±9.9 % | about the same (3 % worse) |
| Potato, Mathura (volatile price) | about ±36 % | 18 % better |

What this shows: season matters a lot for potato, so the seasonal method helps. For bajra, long-term price changes (such as MSP rises) matter more than season, so no method clearly beats the simple baseline. Farmora shows this on the result page instead of hiding it.

---

## Tech stack

- **Language:** Python 3.11
- **Frontend:** Streamlit, Plotly (charts), pydeck (map)
- **Backend:** FastAPI, Uvicorn
- **Data and ML:** pandas, NumPy, scikit-learn
- **Data sources:** AGMARKNET on [data.gov.in](https://data.gov.in), OpenStreetMap (Nominatim and Overpass)

---

## Project structure

```
Farmora-AI/
├── app.py                      # Streamlit entry: page config, CSS, navigation
├── pages/
│   ├── home.py                 # Landing page
│   ├── predict.py              # Input form
│   ├── result.py               # Prices, chart, reliability note, map, profit/loss
│   ├── suggestions.py          # Crop suggestions
│   ├── help.py                 # How-to and troubleshooting
│   └── about.py                # Project information
├── backend/
│   ├── main.py                 # FastAPI app and endpoints
│   └── services/
│       ├── agmarknet.py        # API client, parallel fetch, monthly history
│       ├── forecasting.py      # Models, backtest, prediction intervals
│       ├── geocoding.py        # Mandi name to map position (Nominatim + Overpass)
│       └── recommendations.py  # Crop scoring
├── utils/
│   ├── crops.py                # Crop list and AGMARKNET name aliases
│   └── charts.py               # Price chart and map
├── tools/check_api.py          # Quick API check
├── verify_data.py              # Audit of monthly prices per crop and district
├── assets/cornfield.jpg        # Background image
├── requirements.txt
└── LICENSE
```

---

## Setup

### 1. Prerequisites
- Python 3.11
- A free API key from [data.gov.in](https://data.gov.in) (register, then *My Account*, then API key)

### 2. Install
```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure
Create a file named `.env` in the project root:
```
AGMARKNET_API_KEY=your_data_gov_in_api_key
FARMORA_API_BASE=http://127.0.0.1:8000
```

Optional settings:

| Variable | Default | Meaning |
|---|---|---|
| `AGMARKNET_MAX_FETCH_SECONDS` | `90` | Time limit for downloading one crop's history. Use `300` for a complete download |
| `AGMARKNET_WORKERS` | `3` | Parallel requests. Lower it (for example `2`) if you see rate-limit messages |
| `AGMARKNET_MAX_RECORDS` | `100000` | Maximum records per dataset |
| `AGMARKNET_PAGE_SIZE` | `1000` | Records requested per call |
| `AGMARKNET_RESOURCE_ID` | live dataset id | Override the live-price dataset |
| `FARMORA_HISTORY_START_YEAR` | `2015` | First year of the monthly history |
| `NOMINATIM_EMAIL` | none | Contact address for OpenStreetMap, as their policy asks |
| `FARMORA_MARKET_RADIUS_M` | `6000` | How far around a town to look for the mandi |
| `GOOGLE_MAPS_API_KEY` | none | Optional, for more accurate map positions (billing required) |

### 4. Run (two terminals, from the project root)
```bash
# Terminal 1: backend
uvicorn backend.main:app --port 8000

# Terminal 2: frontend
streamlit run app.py
```
Open http://localhost:8501. The first report for a new crop and district can take a few minutes while the history downloads. Repeat visits the same day are much faster.

### Check your data (optional)
Edit the crop, state and district at the top of `verify_data.py`, then run `python verify_data.py`. It prints, for every month, how many records and mandis it has and whether the month was interpolated, and saves `monthly_audit.csv`.

---
## Workflow

```mermaid
flowchart TD
    A([Start: farmer opens Farmora]) --> B["Predict page<br/>choose state, district, crop,<br/>production cost, optional past date"]
    B --> C{"All required<br/>fields filled?"}
    C -- No --> B
    C -- Yes --> D["Result page sends request<br/>POST /price-history"]

    D --> E["Fetch daily prices from AGMARKNET<br/>live dataset + historical archive<br/>pages in parallel, rate-limit aware"]
    E --> F["Clean data<br/>drop missing dates and zero prices,<br/>remove duplicates"]
    F --> G["Monthly history from 2015<br/>median modal price per month<br/>sparse months interpolated, none removed"]

    G --> H["Try several forecasting methods<br/>damped trend · seasonal Holt · seasonal naive ·<br/>Random Forest · Extra Trees · blend"]
    H --> I["Rolling backtest on past years<br/>up to 16 start points, 12 months ahead"]
    I --> J["Pick the lowest-error method<br/>average the top two if close"]
    J --> K["Forecast next 12 months<br/>+ low / high range from backtest errors"]

    K --> L["Response to the Result page"]
    L --> M["Latest price<br/>lowest · most common · highest"]
    L --> N["Price journey chart<br/>past · latest · 12-month estimate with range"]
    L --> O["Reliability note<br/>typical error vs 'price stays the same'"]
    L --> P["Profit / loss<br/>average estimate minus production cost"]

    D -. "in parallel" .-> Q["POST /market-locations"]
    Q --> R["Find the town (Nominatim)"]
    R --> S["Find the real mandi nearby (Overpass)"]
    S --> T{"Mandi found?"}
    T -- Yes --> U["Red dot at the mandi"]
    T -- "Only the town" --> V["Dot at town centre,<br/>marked (town area)"]
    T -- Nothing --> W["Market left out,<br/>no made-up point"]

    P --> X["Optional: View Crop Suggestions<br/>POST /crop-suggestions<br/>score = records, markets, price, trend"]
    M --> Y([Farmer decides what to grow and when to sell])
    N --> Y
    O --> Y
    P --> Y
    U --> Y
    V --> Y
```

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service check |
| GET | `/locations/states` | States confirmed by AGMARKNET |
| GET | `/locations/districts?state=` | Districts of a state |
| POST | `/price-history` | Latest price, selected-date records, monthly history, 12-month forecast and forecast info |
| POST | `/market-locations` | Mandi names with coordinates for the map |
| POST | `/crop-suggestions` | Ranked crops for a district |

Interactive docs: http://127.0.0.1:8000/docs

---
## System architecture

```mermaid
flowchart LR
    U([Farmer / User<br/>Browser])

    subgraph FE["Frontend: Streamlit (app.py)"]
        direction TB
        P1["Home / About / Help"]
        P2["Predict page<br/>state, district, crop, cost, date"]
        P3["Result page<br/>prices, chart, reliability note,<br/>map, profit / loss"]
        P4["Suggestions page"]
        CH["utils/charts.py<br/>Plotly chart + pydeck map"]
    end

    subgraph BE["Backend: FastAPI (backend/main.py)"]
        direction TB
        API["Endpoints<br/>/locations/states · /locations/districts<br/>/price-history · /market-locations<br/>/crop-suggestions · /health"]
        S1["agmarknet.py<br/>parallel fetch, cleaning,<br/>monthly median history"]
        S2["forecasting.py<br/>candidate models, rolling backtest,<br/>prediction intervals"]
        S3["geocoding.py<br/>mandi name to map position"]
        S4["recommendations.py<br/>crop activity score"]
        MEM[("In-memory caches<br/>daily price data · forecasts · map positions")]
    end

    subgraph EXT["External data sources"]
        direction TB
        G1[("data.gov.in AGMARKNET<br/>live daily dataset")]
        G2[("data.gov.in AGMARKNET<br/>historical archive since 2002")]
        O1["OpenStreetMap Nominatim<br/>town / locality search"]
        O2["OpenStreetMap Overpass<br/>real mandi / marketplace"]
    end

    U --> P1
    U --> P2
    P2 --> P3
    P3 --> P4
    P3 --> CH
    P2 -- "HTTP JSON" --> API
    P3 -- "HTTP JSON" --> API
    P4 -- "HTTP JSON" --> API

    API --> S1
    API --> S2
    API --> S3
    API --> S4
    S1 --> G1
    S1 --> G2
    S4 --> S1
    S3 --> O1
    S3 --> O2
    S1 <--> MEM
    S2 <--> MEM
    S3 <--> MEM
```

## Troubleshooting

| Problem | Fix |
|---|---|
| "Couldn't reach the Farmora backend" | Start the backend and check `FARMORA_API_BASE` |
| "AGMARKNET_API_KEY is missing" | Add the key to `.env` and restart the backend |
| "No price data found" | The crop may not be traded in that district, or it is listed under another name. Try another crop or a nearby district |
| Prices on a date are empty | Mandis do not report every day. The latest available date is shown |
| Fewer records than expected | Raise `AGMARKNET_MAX_FETCH_SECONDS`, lower `AGMARKNET_WORKERS`, and check the "pages failed" line in the backend log |
| District list does not load | Wait a minute on first start, then hard refresh. Check `/locations/districts?state=...` on the backend |
| Map is slow the first time | Each market is looked up one by one (OpenStreetMap allows 1 request per second). Results are remembered while the backend runs |
| `visibility` TypeError at start | `pip install -U "streamlit>=1.56"` |

---

## Limitations

- Estimates use past mandi prices only. Weather, crop arrivals, government policy and exports are not included.
- Volatile crops (for example potato) have a large error. Estimates further ahead are less certain, which is why the range widens.
- Some AGMARKNET entries near harvest are equal to the government support price (MSP) and can look like jumps in the monthly price.
- Some districts have few reporting mandis, so the data can be thin.
- Map positions come from OpenStreetMap. If the exact mandi is not mapped, the town centre is shown, and if nothing is found the market is left out.
- The profit estimate uses the average of the next 12 months, not the price at your own selling month.

## Roadmap

- Profit and loss for a chosen selling month
- Seasonal pattern view for each crop
- Tests and a deployed live demo

## License
Released under the [MIT License](LICENSE).
