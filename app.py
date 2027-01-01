import json
import re
import pandas as pd
import plotly.express as px
import streamlit as st
from groq import Groq

st.set_page_config(page_title="Collectibles Business Copilot", page_icon="📈", layout="wide")

if "GROQ_API_KEY" not in st.secrets:
    st.error("Missing GROQ_API_KEY in Streamlit Secrets.")
    st.stop()

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

st.title("📈 Collectibles Business Copilot")
st.caption("Evaluate potential card buys in seconds and analyze your real eBay Seller Hub CSV exports.")

# --- SIDEBAR: Fee Settings ---
st.sidebar.header("⚙️ Default Selling Costs")
platform_fee_pct = st.sidebar.slider("Platform Fee (%)", 0.0, 20.0, 13.25, 0.25)
fixed_fee = st.sidebar.number_input("Fixed Order Fee ($)", 0.0, 2.0, 0.40, 0.05)
shipping_cost = st.sidebar.number_input("Avg. Shipping + Supplies ($)", 0.0, 25.0, 4.50, 0.25)

# --- TABS ---
tab_deal, tab_ebay = st.tabs(["🃏 Quick Deal Checker", "📊 eBay CSV Performance Analyzer"])

# ==========================================
# TAB 1: QUICK DEAL CHECKER (BUY/HOLD/SELL)
# ==========================================
with tab_deal:
    st.subheader("Evaluate a Card Deal")
    col1, col2, col3 = st.columns(3)
    with col1:
        card_name = st.text_input("Card / Item Name", placeholder="e.g., Umbreon VMAX Alt Art")
    with col2:
        condition = st.selectbox("Condition", ["NM", "LP", "MP", "HP", "Damaged", "Graded (PSA/CGC)"])
    with col3:
        ask_price = st.number_input("Price You Found It For ($)", min_value=0.0, value=40.0, step=1.0)

    col_m1, col_m2 = st.columns([1, 2])
    with col_m1:
        est_market_price = st.number_input(
            "Est. Market / Sold Comp Price ($)",
            min_value=0.0,
            value=60.0,
            step=1.0,
            help="Enter the going rate from TCGplayer, PriceCharting, or eBay solds."
        )
    with col_m2:
        quick_comps = st.text_input(
            "Optional: Recent Sold Comps (comma-separated)",
            placeholder="e.g., 55, 58, 62, 60"
        )

    # Parse optional comps list to refine market price
    comp_values = []
    if quick_comps.strip():
        for token in quick_comps.split(","):
            cleaned = re.sub(r"[^0-9.]", "", token.strip())
            if cleaned:
                comp_values.append(float(cleaned))

    used_market_price = sum(comp_values) / len(comp_values) if comp_values else est_market_price
    net_sale = used_market_price * (1 - platform_fee_pct / 100) - fixed_fee - shipping_cost
    est_profit = net_sale - ask_price
    roi_pct = (est_profit / ask_price * 100) if ask_price > 0 else 0.0
    break_even_buy = max(0.0, net_sale)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Target Sold Price", f"${used_market_price:,.2f}")
    m2.metric("Break-Even Buy Price", f"${break_even_buy:,.2f}")
    m3.metric("Est. Net Profit", f"${est_profit:,.2f}")
    m4.metric("Est. ROI", f"{roi_pct:.1f}%")

    if st.button("🤖 Get AI Buy / Hold / Sell Verdict", type="primary"):
        if not card_name.strip():
            st.warning("Enter a card or item name first.")
        else:
            payload = {
                "card_name": card_name,
                "condition": condition,
                "ask_price": ask_price,
                "market_price_used": round(used_market_price, 2),
                "comps_entered": comp_values,
                "net_after_fees_and_shipping": round(net_sale, 2),
                "est_net_profit": round(est_profit, 2),
                "est_roi_pct": round(roi_pct, 1),
            }
            prompt = f"""
            Evaluate this collectible deal and return a JSON object with exactly these keys:
            - "verdict": "BUY", "HOLD", or "SELL" (or "PASS")
            - "confidence": "Low", "Medium", or "High"
            - "reasoning": 2 concise sentences explaining why based on condition, margin, and ROI
            - "max_recommended_buy": numeric max price to pay for a solid flip margin
            - "action_tips": list of 2 short bullet strings (negotiation, grading, or timing tips)

            Deal Data:
            {json.dumps(payload)}
            """
            with st.spinner("Evaluating deal..."):
                completion = client.chat.completions.create(
                    model="openai/gpt-oss-20b",
                    messages=[
                        {"role": "system", "content": "You are a data-driven collectibles dealer analyst. Respond strictly in valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"}
                )
                result = json.loads(completion.choices[0].message.content)

            st.markdown(f"### Verdict: `{result['verdict']}` (Confidence: {result['confidence']})")
            st.write(result["reasoning"])
            st.metric("Max Recommended Buy Price", f"${float(result['max_recommended_buy']):,.2f}")
            st.markdown("**Action Tips:**")
            for tip in result["action_tips"]:
                st.markdown(f"- {tip}")

# ==========================================
# TAB 2: EBAY CSV PERFORMANCE ANALYZER
# ==========================================
with tab_ebay:
    st.subheader("Upload Your eBay Seller Hub CSV")
    st.caption("Download from **Seller Hub → Orders → Download report** (or **Reports → Download**).")

    ebay_file = st.file_uploader("Upload eBay CSV Report", type=["csv"], key="ebay_csv_uploader")

    def read_ebay_csv(uploaded_file):
        """Scans past eBay's top metadata rows to find the real header row."""
        uploaded_file.seek(0)
        lines = uploaded_file.read().decode("utf-8-sig", errors="replace").splitlines()
        header_idx = 0
        header_keywords = ["item title", "sold for", "order number", "gross transaction", "total price", "transaction creation date"]
        for i, line in enumerate(lines[:30]):
            low = line.lower()
            if sum(1 for kw in header_keywords if kw in low) >= 1 and "," in line:
                header_idx = i
                break
        uploaded_file.seek(0)
        df = pd.read_csv(uploaded_file, skiprows=header_idx)
        return df.loc[:, ~df.columns.str.contains("^Unnamed", na=False)]

    def clean_currency(series):
        return (
            series.astype(str)
            .str.replace("$", "", regex=False)
            .str.replace(",", "", regex=False)
            .str.replace("--", "0", regex=False)
            .str.strip()
            .pipe(pd.to_numeric, errors="coerce")
            .fillna(0.0)
        )

    def find_best_col(columns, exact_prefs, partial_prefs):
        low_map = {c.lower().strip(): c for c in columns}
        for p in exact_prefs:
            if p in low_map:
                return low_map[p]
        for c in columns:
            cl = c.lower()
            if any(p in cl for p in partial_prefs):
                return c
        return columns[0]

    if ebay_file:
        raw_df = read_ebay_csv(ebay_file)
        cols = raw_df.columns.tolist()

        # Silently auto-detect the right columns
        auto_title = find_best_col(
            cols,
            ["item title", "title", "item name"],
            ["item title", "title", "item name", "description"]
        )
        auto_price = find_best_col(
            cols,
            ["sold for", "total price", "item subtotal", "gross transaction amount"],
            ["sold for", "total price", "gross transaction", "subtotal", "net amount"]
        )
        auto_date = find_best_col(
            cols,
            ["sale date", "sold on date", "transaction creation date", "paid on date"],
            ["sale date", "sold on", "transaction creation", "paid on", "date"]
        )

        # Hide column overrides in a collapsed box so the main UI stays clean
        with st.expander("⚙️ Wrong columns detected? Override here"):
            title_col = st.selectbox("Item Name Column", cols, index=cols.index(auto_title))
            price_col = st.selectbox("Sale Price Column", cols, index=cols.index(auto_price))
            date_col = st.selectbox("Sale Date Column", cols, index=cols.index(auto_date))

        work_df = pd.DataFrame({
            "title": raw_df[title_col].astype(str).str.strip(),
            "amount": clean_currency(raw_df[price_col]),
            "date": pd.to_datetime(raw_df[date_col], errors="coerce")
        })

        # Remove blank/summary/zero rows
        work_df = work_df[
            (work_df["title"] != "")
            & (work_df["title"].str.lower() != "nan")
            & (work_df["amount"] > 0)
        ]

        if work_df.empty:
            st.warning("No valid sales rows found. Open 'Override here' above to pick the right Item Name and Sale Price columns.")
        else:
            # --- KPI ROW ---
            total_rev = work_df["amount"].sum()
            total_sales = len(work_df)
            avg_sale = work_df["amount"].mean()

            k1, k2, k3 = st.columns(3)
            k1.metric("Total Revenue", f"${total_rev:,.2f}")
            k2.metric("Total Sold Rows", f"{total_sales:,}")
            k3.metric("Average Sale Price", f"${avg_sale:,.2f}")

            st.markdown("---")

            # --- CLEAN GRAPH VIEW SELECTOR ---
            view_choice = st.selectbox(
                "📊 Choose What to View:",
                [
                    "📈 Sales Over Time (Monthly)",
                    "🏆 Biggest Single Sales",
                    "💰 Best Items by Total Revenue",
                    "📦 Most Frequently Sold"
                ]
            )

            top_highest = work_df.sort_values("amount", ascending=False).head(10)
            grouped = (
                work_df.groupby("title", as_index=False)
                .agg(total_revenue=("amount", "sum"), units_sold=("amount", "count"), avg_price=("amount", "mean"))
                .sort_values("total_revenue", ascending=False)
            )

            if view_choice == "📈 Sales Over Time (Monthly)":
                dated_df = work_df.dropna(subset=["date"]).copy()
                if dated_df.empty:
                    st.info("No valid dates found in the selected date column. Try picking the date column in 'Override here'.")
                else:
                    dated_df["month"] = dated_df["date"].dt.to_period("M").dt.to_timestamp()
                    monthly = dated_df.groupby("month", as_index=False).agg(revenue=("amount", "sum"), sales=("amount", "count"))
                    fig = px.bar(
                        monthly, x="month", y="revenue",
                        title="Total Sales Revenue by Month",
                        labels={"month": "Month", "revenue": "Revenue ($)"},
                        text_auto="$.2s"
                    )
                    st.plotly_chart(fig, use_container_width=True)

            elif view_choice == "🏆 Biggest Single Sales":
                fig = px.bar(
                    top_highest, x="amount", y="title", orientation="h",
                    title="Top 10 Biggest Single Sales",
                    labels={"amount": "Sold For ($)", "title": "Item"}
                )
                fig.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(fig, use_container_width=True)

            elif view_choice == "💰 Best Items by Total Revenue":
                fig = px.bar(
                    grouped.head(10), x="total_revenue", y="title", orientation="h",
                    title="Top 10 Items by Total Revenue",
                    labels={"total_revenue": "Total Revenue ($)", "title": "Item"}
                )
                fig.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(fig, use_container_width=True)

            elif view_choice == "📦 Most Frequently Sold":
                top_qty = grouped.sort_values("units_sold", ascending=False).head(10)
                fig = px.bar(
                    top_qty, x="units_sold", y="title", orientation="h",
                    title="Top 10 Most Frequently Sold Items",
                    labels={"units_sold": "Units Sold", "title": "Item"}
                )
                fig.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(fig, use_container_width=True)

            with st.expander("📋 View Top Items Table"):
                st.dataframe(grouped.head(20), use_container_width=True)

            if st.button("🤖 Generate AI Store Recommendations", type="primary"):
                stats_summary = {
                    "total_revenue": round(total_rev, 2),
                    "total_sales": total_sales,
                    "avg_sale_price": round(avg_sale, 2),
                    "top_5_by_revenue": grouped.head(5).to_dict(orient="records"),
                    "top_5_highest_single_sales": top_highest.head(5)[["title", "amount"]].to_dict(orient="records"),
                }
                rec_prompt = f"""
                Analyze this eBay collectibles store performance summary and return a JSON object with:
                - "summary": 2 sentences on overall store health and price tier
                - "restock_focus": list of 3 specific patterns or item types to source more of (based on actual item titles)
                - "optimization_tips": list of 3 actionable pricing, bundling, or listing tips

                Data:
                {json.dumps(stats_summary)}
                """
                with st.spinner("Analyzing store performance..."):
                    completion = client.chat.completions.create(
                        model="openai/gpt-oss-20b",
                        messages=[
                            {"role": "system", "content": "You are an e-commerce collectibles business advisor. Respond strictly in valid JSON."},
                            {"role": "user", "content": rec_prompt}
                        ],
                        response_format={"type": "json_object"}
                    )
                    recs = json.loads(completion.choices[0].message.content)

                st.write(recs["summary"])
                r1, r2 = st.columns(2)
                with r1:
                    st.markdown("**What to Source / Restock More Of:**")
                    for item in recs["restock_focus"]:
                        st.markdown(f"- {item}")
                with r2:
                    st.markdown("**Pricing & Listing Tips:**")
                    for tip in recs["optimization_tips"]:
                        st.markdown(f"- {tip}")

        with st.expander("Preview Raw Uploaded CSV"):
            st.dataframe(raw_df.head(15), use_container_width=True)
    else:
        st.info("Upload an eBay CSV report above to unlock revenue KPIs, charts, and AI store recommendations.")
