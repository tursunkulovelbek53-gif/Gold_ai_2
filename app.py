
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go

st.set_page_config(
    page_title="GOLD AI PRO",
    page_icon="🥇",
    layout="wide"
)

st.markdown("""
<style>
.stApp {background:#080d18;color:#ffffff}
h1 {color:#e8bd50;text-align:center}
h2,h3 {color:#e8bd50}
[data-testid="stMetric"] {
 background:#151f30;
 border:1px solid #29364b;
 padding:12px;
 border-radius:12px;
}
</style>
""", unsafe_allow_html=True)

st.title("🥇 GOLD AI PRO")
st.caption("ICT + SMC | XAUUSD MARKET ANALYSIS")

tf = st.selectbox("TIMEFRAME", ["M5", "M15", "H1"])

settings = {
    "M5": ("5m", "5d"),
    "M15": ("15m", "30d"),
    "H1": ("60m", "60d")
}

@st.cache_data(ttl=30)
def load_data(interval, period):
    d = yf.download(
        "GC=F",
        interval=interval,
        period=period,
        progress=False
    )
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    return d.dropna()

if st.button("🔄 ANALYZE MARKET"):
    st.cache_data.clear()

try:
    df = load_data(*settings[tf])

    if len(df) < 30:
        st.error("Ma'lumot yetarli emas. Keyinroq qayta urinib ko'ring.")
        st.stop()

    df = df.copy()
    df["EMA20"] = df["Close"].ewm(span=20).mean()
    df["EMA50"] = df["Close"].ewm(span=50).mean()

    high = df["High"].to_numpy(dtype=float)
    low = df["Low"].to_numpy(dtype=float)
    close = df["Close"].to_numpy(dtype=float)
    opn = df["Open"].to_numpy(dtype=float)

    price = close[-1]

    # ATR
    previous = np.roll(close, 1)
    previous[0] = close[0]
    tr = np.maximum(
        high-low,
        np.maximum(abs(high-previous), abs(low-previous))
    )
    atr = float(pd.Series(tr).rolling(14).mean().iloc[-1])

    # FVG
    fvg = []
    for i in range(2, len(df)):
        if low[i] > high[i-2]:
            fvg.append(("BULLISH FVG", high[i-2], low[i], i))
        elif high[i] < low[i-2]:
            fvg.append(("BEARISH FVG", high[i], low[i-2], i))

    # Swing points and market structure
    swings_high = []
    swings_low = []

    for i in range(2, len(df)-2):
        if high[i] > max(high[i-2:i]) and high[i] > max(high[i+1:i+3]):
            swings_high.append((i, high[i]))
        if low[i] < min(low[i-2:i]) and low[i] < min(low[i+1:i+3]):
            swings_low.append((i, low[i]))

    last_high = swings_high[-1][1] if swings_high else price
    last_low = swings_low[-1][1] if swings_low else price

    bos = "BULLISH BOS" if price > last_high else (
        "BEARISH BOS" if price < last_low else "NO BOS"
    )

    trend = (
        "BULLISH" if df["EMA20"].iloc[-1] > df["EMA50"].iloc[-1]
        else "BEARISH"
    )

    # Order Block: last opposite candle before recent structure break
    ob = None
    start = max(1, len(df)-25)

    for i in range(len(df)-1, start, -1):
        if trend == "BULLISH" and opn[i] > close[i]:
            ob = ("BULLISH OB", low[i], high[i])
            break
        if trend == "BEARISH" and opn[i] < close[i]:
            ob = ("BEARISH OB", low[i], high[i])
            break

    # Signal: conservative trend and momentum confirmation
    signal = "WAIT"
    entry = price
    sl = None
    tp = None

    if trend == "BULLISH" and close[-1] > close[-2] and close[-1] > opn[-1]:
        signal = "BUY"
        sl = price - 1.5*atr
        tp = price + 3*atr

    elif trend == "BEARISH" and close[-1] < close[-2] and close[-1] < opn[-1]:
        signal = "SELL"
        sl = price + 1.5*atr
        tp = price - 3*atr

    # Dashboard
    a, b, c = st.columns(3)
    a.metric("GOLD FUTURES", f"${price:.2f}")
    b.metric("MARKET TREND", trend)
    c.metric("AI SIGNAL", signal)
st.subheader("📊 LIVE GOLD CHART")
    
    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df["Open"],
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        name="GOLD"
    ))

    fig.add_trace(go.Scatter(
        x=df.index, y=df["EMA20"],
        name="EMA 20", line=dict(color="orange", width=1)
    ))

    fig.add_trace(go.Scatter(
        x=df.index, y=df["EMA50"],
        name="EMA 50", line=dict(color="cyan", width=1)
    ))

    # Recent FVG zones
    for name, bottom, top, idx in fvg[-4:]:
        color = "rgba(0,180,100,0.18)" if "BULLISH" in name else "rgba(220,50,50,0.18)"
        fig.add_shape(
            type="rect",
            x0=df.index[idx], x1=df.index[-1],
            y0=bottom, y1=top,
            fillcolor=color,
            line=dict(width=0)
        )

    # Order Block
    if ob:
        name, bottom, top = ob
        fig.add_hrect(
            y0=bottom, y1=top,
            fillcolor="rgba(220,160,30,0.18)",
            line_width=1,
            annotation_text=name
        )

    # Trade levels
    if sl is not None:
        fig.add_hline(y=entry, line_color="white",
                      annotation_text="ENTRY")
        fig.add_hline(y=sl, line_color="red",
                      annotation_text="STOP LOSS")
        fig.add_hline(y=tp, line_color="lime",
                      annotation_text="TAKE PROFIT")


    fig.update_layout(
        template="plotly_dark",
        height=700,
        dragmode="pan",
        xaxis_rangeslider_visible=False,
        xaxis=dict(
            fixedrange=False,
            showgrid=False,
            rangeslider=dict(visible=False)
        ),
        yaxis=dict(
            fixedrange=False,
            side="right",
            showgrid=True,
            autorange=True
        ),
        margin=dict(l=10, r=55, t=40, b=30),
        legend=dict(
            orientation="h",
            y=1.02,
            x=0
        )
    )


    
    st.subheader("📊 LIVE GOLD CHART")

    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df["Open"],
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        name="GOLD",
        increasing_line_color="#D4AF37",
        decreasing_line_color="#FF4545",
        increasing_fillcolor="#D4AF37",
        decreasing_fillcolor="#FF4545"
    ))

    fig.update_layout(
        height=600,
        template="plotly_dark",
        paper_bgcolor="#080B12",
        plot_bgcolor="#080B12",
        font=dict(color="#D4AF37"),
        xaxis_rangeslider_visible=False,
        margin=dict(l=10, r=10, t=35, b=10),
        xaxis=dict(
            showgrid=True,
            gridcolor="#202633"
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#202633",
            side="right"
        )
    )

    st.plotly_chart(fig, use_container_width=True)


    st.write("**Market Structure:**", bos)
    st.write("**Trend:**", trend)
    st.write("**FVG zones found:**", len(fvg))
    st.write("**Order Block:**", ob[0] if ob else "Not found")

    if fvg:
        name, bottom, top, _ = fvg[-1]
        st.write(f"**Latest FVG:** {name} | {bottom:.2f} - {top:.2f}")

    st.subheader("🎯 TRADE PLAN")

    if signal != "WAIT":
        x, y, z = st.columns(3)
        x.metric("ENTRY", f"{entry:.2f}")
        y.metric("STOP LOSS", f"{sl:.2f}")
        z.metric("TAKE PROFIT", f"{tp:.2f}")
    else:
        st.warning("WAIT — Hozircha kirish uchun tasdiq yetarli emas.")

    st.caption(
        "Data: Yahoo Finance GC=F futures. "
        "Bu qoida asosidagi texnik tahlil, haqiqiy AI modeli emas. "
        "Signallar kafolatlanmaydi."
    )

except Exception as e:
    st.error(f"Data error: {e}")
    st.info("Internet yoki ma'lumot manbasini tekshiring.")

