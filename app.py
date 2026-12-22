import os
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# GOLD AI PRO — single-file Streamlit application
# Data priority: GoldAPI (spot) -> Twelve Data (XAU/USD) -> Yahoo Finance GC=F (futures fallback).
# Technical ICT/SMC rules below are heuristic educational analysis, not guaranteed predictions.

st.set_page_config(
    page_title="GOLD AI PRO",
    page_icon="🟡",
    layout="wide",
    initial_sidebar_state="expanded",
)

GOLD = "#D4AF37"
BG = "#090B10"
PANEL = "#11151D"
TEXT = "#F3F4F6"
MUTED = "#9CA3AF"

st.markdown(
    f"""
    <style>
    .stApp {{ background: {BG}; color: {TEXT}; }}
    [data-testid="stSidebar"] {{ background: #0D1118; border-right: 1px solid #282B32; }}
    h1,h2,h3 {{ color: {GOLD} !important; }}
    div[data-testid="stMetric"] {{
        background: {PANEL}; border: 1px solid #30343D;
        padding: 14px; border-radius: 12px;
    }}
    .gold-card {{
        background: {PANEL}; border: 1px solid #30343D;
        border-radius: 14px; padding: 16px; margin-bottom: 10px;
    }}
    .muted {{ color: {MUTED}; font-size: 0.88rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"<h1 style='margin-bottom:0'>🟡 GOLD AI PRO</h1>"
    f"<div class='muted'>REAL XAUUSD DATA · HYBRID ICT/SMC ANALYSIS</div>",
    unsafe_allow_html=True,
)

# ----------------------------- DATA PROVIDERS -----------------------------
INTERVALS = {"M5": "5min", "M15": "15min", "H1": "1h"}
PERIODS = {"M5": "5d", "M15": "15d", "H1": "3mo"}


def normalize_ohlc(df):
    if df is None or df.empty:
        return None
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    aliases = {
        "datetime": "time", "date": "time", "timestamp": "time",
        "open": "open", "high": "high", "low": "low", "close": "close",
        "volume": "volume",
    }
    df = df.rename(columns={c: aliases.get(c, c) for c in df.columns})
    required = ["open", "high", "low", "close"]
    if not all(c in df.columns for c in required):
        return None
    if "time" in df.columns:
        df["time"] = pd.to_datetime(df["time"], utc=True, errors="coerce")
        df = df.set_index("time")
    else:
        df.index = pd.to_datetime(df.index, utc=True, errors="coerce")
    for col in required:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if "volume" not in df.columns:
        df["volume"] = 0
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0)
    df = df.dropna(subset=required).sort_index()
    return df[["open", "high", "low", "close", "volume"]]


def fetch_goldapi(api_key):
    if not api_key:
        return None, None
    url = "https://www.goldapi.io/api/XAU/USD"
    headers = {"x-access-token": api_key, "Content-Type": "application/json"}
    response = requests.get(url, headers=headers, timeout=12)
    response.raise_for_status()
    payload = response.json()
    price = float(payload["price"])
    return price, payload


def fetch_twelvedata(api_key, interval, outputsize=500):
    if not api_key:
        return None
    params = {
        "symbol": "XAU/USD",
        "interval": interval,
        "outputsize": outputsize,
        "apikey": api_key,
        "format": "JSON",
        "timezone": "UTC",
    }
    response = requests.get(
        "https://api.twelvedata.com/time_series", params=params, timeout=20
    )
    response.raise_for_status()
    payload = response.json()
    if "values" not in payload:
        raise ValueError(payload.get("message", "Twelve Data returned no candle values"))
    df = pd.DataFrame(payload["values"])
    df = df.rename(columns={"datetime": "time"})
    return normalize_ohlc(df)


def fetch_yahoo(interval, period):
    # GC=F is COMEX gold futures, not spot XAU/USD. It is explicitly labelled as fallback.
    import yfinance as yf
    raw = yf.download(
        "GC=F", period=period, interval=interval,
        progress=False, auto_adjust=False, threads=False
    )
    if raw is None or raw.empty:
        return None
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    return normalize_ohlc(raw)


@st.cache_data(ttl=60, show_spinner=False)
def load_market_data(timeframe, gold_key, twelve_key):
    interval = INTERVALS[timeframe]
    errors = []
    # Twelve Data provides OHLC history suitable for charting and indicator calculations.
    if twelve_key:
        try:
            df = fetch_twelvedata(twelve_key, interval)
            if df is not None and len(df) > 30:
                return df, "Twelve Data · XAU/USD", None
        except Exception as exc:
            errors.append(f"Twelve Data: {exc}")
    try:
        df = fetch_yahoo(interval, PERIODS[timeframe])
        if df is not None and len(df) > 30:
            return df, "Yahoo Finance · GC=F gold futures fallback", "Bu spot XAU/USD emas; COMEX gold futures narxi."
    except Exception as exc:
        errors.append(f"Yahoo Finance: {exc}")
    return None, "No data", " | ".join(errors) if errors else "API kalitini kiriting yoki keyinroq urinib ko‘ring."


# ----------------------------- ANALYSIS ENGINE -----------------------------
def add_indicators(df):
    x = df.copy()
    x["ema20"] = x["close"].ewm(span=20, adjust=False).mean()
    x["ema50"] = x["close"].ewm(span=50, adjust=False).mean()
    delta = x["close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    x["rsi"] = 100 - (100 / (1 + rs))
    prev_close = x["close"].shift(1)
    tr = pd.concat(
        [x["high"] - x["low"], (x["high"] - prev_close).abs(),
         (x["low"] - prev_close).abs()], axis=1
    ).max(axis=1)
    x["atr"] = tr.rolling(14).mean()
    return x


def analyze_ict_smc(df):
    x = add_indicators(df).dropna()
    if len(x) < 25:
        return {"signal": "WAIT", "reason": "Tahlil uchun shamlar yetarli emas."}
    last = x.iloc[-1]
    prev = x.iloc[-2]
    recent = x.iloc[-21:-1]
    swing_high = float(recent["high"].max())
    swing_low = float(recent["low"].min())
    atr = float(last["atr"]) if pd.notna(last["atr"]) else float(last["high"] - last["low"])
    atr = max(atr, 0.01)
    price = float(last["close"])

    bullish_bos = price > swing_high
    bearish_bos = price < swing_low
    bullish_fvg = float(x["low"].iloc[-1]) > float(x["high"].iloc[-3])
    bearish_fvg = float(x["high"].iloc[-1]) < float(x["low"].iloc[-3])
    bullish_trend = last["ema20"] > last["ema50"]
    bearish_trend = last["ema20"] < last["ema50"]

    # Simple liquidity sweep approximation: wick takes prior range, close returns inside.
    prior_high = float(recent["high"].max())
    prior_low = float(recent["low"].min())
    buy_sweep = float(last["low"]) < prior_low and price > prior_low
    sell_sweep = float(last["high"]) > prior_high and price < prior_high

    score_buy = sum([bullish_trend, bullish_bos, bullish_fvg, buy_sweep, last["rsi"] > 50])
    score_sell = sum([bearish_trend, bearish_bos, bearish_fvg, sell_sweep, last["rsi"] < 50])

    if score_buy >= 3 and score_buy > score_sell:
        signal = "BUY"
        sl = price - 1.5 * atr
        tp = price + 2.0 * atr
    elif score_sell >= 3 and score_sell > score_buy:
        signal = "SELL"
        sl = price + 1.5 * atr
        tp = price - 2.0 * atr
    else:
        signal, sl, tp = "WAIT", None, None

    labels = []
    if bullish_bos: labels.append("Bullish BOS")
    if bearish_bos: labels.append("Bearish BOS")
    if bullish_fvg: labels.append("Bullish FVG (3-shamli)")
    if bearish_fvg: labels.append("Bearish FVG (3-shamli)")
    if buy_sweep: labels.append("Sell-side liquidity sweep")
    if sell_sweep: labels.append("Buy-side liquidity sweep")
    labels.append("EMA trend: " + ("Bullish" if bullish_trend else "Bearish" if bearish_trend else "Mixed"))

    return {
        "signal": signal, "price": price, "entry": price, "sl": sl, "tp": tp,
        "atr": atr, "rsi": float(last["rsi"]),
        "buy_score": int(score_buy), "sell_score": int(score_sell),
        "details": labels or ["Aniq ICT/SMC sharti topilmadi"],
        "swing_high": swing_high, "swing_low": swing_low,
        "ema20": float(last["ema20"]), "ema50": float(last["ema50"]),
        "time": x.index[-1],
    }


def make_chart(df, analysis, timeframe):
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["open"], high=df["high"],
        low=df["low"], close=df["close"], name="XAU/USD"
    ))
    enriched = add_indicators(df)
    fig.add_trace(go.Scatter(x=enriched.index, y=enriched["ema20"],
                             name="EMA 20", line=dict(color="#F5C542", width=1)))
    fig.add_trace(go.Scatter(x=enriched.index, y=enriched["ema50"],
                             name="EMA 50", line=dict(color="#4DA3FF", width=1)))
    if analysis.get("signal") in ("BUY", "SELL"):
        fig.add_hline(y=analysis["entry"], line_dash="dot", line_color=GOLD,
                      annotation_text="ENTRY")
        fig.add_hline(y=analysis["sl"], line_dash="dash", line_color="#EF4444",
                      annotation_text="STOP LOSS")
        fig.add_hline(y=analysis["tp"], line_dash="dash", line_color="#22C55E",
                      annotation_text="TAKE PROFIT")
    fig.update_layout(
        template="plotly_dark", height=570,
        paper_bgcolor=BG, plot_bgcolor=BG,
        margin=dict(l=10, r=10, t=35, b=10),
        xaxis_rangeslider_visible=False,
        title=f"XAU/USD · {timeframe}",
        legend=dict(orientation="h", y=1.02, x=0),
    )
    return fig


# ----------------------------- SIDEBAR -----------------------------
with st.sidebar:
    st.markdown("## ⚙️ Sozlamalar")
    timeframe = st.selectbox("Timeframe", ["M5", "M15", "H1"], index=0)
    gold_key = st.text_input(
        "GoldAPI kaliti (ixtiyoriy)", type="password",
        value=os.getenv("GOLDAPI_KEY", "")
    )
    twelve_key = st.text_input(
        "Twelve Data API kaliti", type="password",
        value=os.getenv("TWELVEDATA_API_KEY", "")
    )
    auto_refresh = st.checkbox("60 soniyada avtomatik yangilash", value=False)
    st.caption("API kalitlarini GitHub kodiga yozmang. Streamlit Secrets yoki shu maxfiy maydonlardan foydalaning.")
    refresh = st.button("🔄 Bozorni yangilash", use_container_width=True)

# ----------------------------- MAIN VIEW -----------------------------
with st.spinner("Bozor ma’lumotlari yuklanmoqda..."):
    df, provider, warning = load_market_data(timeframe, gold_key, twelve_key)

if df is None:
    st.error("Bozor ma’lumotlarini yuklab bo‘lmadi.")
    st.info("Twelve Data API kalitini kiriting. Yahoo Finance GC=F fallback uchun `yfinance` paketi kerak.")
    if warning:
        st.caption(warning)
    st.stop()

analysis = analyze_ict_smc(df)
latest_price = float(df["close"].iloc[-1])
change = latest_price - float(df["close"].iloc[-2])
change_pct = (change / float(df["close"].iloc[-2]) * 100) if len(df) > 1 else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Oxirgi narx", f"${latest_price:,.2f}", f"{change:+.2f} ({change_pct:+.2f}%)")
m2.metric("AI signal", analysis["signal"])
m3.metric("RSI (14)", f"{analysis.get('rsi', float('nan')):.1f}")
m4.metric("Ma’lumot manbasi", provider.split("·")[0].strip())

if warning:
    st.warning(warning)
st.caption(f"Oxirgi sham: {df.index[-1]} UTC · Ma’lumot manbasi: {provider}")

left, right = st.columns([2.2, 1])
with left:
    st.plotly_chart(make_chart(df, analysis, timeframe), use_container_width=True)

with right:
    st.markdown("### 🎯 AI / ICT-SMC natijasi")
    signal = analysis["signal"]
    color = "#22C55E" if signal == "BUY" else "#EF4444" if signal == "SELL" else GOLD
    st.markdown(
        f"<div class='gold-card'><div style='font-size:30px;font-weight:800;color:{color}'>{signal}</div>"
        f"<div class='muted'>Qoidaviy Hybrid tahlil · kafolatlangan signal emas</div></div>",
        unsafe_allow_html=True,
    )
    if signal in ("BUY", "SELL"):
        st.metric("Entry", f"{analysis['entry']:.2f}")
        st.metric("Stop Loss", f"{analysis['sl']:.2f}")
        st.metric("Take Profit", f"{analysis['tp']:.2f}")
        st.caption("Risk/Reward taxminan 1:1.33; spread va komissiya hisobga olinmagan.")
    else:
        st.info("Hozircha yetarli tasdiqlar yo‘q. Shoshilmasdan WAIT.")
    st.write(f"BUY score: **{analysis.get('buy_score', 0)}/5**")
    st.write(f"SELL score: **{analysis.get('sell_score', 0)}/5**")

st.markdown("### 🧠 ICT / SMC kuzatuvlari")
details = analysis.get("details", [])
cols = st.columns(2)
for i, item in enumerate(details):
    cols[i % 2].markdown(f"<div class='gold-card'>• {item}</div>", unsafe_allow_html=True)

if "swing_high" in analysis:
    a, b, c = st.columns(3)
    a.metric("Yaqin swing high", f"{analysis['swing_high']:.2f}")
    b.metric("Yaqin swing low", f"{analysis['swing_low']:.2f}")
    c.metric("ATR (14)", f"{analysis['atr']:.2f}")

with st.expander("📋 Oxirgi shamlar"):
    st.dataframe(df.tail(20).sort_index(ascending=False), use_container_width=True)

st.markdown("---")
st.markdown(
    "<div class='muted'>GOLD AI PRO — tahliliy yordamchi. Bu moliyaviy maslahat emas. "
    "ICT/SMC aniqlash qoidalari soddalashtirilgan; real savdodan oldin broker narxi, spread, "
    "yangiliklar va riskni mustaqil tekshiring. Signal foydani kafolatlamaydi.</div>",
    unsafe_allow_html=True,
)

if refresh:
    st.cache_data.clear()
    st.rerun()

if auto_refresh:
    time.sleep(60)
    st.cache_data.clear()
    st.rerun()
