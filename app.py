
import streamlit as st
import pandas as pd
import yfinance as yf
import plotly.graph_objects as go

st.set_page_config(
    page_title="GOLD AI PRO",
    page_icon="🥇",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
.stApp {background:#080a0e;color:white;}
header, footer {visibility:hidden;}
.block-container {padding:0.5rem 0.4rem;}
h1,h2,h3 {color:#e7bd58;}
[data-testid="stMetric"] {
 background:#151a22;
 border:1px solid #8d7138;
 border-radius:8px;
 padding:8px;
}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=60)
def get_data(interval):
    df = yf.download(
        "GC=F",
        period="5d" if interval != "1h" else "1mo",
        interval=interval,
        progress=False,
        auto_adjust=False
    )
    if df.empty:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    return df[["Open","High","Low","Close"]].dropna()

st.markdown(
    "<h2 style='text-align:center;margin:0'>🥇 GOLD AI PRO</h2>",
    unsafe_allow_html=True
)

tf = st.radio(
    "TIMEFRAME",
    ["M5","M15","H1"],
    horizontal=True,
    label_visibility="collapsed"
)

interval = {"M5":"5m","M15":"15m","H1":"1h"}[tf]

with st.spinner("GOLD grafik yuklanmoqda..."):
    df = get_data(interval)

if df.empty or len(df) < 10:
    st.error("Ma'lumot kelmadi. Keyinroq yangilang.")
    st.stop()

df["EMA20"] = df["Close"].ewm(span=20).mean()
df["EMA50"] = df["Close"].ewm(span=50).mean()

price = float(df["Close"].iloc[-1])
ema20 = float(df["EMA20"].iloc[-1])
ema50 = float(df["EMA50"].iloc[-1])

signal = "BUY" if ema20 > ema50 else "SELL" if ema20 < ema50 else "WAIT"

# Grafik
fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=df.index,
    open=df["Open"],
    high=df["High"],
    low=df["Low"],
    close=df["Close"],
    name="XAUUSD"
))

fig.add_trace(go.Scatter(
    x=df.index, y=df["EMA20"],
    name="EMA 20",
    line=dict(color="#e7bd58",width=1)
))

fig.add_trace(go.Scatter(
    x=df.index, y=df["EMA50"],
    name="EMA 50",
    line=dict(color="#4da6ff",width=1)
))

# FVG zonalari
for i in range(2, len(df)):
    a = df.iloc[i-2]
    c = df.iloc[i]

    if c["Low"] > a["High"]:
        fig.add_shape(
            type="rect",
            x0=df.index[i-2],
            x1=df.index[i],
            y0=a["High"],
            y1=c["Low"],
            fillcolor="green",
            opacity=0.18,
            line_width=0
        )

    elif c["High"] < a["Low"]:
        fig.add_shape(
            type="rect",
            x0=df.index[i-2],
            x1=df.index[i],
            y0=c["High"],
            y1=a["Low"],
            fillcolor="red",
            opacity=0.18,
            line_width=0
        )

# Liquidity levels
recent_high = float(df["High"].tail(20).max())
recent_low = float(df["Low"].tail(20).min())

fig.add_hline(
    y=recent_high,
    line_dash="dot",
    line_color="#e7bd58",
    annotation_text="LIQUIDITY HIGH"
)

fig.add_hline(
    y=recent_low,
    line_dash="dot",
    line_color="#e7bd58",
    annotation_text="LIQUIDITY LOW"
)

# Fibonacci darajalari
fib_enabled = st.checkbox("Fibonacci darajalarini ko'rsatish")

if fib_enabled:
    high = float(df["High"].tail(100).max())
    low = float(df["Low"].tail(100).min())
    diff = high - low

    for level in [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]:
        y = high - diff * level
        fig.add_hline(
            y=y,
            line_dash="dash",
            line_color="#b58cff",
            opacity=0.65,
            annotation_text=f"Fib {level}"
        )

fig.update_layout(
    template="plotly_dark",
    height=680,
    paper_bgcolor="#080a0e",
    plot_bgcolor="#080a0e",
    margin=dict(l=5,r=5,t=15,b=5),
    xaxis_rangeslider_visible=False,
    dragmode="pan",
    showlegend=False,
    font=dict(color="white"),
    xaxis=dict(
        showgrid=True,
        gridcolor="#202631"
    ),
    yaxis=dict(
        side="right",
        showgrid=True,
        gridcolor="#202631"
    )
)

fig.update_xaxes(
    rangeslider_visible=False,
    fixedrange=False
)

fig.update_yaxes(fixedrange=False)

# Interaktiv chizish asboblari
config = {
    "displayModeBar": True,
    "displaylogo": False,
    "scrollZoom": True,
    "editable": True,
    "modeBarButtonsToAdd": [
        "drawline",
        "drawopenpath",
        "drawclosedpath",
        "drawrect",
        "drawcircle",
        "eraseshape"
    ],
    "modeBarButtonsToRemove": [
        "select2d",
        "lasso2d"
    ],
    "responsive": True
}

st.plotly_chart(
    fig,
    use_container_width=True,
    config=config,
    key="gold_chart"
)

# Minimal signal paneli
c1, c2 = st.columns(2)

with c1:
    st.metric("GOLD PRICE", f"${price:,.2f}")

with c2:
    st.metric("AI TREND", signal)

st.caption(
    "GC=F futures ma'lumoti. Exness XAUUSD spot narxidan farq qilishi mumkin. "
    "Bu dastlabki EMA signali, to'liq ICT/SMC tasdig'i emas."
)

if st.button("🔄 GRAFIKNI YANGILASH", use_container_width=True):
    st.cache_data.clear()
    st.rerun()
