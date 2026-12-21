
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    app_name: str = "GOLD AI PRO"
    api_key: str = os.getenv("TWELVE_DATA_API_KEY", "").strip()
    symbol: str = os.getenv("GOLD_SYMBOL", "XAU/USD").strip()
    provider: str = os.getenv("MARKET_DATA_PROVIDER", "twelvedata").strip().lower()
    cache_seconds: int = int(os.getenv("CACHE_SECONDS", "20"))
    allowed_origins: str = os.getenv("ALLOWED_ORIGINS", "*")

settings = Settings()

from __future__ import annotations

import time
import httpx

from typing import Any
from .config import settings

BASE_URL = "https://api.twelvedata.com"

INTERVALS = {
    "1min",
    "5min",
    "15min",
    "30min",
    "1h",
    "4h"
}

class MarketDataError(Exception):
    pass


_cache: dict[
    tuple[str, int],
    tuple[float, list[dict[str, Any]]]
] = {}


async def get_candles(
    interval: str = "5min",
    outputsize: int = 300
) -> list[dict[str, Any]]:

    if interval not in INTERVALS:
        raise MarketDataError(
            f"Timeframe noto‘g‘ri: {interval}"
        )

    if not settings.api_key:
        raise MarketDataError(
            "TWELVE_DATA_API_KEY sozlanmagan. "
            "backend/.env fayliga API kalit kiriting."
        )

    outputsize = max(
        50,
        min(int(outputsize), 1000)
    )

    cache_key = (interval, outputsize)
    now = time.time()

    cached = _cache.get(cache_key)

    if cached and now - cached[0] < settings.cache_seconds:
        return cached[1]

    params = {
        "symbol": settings.symbol,
        "interval": interval,
        "outputsize": outputsize,
        "apikey": settings.api_key,
        "format": "JSON",
        "order": "ASC",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                f"{BASE_URL}/time_series",
                params=params
            )

            response.raise_for_status()
            payload = response.json()

    except httpx.TimeoutException as exc:
        raise MarketDataError(
            "Bozor ma’lumotlari serveri javob bermadi."
        ) from exc

    except httpx.HTTPError as exc:
        raise MarketDataError(
            f"Ulanish xatosi: {exc}"
        ) from exc

    if isinstance(payload, dict) and payload.get("status") == "error":
        message = payload.get(
            "message",
            "API so‘rovi rad etildi."
        )

        raise MarketDataError(
            f"Twelve Data: {message}. "
            "API tarifini va XAU/USD ruxsatini tekshiring."
        )

    values = (
        payload.get("values")
        if isinstance(payload, dict)
        else None
    )

    if not isinstance(values, list) or not values:
        raise MarketDataError(
            "API shamlar qaytarmadi. "
            "XAU/USD va timeframe sozlamalarini tekshiring."
        )

    from datetime import datetime, timezone

    candles = []

    for item in values:
        try:
            dt = datetime.fromisoformat(
                item["datetime"].replace("Z", "+00:00")
            )

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            candles.append({
                "time": int(dt.timestamp()),
                "open": float(item["open"]),
                "high": float(item["high"]),
                "low": float(item["low"]),
                "close": float(item["close"]),
            })

        except (KeyError, TypeError, ValueError):
            continue

    candles.sort(key=lambda x: x["time"])

    unique = {}

    for candle in candles:
        if (
            candle["low"]
            <= min(candle["open"], candle["close"])
            <= max(candle["open"], candle["close"])
            <= candle["high"]
        ):
            unique[candle["time"]] = candle

    result = list(unique.values())

    if len(result) < 30:
        raise MarketDataError(
            "Tahlil uchun yetarli sham kelmadi."
        )

    _cache[cache_key] = (now, result)

    return result

from __future__ import annotations

from typing import Any


def calculate_atr(
    candles: list[dict[str, Any]],
    period: int = 14
) -> float:

    if len(candles) < period + 1:
        return 0.0

    true_ranges = []

    for i in range(1, len(candles)):
        current = candles[i]
        previous = candles[i - 1]

        tr = max(
            current["high"] - current["low"],
            abs(current["high"] - previous["close"]),
            abs(current["low"] - previous["close"])
        )

        true_ranges.append(tr)

    return sum(true_ranges[-period:]) / period


def detect_swings(candles):

    swing_highs = []
    swing_lows = []

    for i in range(2, len(candles) - 2):

        window = candles[i - 2:i + 3]

        if candles[i]["high"] == max(
            x["high"] for x in window
        ):
            swing_highs.append({
                "index": i,
                "price": candles[i]["high"]
            })

        if candles[i]["low"] == min(
            x["low"] for x in window
        ):
            swing_lows.append({
                "index": i,
                "price": candles[i]["low"]
            })

    return swing_highs, swing_lows


def detect_fvg(candles, lookback=25):

    bullish = []
    bearish = []

    start = max(2, len(candles) - lookback)

    for i in range(start, len(candles)):

        first = candles[i - 2]
        third = candles[i]

        # Bullish Fair Value Gap
        if third["low"] > first["high"]:

            bullish.append({
                "low": round(first["high"], 3),
                "high": round(third["low"], 3),
                "index": i
            })

        # Bearish Fair Value Gap
        if third["high"] < first["low"]:

            bearish.append({
                "low": round(third["high"], 3),
                "high": round(first["low"], 3),
                "index": i
            })

    return bullish, bearish


def analyze(candles):

    if len(candles) < 40:
        raise ValueError(
            "Tahlil uchun kamida 40 ta sham kerak."
        )

    last = candles[-1]
    previous = candles[-2]

    recent = candles[-30:]
    prior = candles[-31:-1]

    close = last["close"]

    atr = calculate_atr(candles)

    if atr <= 0:
        raise ValueError("ATR hisoblanmadi.")

    swing_highs, swing_lows = detect_swings(candles)

    previous_high = (
        swing_highs[-1]["price"]
        if swing_highs
        else max(x["high"] for x in prior)
    )

    previous_low = (
        swing_lows[-1]["price"]
        if swing_lows
        else min(x["low"] for x in prior)
    )

    bullish_fvg, bearish_fvg = detect_fvg(candles)

    # Market Structure
    bullish_bos = close > previous_high
    bearish_bos = close < previous_low

    # Liquidity Sweep
    liquidity_high = max(
        x["high"] for x in prior[-10:]
    )

    liquidity_low = min(
        x["low"] for x in prior[-10:]
    )

    bullish_sweep = (
        last["low"] < liquidity_low
        and close > liquidity_low
    )

    bearish_sweep = (
        last["high"] > liquidity_high
        and close < liquidity_high
    )

    # Premium / Discount
    range_high = max(
        x["high"] for x in recent
    )

    range_low = min(
        x["low"] for x in recent
    )

    equilibrium = (
        range_high + range_low
    ) / 2

    zone = (
        "Discount"
        if close < equilibrium
        else "Premium"
    )

    # Confluence scoring
    bullish_score = sum([
        bullish_bos,
        bullish_sweep,
        bool(bullish_fvg),
        zone == "Discount",
        close > previous["close"]
    ])

    bearish_score = sum([
        bearish_bos,
        bearish_sweep,
        bool(bearish_fvg),
        zone == "Premium",
        close < previous["close"]
    ])

    signal = "WAIT"
    direction = 0

    if (
        bullish_score >= 4
        and bullish_score >= bearish_score + 1
    ):
        signal = "BUY"
        direction = 1

    elif (
        bearish_score >= 4
        and bearish_score >= bullish_score + 1
    ):
        signal = "SELL"
        direction = -1

    # Trade Levels
    entry = close
    stop_loss = None
    take_profits = []

    if direction == 1:

        stop_loss = min(
            last["low"],
            close - atr * 1.2
        )

        risk = max(
            entry - stop_loss,
            atr * 0.5
        )

        take_profits = [
            round(entry + risk, 3),
            round(entry + risk * 2, 3),
            round(entry + risk * 3, 3)
        ]

    elif direction == -1:

        stop_loss = max(
            last["high"],
            close + atr * 1.2
        )

        risk = max(
            stop_loss - entry,
            atr * 0.5
        )

        take_profits = [
            round(entry - risk, 3),
            round(entry - risk * 2, 3),
            round(entry - risk * 3, 3)
        ]

    return {

        "signal": signal,

        "confidence_score": (
            max(bullish_score, bearish_score) * 20
        ),

        "confidence_note": (
            "Konfluensiya balli, foyda ehtimoli emas."
        ),

        "price": round(close, 3),

        "time": last["time"],

        "entry": (
            round(entry, 3)
            if direction else None
        ),

        "stop_loss": (
            round(stop_loss, 3)
            if stop_loss is not None else None
        ),

        "take_profits": take_profits,

        "risk_reward": (
            "1:1 / 1:2 / 1:3"
            if direction else None
        ),

        "atr": round(atr, 3),

        "market_structure": (
            "Bullish BOS"
            if bullish_bos
            else "Bearish BOS"
            if bearish_bos
            else "No confirmed BOS"
        ),

        "liquidity": (
            "Bullish sweep"
            if bullish_sweep
            else "Bearish sweep"
            if bearish_sweep
            else "No sweep detected"
        ),

        "range_zone": zone,

        "bullish_fvg": bullish_fvg[-3:],

        "bearish_fvg": bearish_fvg[-3:],

        "scores": {
            "bullish": bullish_score,
            "bearish": bearish_score
        },

        "disclaimer": (
            "Ta'limiy algoritmik tahlil. "
            "Savdo foydasini kafolatlamaydi."
        )
    }

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .provider import get_candles, MarketDataError
from .analysis import analyze


app = FastAPI(
    title="GOLD AI PRO",
    version="1.0.0",
    description="Real XAUUSD data with ICT/SMC analysis."
)


# CORS configuration
origins = (
    ["*"]
    if settings.allowed_origins == "*"
    else [
        origin.strip()
        for origin in settings.allowed_origins.split(",")
        if origin.strip()
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"]
)


@app.get("/api/health")
async def health():

    return {
        "status": "ok",
        "provider": settings.provider,
        "symbol": settings.symbol,
        "api_key_configured": bool(settings.api_key)
    }


@app.get("/api/market")
async def market(
    interval: str = Query("5min"),
    outputsize: int = Query(
        300,
        ge=50,
        le=1000
    )
):

    try:

        candles = await get_candles(
            interval,
            outputsize
        )

        return {
            "symbol": settings.symbol,
            "interval": interval,
            "source": "Twelve Data",
            "data_status": "live_api",
            "candles": candles,
            "last_price": candles[-1]["close"]
        }

    except MarketDataError as exc:

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        )


@app.get("/api/analyze")
async def market_analysis(
    interval: str = Query("5min")
):

    try:

        candles = await get_candles(
            interval,
            300
        )

        result = analyze(candles)

        result.update({
            "symbol": settings.symbol,
            "interval": interval,
            "source": "Twelve Data",
            "data_status": "live_api"
        })

        return result

    except MarketDataError as exc:

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        )


# Frontend hosting
frontend_dir = (
    Path(__file__).resolve().parents[2]
    / "frontend"
)

app.mount(
    "/",
    StaticFiles(
        directory=frontend_dir,
        html=True
    ),
    name="frontend"
)


