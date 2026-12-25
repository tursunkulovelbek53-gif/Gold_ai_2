
import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.graph_objects as go
from datetime import datetime

st.set_page_config(
    page_title="GOLD AI PRO",
    page_icon="🥇",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background: #090b10;
    color: #f5f5f5;
}
section[data-testid="stSidebar"] {
    background: #11151d;
}
h1, h2, h3 {
    color: #e8bd58 !important;
}
.metric-card {
    background: #151b25;
    border: 1px solid #a98235;
    border-radius: 12px;
    padding: 15px;
    margin-bottom: 10px;
}
.signal {
    font-size: 30px;
    font-weight: bold;
    color: #e8bd58;
}
</style>
""", unsafe_allow_html=True)

st.title("🥇 GOLD AI PRO")
st.caption("REAL MARKET DATA • HYBRID ICT / SMC ANALYSIS")

with st.sidebar:
    st.header("⚙️ SETTINGS")
    timeframe = st.selectbox(
        "Timeframe",
        ["M5", "M15", "H1"]
    )
    candles = st.slider(
        "Grafikdagi shamlar",
        50, 300, 150
    )
    refresh = st.button("🔄 Yangilash", use_container_width=True)
    st.caption("Manba: Yahoo Finance GC=F")
    st.caption("Ma'lumotlar kechikishi mumkin.")

@st.cache_data(ttl=60)
def load_data():
    raw = yf.download(
        "GC=F",
        period="5d",
        interval="5m",
        progress=False,
        auto_adjust=False
    )

    if raw is None or raw.empty:
        return pd.DataFrame()

    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)

    required = ["Open", "High", "Low", "Close"]
    if not all(c in raw.columns for c in required):
        return pd.DataFrame()

    raw = raw[required].copy()
    raw = raw.apply(pd.to_numeric, errors="coerce")
    raw = raw.dropna()

    return raw

def prepare_timeframe(df, tf):
    if tf == "M5":
        return df.copy()

    rule = "15min" if tf == "M15" else "1h"

    result = df.resample(rule).agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last"
    }).dropna()

    return result

def analyze(df):
    d = df.copy()

    d["EMA20"] = d["Close"].ewm(span=20).mean()
    d["EMA50"] = d["Close"].ewm(span=50).mean()

    d["ATR"] = (
        d["High"].sub(d["Low"])
        .rolling(14).mean()
    )

    d["PreviousHigh"] = d["High"].shift(1)
    d["PreviousLow"] = d["Low"].shift(1)

    last = d.iloc[-1]
    prev = d.iloc[-2]

    price = float(last["Close"])
    atr = float(last["ATR"]) if pd.notna(last["ATR"]) else 0

    bullish = 0
    bearish = 0
    events = []

    # Trend
    if last["EMA20"] > last["EMA50"]:
        bullish += 1
        trend = "BULLISH"
    elif last["EMA20"] < last["EMA50"]:
        bearish += 1
        trend = "BEARISH"
    else:
        trend = "NEUTRAL"

    # Market structure
    recent_high = d["High"].iloc[-21:-1].max()
    recent_low = d["Low"].iloc[-21:-1].min()

    if price > recent_high:
        bullish += 2
        events.append("Bullish BOS")
    elif price < recent_low:
        bearish += 2
        events.append("Bearish BOS")

    # Liquidity sweep
    if (
        last["Low"] < prev["Low"]
        and last["Close"] > prev["Low"]
        and last["Close"] > last["Open"]
    ):
        bullish += 2
        events.append("Sell-side liquidity sweep")

    if (
        last["High"] > prev["High"]
        and last["Close"] < prev["High"]
        and last["Close"] < last["Open"]
    ):
        bearish += 2
        events.append("Buy-side liquidity sweep")

    # Fair Value Gap
    fvg_bull = None
    fvg_bear = None

    if len(d) >= 3:
        a = d.iloc[-3]
        c = d.iloc[-1]

        if c["Low"] > a["High"]:
            fvg_bull = (float(a["High"]), float(c["Low"]))
            events.append("Bullish FVG")

        if c["High"] < a["Low"]:
            fvg_bear = (float(c["High"]), float(a["Low"]))
            events.append("Bearish FVG")

    # Signal
    if bullish >= 3 and bullish > bearish:
        signal = "BUY"
        entry = price
        sl = price - max(atr * 1.5, price * 0.001)
        tp = price + (entry - sl) * 2

    elif bearish >= 3 and bearish > bullish:
        signal = "SELL"
        entry = price
        sl = price + max(atr * 1.5, price * 0.001)
        tp = price - (sl - entry) * 2

    else:
        signal = "WAIT"
        entry = sl = tp = None

    confidence = min(
        95,
        int(50 + abs(bullish - bearish) * 10)
    )

    d["RecentHigh"] = recent_high
    d["RecentLow"] = recent_low

    return {
        "data": d,
        "price": price,
        "trend": trend,
        "signal": signal,
        "entry": entry,
        "sl": sl,
        "tp": tp,
        "confidence": confidence,
        "events": events,
        "bullish": bullish,
        "bearish": bearish,
        "fvg_bull": fvg_bull,
        "fvg_bear": fvg_bear
    }

# Data loading
try:
    with st.spinner("Bozor ma'lumotlari yuklanmoqda..."):
        base = load_data()

    if base.empty:
        st.error("Bozor ma'lumotlari kelmadi. Keyinroq qayta urinib ko'ring.")
        st.stop()

    df = prepare_timeframe(base, timeframe)

    if len(df) < 55:
        st.error("Tahlil uchun yetarli tarixiy shamlar mavjud emas.")
        st.stop()

    result = analyze(df)

except Exception as e:
    st.error("Ma'lumotlarni yuklash yoki tahlil qilishda xatolik.")
    st.code(str(e))
    st.stop()

# Header metrics
st.caption(
    "Oxirgi yangilanish: " +
    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
)

c1, c2, c3 = st.columns(3)

with c1:
    st.metric("GOLD PRICE", f"${result['price']:,.2f}")

with c2:
    st.metric("MARKET TREND", result["trend"])

with c3:
    st.metric("AI SIGNAL", result["signal"])

st.divider()

# Signal panel
st.subheader("🧠 HYBRID ICT + SMC ANALYSIS")

s1, s2, s3 = st.columns(3)

with s1:
    st.markdown("**SIGNAL**")
    st.markdown(
        f"<div class='metric-card'><div class='signal'>{result['signal']}</div></div>",
        unsafe_allow_html=True
    )

with s2:
    st.markdown("**TREND**")
    st.markdown(
        f"<div class='metric-card'><div class='signal'>{result['trend']}</div></div>",
        unsafe_allow_html=True
    )

with s3:
    st.markdown("**CONFIDENCE SCORE**")
    st.markdown(
        f"<div class='metric-card'><div class='signal'>{result['confidence']}%</div></div>",
        unsafe_allow_html=True
    )

# Entry SL TP
st.subheader("🎯 TRADE LEVELS")

a, b, c = st.columns(3)

a.metric(
    "ENTRY",
    f"{result['entry']:.2f}" if result["entry"] is not None else "WAIT"
)
b.metric(
    "STOP LOSS",
    f"{result['sl']:.2f}" if result["sl"] is not None else "—"
)
c.metric(
    "TAKE PROFIT",
    f"{result['tp']:.2f}" if result["tp"] is not None else "—"
)

st.divider()

# Chart
st.subheader(f"📊 LIVE GOLD CHART — {timeframe}")

chart = result["data"].tail(candles)

fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=chart.index,
    open=chart["Open"],
    high=chart["High"],
    low=chart["Low"],
    close=chart["Close"],
    name="GOLD"
))

fig.add_trace(go.Scatter(
    x=chart.index,
    y=chart["EMA20"],
    name="EMA 20",
    line=dict(width=1)
))

fig.add_trace(go.Scatter(
    x=chart.index,
    y=chart["EMA50"],
    name="EMA 50",
    line=dict(width=1)
))

# Liquidity levels
fig.add_hline(
    y=float(result["data"]["RecentHigh"].iloc[-1]),
    line_dash="dot",
    annotation_text="Liquidity High"
)

fig.add_hline(
    y=float(result["data"]["RecentLow"].iloc[-1]),
    line_dash="dot",
    annotation_text="Liquidity Low"
)

# FVG zones
if result["fvg_bull"]:
    low, high = result["fvg_bull"]
    fig.add_hrect(
        y0=low, y1=high,
        fillcolor="green",
        opacity=0.16,
        line_width=0,
        annotation_text="Bullish FVG"
    )

if result["fvg_bear"]:
    low, high = result["fvg_bear"]
    fig.add_hrect(
        y0=low, y1=high,
        fillcolor="red",
        opacity=0.16,
        line_width=0,
        annotation_text="Bearish FVG"
    )

# Trade lines
for value, name in [
    (result["entry"], "ENTRY"),
    (result["sl"], "SL"),
    (result["tp"], "TP")
]:
    if value is not None:
        fig.add_hline(
            y=value,
            line_dash="dash",
            annotation_text=f"{name}: {value:.2f}"
        )

fig.update_layout(
    template="plotly_dark",
    height=650,
    xaxis_rangeslider_visible=False,
    paper_bgcolor="#090b10",
    plot_bgcolor="#090b10",
    font=dict(color="#f5f5f5"),
    margin=dict(l=10, r=10, t=35, b=10),
    legend=dict(orientation="h", y=1.02)
)

st.plotly_chart(
    fig,
    use_container_width=True,
    config={
        "staticPlot": True,
        "displayModeBar": False,
        "scrollZoom": False
    }
)

# Analysis details
st.subheader("🔍 MARKET STRUCTURE")

if result["events"]:
    for event in result["events"]:
        st.write("•", event)
else:
    st.info("Hozircha aniq ICT/SMC hodisasi aniqlanmadi.")

st.write("Bullish score:", result["bullish"])
st.write("Bearish score:", result["bearish"])

st.divider()

st.warning(
    "Bu dastlabki algoritmik prototip. Signal kafolatlanmaydi. "
    "FVG va liquidity avtomatik aniqlanishi dastlabki qoidalar asosida. "
    "Order Block, CHoCH va to'liq ICT tasdig'i hali yakuniy emas. "
    "Avval demo hisobda tekshiring."
)

st.caption("GOLD AI PRO • Personal Trading Analytics")

