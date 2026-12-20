
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
import pandas as pd

st.set_page_config(page_title="GOLD AI", layout="wide")

st.markdown("""
<style>
.stApp {background:#080d18;color:white}
h1 {color:#f5c542;text-align:center}
</style>
""", unsafe_allow_html=True)

st.title("🥇 GOLD AI PLATFORM")
st.caption("ICT + SMC | XAUUSD LIVE ANALYSIS")

tf = st.selectbox("Timeframe", ["M5", "M15", "H1"])

intervals = {"M5":"5m", "M15":"15m", "H1":"60m"}
periods = {"M5":"5d", "M15":"30d", "H1":"60d"}

@st.cache_data(ttl=30)
def get_data(interval, period):
    data = yf.download(
        "GC=F",
        period=period,
        interval=interval,
        progress=False
    )
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    return data.dropna()

if st.button("🔄 ANALYZE MARKET"):
    st.cache_data.clear()

try:
    df = get_data(intervals[tf], periods[tf])

    if df.empty:
        st.error("Grafik ma'lumotlari topilmadi.")
    else:
        fig = go.Figure(data=[go.Candlestick(
            x=df.index,
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            name="XAUUSD"
        )])

        fig.update_layout(
            template="plotly_dark",
            height=550,
            xaxis_rangeslider_visible=False,
            title="GOLD LIVE CHART"
        )

        st.plotly_chart(fig, use_container_width=True)

        price = float(df["Close"].iloc[-1])
        st.metric("Gold futures price", f"${price:.2f}")

        st.info("WAIT — Qo‘shimcha ICT/SMC tasdig‘i kutilmoqda.")

except Exception as e:
    st.error(f"Xatolik: {e}")
