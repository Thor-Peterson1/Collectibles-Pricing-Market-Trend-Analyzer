import json
import pandas as pd
import plotly.express as px
import streamlit as st
from groq import Groq

st.set_page_config(page_title="Collectibles Market Analyzer", page_icon="📈", layout="wide")

if "GROQ_API_KEY" not in st.secrets:
    st.error("Missing GROQ_API_KEY in .streamlit/secrets.toml")
    st.stop()

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

st.title("📈 Collectibles Pricing & Market Trend Analyzer")
st.caption("Analyze sold comps, estimate net margins after fees, and get AI-backed Buy/Hold/Sell insights.")

# --- SIDEBAR: Fee & Cost Assumptions ---
st.sidebar.header("⚙️ Cost & Fee Settings")
buy_cost = st.sidebar.number_input("Your Purchase Cost ($)", min_value=0.0, value=45.0, step=1.0)
platform_fee_pct = st.sidebar.slider("Platform Fee (%)", min_value=0.0, max_value=20.0, value=13.25, step=0.25)
shipping_cost = st.sidebar.number_input("Avg. Shipping + Supplies ($)", min_value=0.0, value=5.0, step=0.5)

# --- DATA INPUT: Upload CSV or Use Sample Data ---
st.sidebar.header("📂 Sales Data")
uploaded_file = st.sidebar.file_uploader("Upload Sold Comps CSV", type=["csv"])

if uploaded_file:
    df = pd.read_csv(uploaded_file)
else:
    st.info("Using sample sold-comps data. Upload a CSV with columns `date`, `item`, `condition`, and `sold_price` to analyze your own inventory.")
    df = pd.DataFrame({
        "date": pd.date_range(end=pd.Timestamp.today(), periods=12, freq="W"),
        "item": ["Charizard Holo (Sample)"] * 12,
        "condition": ["NM", "LP", "NM", "NM", "LP", "NM", "NM", "NM", "MP", "NM", "NM", "NM"],
        "sold_price": [58, 49, 60, 62, 51, 65, 64, 68, 46, 70, 72, 75]
    })

# Clean date column for charting
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date")

# Optional item filter if CSV has multiple items
items = df["item"].unique().tolist()
selected_item = st.selectbox("Select Collectible to Analyze:", items)
item_df = df[df["item"] == selected_item].copy()

# --- CORE CALCULATIONS ---
avg_price = item_df["sold_price"].mean()
median_price = item_df["sold_price"].median()
volatility = item_df["sold_price"].std() if len(item_df) > 1 else 0.0

net_after_fees = avg_price * (1 - platform_fee_pct / 100) - shipping_cost
estimated_profit = net_after_fees - buy_cost
roi_pct = (estimated_profit / buy_cost * 100) if buy_cost > 0 else 0.0

# --- KPI METRICS ROW ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Average Sold Price", f"${avg_price:,.2f}", f"Median: ${median_price:,.2f}")
c2.metric("Price Volatility (Std Dev)", f"${volatility:,.2f}")
c3.metric("Est. Net Profit (Avg)", f"${estimated_profit:,.2f}")
c4.metric("Est. ROI", f"{roi_pct:.1f}%")

st.markdown("---")

# --- PRICE TREND CHART ---
fig = px.line(
    item_df,
    x="date",
    y="sold_price",
    markers=True,
    hover_data=["condition"],
    title=f"Sold Price Trend: {selected_item}",
    labels={"date": "Sale Date", "sold_price": "Sold Price ($)"}
)
st.plotly_chart(fig, use_container_width=True)

# --- STRUCTURED AI ANALYSIS (JSON MODE) ---
if st.button("🤖 Run AI Market Analysis", type="primary"):
    summary_stats = {
        "item": selected_item,
        "num_sales": len(item_df),
        "avg_sold_price": round(avg_price, 2),
        "median_sold_price": round(median_price, 2),
        "min_price": round(item_df["sold_price"].min(), 2),
        "max_price": round(item_df["sold_price"].max(), 2),
        "std_dev": round(volatility, 2),
        "recent_3_sales": item_df.tail(3)[["date", "condition", "sold_price"]].astype(str).to_dict(orient="records"),
        "buy_cost": buy_cost,
        "est_net_profit": round(estimated_profit, 2),
        "est_roi_pct": round(roi_pct, 1)
    }

    prompt = f"""
    Analyze these collectible sold comps and return a JSON object with exactly these keys:
    - "verdict": one of "BUY", "HOLD", or "SELL"
    - "confidence": one of "Low", "Medium", or "High"
    - "trend_summary": 1-2 sentences describing price direction and stability
    - "risk_factors": list of 2 short bullet strings
    - "suggested_list_price": a realistic numeric target listing price

    Data:
    {json.dumps(summary_stats)}
    """

    with st.spinner("Analyzing market trend..."):
        completion = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "system", "content": "You are a data-driven collectibles market analyst. Respond strictly in valid JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        result = json.loads(completion.choices[0].message.content)

    st.subheader(f"AI Verdict: `{result['verdict']}` (Confidence: {result['confidence']})")
    st.write(result["trend_summary"])

    col_a, col_b = st.columns(2)
    with col_a:
        st.metric("Suggested List Price", f"${float(result['suggested_list_price']):,.2f}")
    with col_b:
        st.markdown("**Key Risk Factors:**")
        for risk in result["risk_factors"]:
            st.markdown(f"- {risk}")

with st.expander("View Raw Comps Table"):
    st.dataframe(item_df, use_container_width=True)
