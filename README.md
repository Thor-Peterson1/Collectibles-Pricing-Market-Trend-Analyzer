# Collectibles-Pricing-Market-Trend-Analyzer

# 📈 Collectibles Pricing & Market Trend Analyzer

An interactive data analysis and AI-powered web application for evaluating collectible sold comps, estimating net profit margins after fees, and generating structured **Buy / Hold / Sell** recommendations.

## Key Features
- **Sold Comps Analytics:** Calculates average price, median price, volatility (standard deviation), net profit after platform/shipping fees, and ROI.
- **Interactive Trend Charts:** Visualizes historical pricing and item conditions with Plotly.
- **Structured AI Insights:** Uses Groq's LLM API in JSON mode to return consistent `BUY` / `HOLD` / `SELL` verdicts, confidence ratings, target list prices, and risk factors.
- **CSV Upload Support:** Includes built-in sample data and accepts custom CSVs with columns `date, item, condition, sold_price`.

## Tech Stack
- **Language:** Python 3
- **UI & Deployment:** Streamlit, Streamlit Community Cloud
- **Data & Visualization:** pandas, Plotly
- **AI Engine:** Groq API (JSON mode)

## Running Locally
1. Install dependencies: `pip install -r requirements.txt`
2. Create `.streamlit/secrets.toml` with `GROQ_API_KEY = "your_key_here"`
3. Run the app: `streamlit run app.py`
