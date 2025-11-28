# streamlit_app.py
import streamlit as st
import pandas as pd
import numpy as np
import io
import base64
from datetime import datetime, timedelta
import plotly.express as px

# Try Prophet if installed; otherwise fallback to lightweight model
try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except Exception:
    PROPHET_AVAILABLE = False

st.set_page_config(page_title="Sales Forecaster", layout="wide", initial_sidebar_state="collapsed")

# ---------- CSS (shadcn-like) ----------
st.markdown(
    """
    <style>
    /* page bg */
    .reportview-container, .main {
      background: #f8fafc;
    }
    /* top navbar */
    .nav {
      display:flex; align-items:center; gap:18px; padding:14px 10px;
      border-bottom:1px solid rgba(15,23,42,0.04); background: linear-gradient(90deg,#ffffff00,#ffffff00);
    }
    .nav a { color:#0f172a; text-decoration:none; font-weight:600; }
    .brand { color:#0ea5e9; font-weight:700; font-size:20px }
    .card {
      background:white; border-radius:12px; padding:18px; box-shadow: 0 6px 18px rgba(16,24,40,0.04);
      margin-bottom:16px;
    }
    .muted { color:#64748b; font-size:13px; }
    .big-num { font-size:28px; font-weight:700; color:#0f172a; }
    .stButton>button { border-radius:10px; padding:10px 16px; }
    /* rounded input look */
    .stTextInput>div>div>input, .stSelectbox>div>div>select, .stNumberInput>div>div>input {
      border-radius:10px !important; padding:10px !important; background: #f1f5f9;
    }
    </style>
    """, unsafe_allow_html=True
)

# ---------- Top Navigation (visual only) ----------
nav_cols = st.columns([0.18, 0.82])
with nav_cols[0]:
    st.markdown('<div class="brand">Sales Forecaster</div>', unsafe_allow_html=True)
with nav_cols[1]:
    # create simple nav using radio but styled
    page = st.radio("", ["Home","Prediction","Analytics","Upload Data","History","Settings"], horizontal=True, index=1)

# ---------- Helpers ----------
def load_csv_or_excel(uploaded_file):
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    else:
        # try excel
        return pd.read_excel(uploaded_file)

def simple_forecast(df, periods):
    """
    Lightweight forecast: linear trend (polyfit degree1) + weekly seasonality avg.
    Returns DataFrame with future dates and prediction.
    """
    tmp = df.copy()
    tmp = tmp.sort_values('date')
    tmp['idx'] = np.arange(len(tmp))
    # linear trend
    coefs = np.polyfit(tmp['idx'], tmp['sales'].values, 1)
    def trend_fn(k): return coefs[0]*k + coefs[1]
    # weekly pattern: mean per weekday
    tmp['weekday'] = tmp['date'].dt.weekday
    dow_mean = tmp.groupby('weekday')['sales'].mean().to_dict()
    last_idx = tmp['idx'].iloc[-1]
    future_dates = [tmp['date'].iloc[-1] + timedelta(days=i) for i in range(1, periods+1)]
    preds = []
    for i, d in enumerate(future_dates, start=1):
        k = last_idx + i
        seasonal = dow_mean.get(d.weekday(), 0)
        tr = trend_fn(k)
        # combine: weighted average (trend dominance)
        pred = 0.7 * tr + 0.3 * seasonal
        preds.append(max(0, float(pred)))
    return pd.DataFrame({"date": future_dates, "prediction": preds})

def prophet_forecast(df, periods):
    m = Prophet()
    tmp = df.rename(columns={"date":"ds","sales":"y"})[["ds","y"]]
    m.fit(tmp)
    future = m.make_future_dataframe(periods=periods)
    forecast = m.predict(future)
    return forecast.rename(columns={"ds":"date","yhat":"prediction"})[["date","prediction","yhat_lower","yhat_upper"]]

def format_currency(x):
    return "${:,.0f}".format(x)

def download_link(df, filename="data.csv"):
    csv = df.to_csv(index=False)
    b64 = base64.b64encode(csv.encode()).decode()
    href = f'<a href="data:file/csv;base64,{b64}" download="{filename}">Download CSV</a>'
    return href

# ---------- Session state for uploaded data and history ----------
if "uploaded_df" not in st.session_state:
    st.session_state.uploaded_df = None
if "history" not in st.session_state:
    st.session_state.history = []  # list of dicts

# ---------- Pages ----------
if page == "Home":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("## Predictive Model for Sales")
    st.markdown('<div class="muted">Harness AI to forecast future sales, optimize inventory, and drive business decisions.</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    c1.markdown('<div class="card"><div class="muted">Growth Rate</div><div class="big-num">+24.5%</div></div>', unsafe_allow_html=True)
    c2.markdown('<div class="card"><div class="muted">Active Customers</div><div class="big-num">12,458</div></div>', unsafe_allow_html=True)
    c3.markdown('<div class="card"><div class="muted">Total Orders</div><div class="big-num">8,392</div></div>', unsafe_allow_html=True)

    st.markdown("<div class='card'><h3>Powerful Features</h3><div class='muted'>Everything you need to make informed decisions.</div></div>", unsafe_allow_html=True)

    # quick preview analytics if data exists
    if st.session_state.uploaded_df is not None:
        df = st.session_state.uploaded_df.copy()
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("### Quick Overview")
        # simple sales by month line
        df_month = df.resample('M', on='date')['sales'].sum().reset_index()
        fig = px.line(df_month, x='date', y='sales', title="Sales (monthly)")
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

elif page == "Upload Data":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("## Upload Data")
    st.markdown('<div class="muted">Import your sales CSV or Excel (must include <code>date</code> and <code>sales</code> columns).</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader("", type=["csv","xlsx","xls"])
    if st.button("Load Sample Demo Data"):
        dates = pd.date_range(end=pd.Timestamp.today(), periods=180)
        np.random.seed(7)
        sales = (np.linspace(500, 2000, len(dates)) + 100*np.sin(np.linspace(0, 12.56, len(dates))) + np.random.normal(0, 80, len(dates))).round(0)
        df_demo = pd.DataFrame({"date":dates, "sales":sales, "category": np.random.choice(["Electronics","Clothing","Food","Home","Sports"], size=len(dates)), "region": np.random.choice(["North","South","East","West","Central"], size=len(dates))})
        st.session_state.uploaded_df = df_demo
        st.success("Sample demo data loaded.")
    if uploaded is not None:
        try:
            df = load_csv_or_excel(uploaded)
            if "date" not in df.columns or "sales" not in df.columns:
                st.error("CSV/XLSX must contain 'date' and 'sales' columns. Column names are case-sensitive.")
            else:
                df['date'] = pd.to_datetime(df['date'])
                st.session_state.uploaded_df = df
                st.success("File loaded into session.")
                st.markdown("Preview:")
                st.dataframe(df.head(200))
        except Exception as e:
            st.error(f"Failed to read file: {e}")
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "Prediction":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("## Sales Prediction")
    st.markdown('<div class="muted">Enter product details and generate a forecast.</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    left, right = st.columns([0.48, 0.52])
    with left:
        with st.form("product_form"):
            st.markdown('<div class="card">', unsafe_allow_html=True)
            st.markdown("### Product Details")
            name = st.text_input("Product Name", value="Mobile")
            category = st.selectbox("Product Category", options=["Electronics","Clothing","Food","Home","Sports"], index=0)
            col1, col2 = st.columns([0.6,0.4])
            with col1:
                unit_price = st.number_input("Unit Price ($)", value=500.0, min_value=0.0)
            with col2:
                discount = st.number_input("Discount (%)", value=0.0, min_value=0.0, max_value=100.0)
            region = st.selectbox("Region", options=["North","South","East","West","Central"], index=0)
            season = st.selectbox("Season", options=["Spring","Summer","Autumn","Winter"], index=0)
            model_choice = st.radio("Model", ["Auto (prophet if available)","Naive (last value)","Rolling avg (7)"], index=0)
            horizon = st.slider("Forecast horizon (days)", min_value=7, max_value=365, value=30)
            generate = st.form_submit_button("Generate Prediction")
            st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("### Prediction Results")
        result_placeholder = st.empty()
        st.markdown("</div>", unsafe_allow_html=True)

    # on generate
    if generate:
        if st.session_state.uploaded_df is None:
            st.error("No dataset loaded. Go to Upload Data and upload your CSV or load sample demo data.")
        else:
            base_df = st.session_state.uploaded_df.copy()
            # filter by category/region if those columns exist
            df_filtered = base_df.copy()
            if "category" in df_filtered.columns:
                df_filtered = df_filtered[df_filtered['category'] == category]
            if "region" in df_filtered.columns:
                df_filtered = df_filtered[df_filtered['region'] == region]
            # require at least 10 rows
            if len(df_filtered) < 10:
                df_filtered = base_df.copy()  # fallback to global
            # forecast
            try:
                if model_choice.startswith("Auto") and PROPHET_AVAILABLE:
                    forecast_df = prophet_forecast(df_filtered[['date','sales']], horizon)
                    preds = forecast_df[['date','prediction']].tail(horizon).reset_index(drop=True)
                elif model_choice.startswith("Naive"):
                    last_val = df_filtered.sort_values('date')['sales'].iloc[-1]
                    future_dates = [df_filtered['date'].max() + timedelta(days=i) for i in range(1, horizon+1)]
                    preds = pd.DataFrame({"date":future_dates, "prediction":[last_val]*horizon})
                else:
                    preds = simple_forecast(df_filtered[['date','sales']], horizon)
                # basic summary
                next_sum = preds['prediction'].sum()
                next_avg = preds['prediction'].mean()
                growth_pct = ((next_avg - df_filtered['sales'].mean()) / (df_filtered['sales'].mean() + 1e-9)) * 100
                # show results
                with result_placeholder.container():
                    st.markdown(f"**Predicted sales (next {horizon} days):**  <span style='font-size:22px; font-weight:700; color:#0f172a'>{format_currency(next_sum)}</span>", unsafe_allow_html=True)
                    c1, c2, c3 = st.columns(3)
                    c1.markdown(f"<div class='muted'>Average / day</div><div class='big-num'>{format_currency(next_avg)}</div>", unsafe_allow_html=True)
                    conf = "High" if abs(growth_pct) < 15 else ("Medium" if abs(growth_pct) < 40 else "Low")
                    c2.markdown(f"<div class='muted'>Confidence</div><div class='big-num'>{conf}</div>", unsafe_allow_html=True)
                    trend = f"{growth_pct:+.1f}%"
                    c3.markdown(f"<div class='muted'>Growth</div><div class='big-num' style='color:#059669'>{trend}</div>", unsafe_allow_html=True)
                    st.markdown("---")
                    # combined chart historical + forecast
                    hist = df_filtered.sort_values('date')[['date','sales']].tail(180)
                    combined = pd.concat([hist.rename(columns={'sales':'value'}), preds.rename(columns={'prediction':'value'})])
                    fig = px.line(combined, x='date', y='value', labels={'value':'Sales','date':'Date'}, title="Sales vs Forecast")
                    st.plotly_chart(fig, use_container_width=True)
                    st.markdown("**Forecast table (first 20 rows)**")
                    st.dataframe(preds.head(20))
                    # save to history
                    st.session_state.history.append({
                        "timestamp": datetime.now().isoformat(timespec='seconds'),
                        "product": name,
                        "category": category,
                        "region": region,
                        "horizon_days": int(horizon),
                        "predicted_sum": float(next_sum),
                        "predicted_avg": float(next_avg),
                        "confidence": conf
                    })
            except Exception as e:
                st.error(f"Forecast failed: {e}")

elif page == "Analytics":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("## Analytics Dashboard")
    st.markdown('<div class="muted">Comprehensive insights into your sales performance and trends.</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.uploaded_df is None:
        st.info("No data loaded. Go to Upload Data and load a CSV or demo data to see analytics.")
    else:
        df = st.session_state.uploaded_df.copy()
        # left: overview charts
        a1, a2 = st.columns([0.6, 0.4])
        with a1:
            st.markdown('<div class="card">', unsafe_allow_html=True)
            # Sales vs Forecast (using simple model)
            df_m = df.resample('M', on='date')['sales'].sum().reset_index()
            # create a simple forecast for next 6 months from monthly totals
            if len(df_m) >= 6:
                # linear fit on months
                idx = np.arange(len(df_m))
                p = np.polyfit(idx, df_m['sales'].values, 1)
                future_idx = np.arange(len(df_m), len(df_m)+6)
                future_vals = p[0]*future_idx + p[1]
                future_dates = [df_m['date'].max() + pd.DateOffset(months=i) for i in range(1,7)]
                df_future = pd.DataFrame({"date":future_dates, "sales":future_vals})
                df_plot = pd.concat([df_m[['date','sales']], df_future])
            else:
                df_plot = df_m
            fig = px.line(df_plot, x='date', y='sales', title="Sales vs Forecast (monthly)")
            st.plotly_chart(fig, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
        with a2:
            st.markdown('<div class="card">', unsafe_allow_html=True)
            # pie by category
            if "category" in df.columns:
                cat = df.groupby('category')['sales'].sum().reset_index()
                fig2 = px.pie(cat, values='sales', names='category', title="Sales by Category")
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.markdown("No category column found.")
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("### Regional Sales Performance")
        if "region" in df.columns:
            region = df.groupby('region')['sales'].sum().reset_index()
            fig3 = px.bar(region, x='region', y='sales', title="Regional Sales Performance")
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.markdown("No region column found.")
        st.markdown("</div>", unsafe_allow_html=True)

elif page == "History":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("## Prediction History")
    st.markdown('<div class="muted">Past predictions and model outputs.</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    hist = pd.DataFrame(st.session_state.history)
    if hist.empty:
        st.info("No history yet. Generate a prediction to populate history.")
    else:
        st.dataframe(hist.sort_values('timestamp', ascending=False))
        st.markdown(download_link(hist, filename="prediction_history.csv"), unsafe_allow_html=True)
        if st.button("Clear History"):
            st.session_state.history = []
            st.experimental_rerun()

elif page == "Settings":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("## Settings")
    st.markdown("<div class='muted'>App-level settings and notes.</div>", unsafe_allow_html=True)
    st.markdown("**Prophet available:** " + ("Yes" if PROPHET_AVAILABLE else "No"))
    st.markdown("<br/>If Prophet is not installed and you want better forecasting, install `prophet` in your environment. Otherwise the app uses a robust lightweight fallback model.", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
