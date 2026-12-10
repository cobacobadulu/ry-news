
"""
RY NEWS - MARKET DATA ENGINE

Sources:
- XAUS: XAUUSD spot and intraday
- Yahoo Finance: EURUSD and US 10Y intraday
- FRED: US Dollar Index and US 10Y daily fallback

No fabricated prices or indicators.
Unavailable or stale observations are rejected.
"""

import csv
import io
import json
import math
import urllib.error
import urllib.parse
import urllib.request

from datetime import datetime, timezone, date
from typing import Any, Dict, List, Optional


SPOT_API_URL = "https://xaus.com/api/v1/spot?compact=1"
INTRADAY_API_URL = "https://xaus.com/api/v1/intraday?symbol=xau&hours=24"

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/"

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"

REQUEST_TIMEOUT = 15
MAX_RESPONSE_SIZE = 2 * 1024 * 1024

MAX_PRICE_AGE_SECONDS = 15 * 60
MAX_INDICATOR_AGE_SECONDS = 30 * 60
MAX_FRED_AGE_DAYS = 7


# =========================================
# HTTP HELPERS
# =========================================

def _request_bytes(url: str) -> Optional[bytes]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 RY-News/1.0",
            "Accept": "*/*"
        }
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=REQUEST_TIMEOUT
        ) as response:

            raw = response.read(MAX_RESPONSE_SIZE + 1)

            if len(raw) > MAX_RESPONSE_SIZE:
                return None

            return raw

    except (
        urllib.error.URLError,
        urllib.error.HTTPError,
        TimeoutError,
        OSError,
        ValueError
    ):
        return None


def _request_json(url: str) -> Optional[Dict[str, Any]]:
    raw = _request_bytes(url)

    if not raw:
        return None

    try:
        payload = json.loads(raw.decode("utf-8"))
        return payload if isinstance(payload, dict) else None

    except (ValueError, json.JSONDecodeError):
        return None


def _to_float(value: Any) -> Optional[float]:
    try:
        if value is None or isinstance(value, bool):
            return None

        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (TypeError, ValueError):
        return None


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            return None

        return parsed.astimezone(timezone.utc)

    except ValueError:
        return None


def _trend_from_prices(
    prices: List[float]
) -> Optional[str]:

    valid = [
        value for value in prices
        if _to_float(value) is not None
    ]

    if len(valid) < 4:
        return None

    previous = valid[-4]
    current = valid[-1]

    if current > previous:
        return "UP"

    if current < previous:
        return "DOWN"

    return "NEUTRAL"


# =========================================
# XAUUSD SPOT
# =========================================

def fetch_gold_price() -> Optional[Dict[str, Any]]:

    payload = _request_json(SPOT_API_URL)

    if not payload:
        return None

    data_state = payload.get("data_state", {})

    if not isinstance(data_state, dict):
        return None

    if data_state.get("status") != "fresh":
        return None

    price = _to_float(payload.get("spot_usd_oz"))

    if price is None or price <= 0:
        return None

    timestamp = _parse_timestamp(
        payload.get("price_as_of")
        or data_state.get("as_of")
    )

    if timestamp is None:
        return None

    age = (
        datetime.now(timezone.utc) - timestamp
    ).total_seconds()

    if age < -120 or age > MAX_PRICE_AGE_SECONDS:
        return None

    return {
        "symbol": "XAUUSD",
        "price": price,
        "timestamp": timestamp.isoformat(),
        "age_seconds": round(age, 2),
        "source": "XAUS",
        "status": "fresh",
        "currency": "USD",
        "unit": "troy_oz"
    }


# =========================================
# XAUUSD INTRADAY
# =========================================

def fetch_gold_intraday(
    hours: int = 24
) -> Optional[Dict[str, Any]]:

    if not isinstance(hours, int) or not 1 <= hours <= 48:
        return None

    url = (
        "https://xaus.com/api/v1/intraday"
        f"?symbol=xau&hours={hours}"
    )

    payload = _request_json(url)

    if not payload:
        return None

    state = payload.get("data_state", {})

    if not isinstance(state, dict):
        return None

    if state.get("status") != "fresh":
        return None

    raw_points = payload.get("points")

    if not isinstance(raw_points, list):
        return None

    points = []

    for item in raw_points:

        if not isinstance(item, dict):
            continue

        try:
            unix_time = int(
                item.get("t", item.get("unix_time"))
            )
        except (TypeError, ValueError):
            continue

        price = _to_float(
            item.get("p", item.get("price"))
        )

        if price is None or price <= 0:
            continue

        timestamp = datetime.fromtimestamp(
            unix_time,
            tz=timezone.utc
        )

        points.append({
            "timestamp": timestamp.isoformat(),
            "unix_time": unix_time,
            "price": price
        })

    points.sort(key=lambda item: item["unix_time"])

    if len(points) < 4:
        return None

    latest_age = (
        datetime.now(timezone.utc).timestamp()
        - points[-1]["unix_time"]
    )

    if latest_age < -120 or latest_age > MAX_PRICE_AGE_SECONDS:
        return None

    return {
        "symbol": "XAUUSD",
        "source": "XAUS",
        "status": "fresh",
        "interval_seconds": payload.get("interval_seconds"),
        "count": len(points),
        "points": points
    }


# =========================================
# YAHOO FINANCE
# =========================================

def fetch_yahoo_series(
    symbol: str,
    interval: str = "5m",
    range_value: str = "1d"
) -> Optional[Dict[str, Any]]:

    safe_symbol = urllib.parse.quote(symbol, safe="")

    query = urllib.parse.urlencode({
        "interval": interval,
        "range": range_value
    })

    payload = _request_json(
        f"{YAHOO_CHART_URL}{safe_symbol}?{query}"
    )

    if not payload:
        return None

    chart = payload.get("chart", {})
    results = chart.get("result")

    if not isinstance(results, list) or not results:
        return None

    result = results[0]

    timestamps = result.get("timestamp", [])
    indicators = result.get("indicators", {})
    quotes = indicators.get("quote", [])

    if not timestamps or not quotes:
        return None

    closes = quotes[0].get("close", [])

    observations = []

    for timestamp, close in zip(timestamps, closes):

        price = _to_float(close)

        if price is None:
            continue

        observations.append({
            "unix_time": int(timestamp),
            "price": price
        })

    observations.sort(key=lambda item: item["unix_time"])

    if len(observations) < 4:
        return None

    latest = observations[-1]

    age = (
        datetime.now(timezone.utc).timestamp()
        - latest["unix_time"]
    )

    if age < -120 or age > MAX_INDICATOR_AGE_SECONDS:
        return None

    prices = [
        item["price"] for item in observations
    ]

    return {
        "symbol": symbol,
        "price": latest["price"],
        "timestamp": datetime.fromtimestamp(
            latest["unix_time"],
            tz=timezone.utc
        ).isoformat(),
        "age_seconds": round(age, 2),
        "trend": _trend_from_prices(prices),
        "observations": len(observations),
        "source": "YAHOO_FINANCE",
        "timeframe": interval,
        "status": "fresh"
    }


# =========================================
# FRED DAILY DATA FALLBACK
# =========================================

def fetch_fred_series(
    series_id: str
) -> Optional[Dict[str, Any]]:
    """
    Fetch official daily macro observations from FRED.

    FRED data is daily, not intraday.
    Maximum observation age: 7 calendar days.
    """

    query = urllib.parse.urlencode({
        "id": series_id
    })

    raw = _request_bytes(
        f"{FRED_CSV_URL}?{query}"
    )

    if not raw:
        return None

    try:
        content = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content))

        observations = []

        for row in reader:

            date_text = (
                row.get("observation_date")
                or row.get("DATE")
                or row.get("observation_date ")
            )

            value_text = row.get(series_id)

            if not date_text:
                continue

            try:
                observation_date = date.fromisoformat(
                    date_text.strip()
                )
            except ValueError:
                continue

            value = _to_float(value_text)

            if value is None:
                continue

            observations.append({
                "date": observation_date,
                "value": value
            })

        observations.sort(
            key=lambda item: item["date"]
        )

        if len(observations) < 5:
            return None

        latest = observations[-1]

        age_days = (
            date.today() - latest["date"]
        ).days

        if age_days < 0 or age_days > MAX_FRED_AGE_DAYS:
            return None

        previous = observations[-5]["value"]
        current = latest["value"]

        if current > previous:
            trend = "UP"
        elif current < previous:
            trend = "DOWN"
        else:
            trend = "NEUTRAL"

        return {
            "symbol": series_id,
            "value": current,
            "previous_value": previous,
            "date": latest["date"].isoformat(),
            "age_days": age_days,
            "trend": trend,
            "observations": len(observations),
            "source": "FRED",
            "timeframe": "DAILY",
            "status": "fresh"
        }

    except (UnicodeDecodeError, csv.Error, TypeError, ValueError):
        return None


# =========================================
# TECHNICAL BIAS
# =========================================

def calculate_technical_bias(
    intraday: Optional[Dict[str, Any]]
) -> Optional[str]:

    if not isinstance(intraday, dict):
        return None

    points = intraday.get("points", [])

    if not isinstance(points, list):
        return None

    prices = [
        _to_float(point.get("price"))
        for point in points
        if isinstance(point, dict)
    ]

    prices = [
        price for price in prices
        if price is not None
    ]

    if len(prices) < 20:
        return None

    short_average = sum(prices[-5:]) / 5
    long_average = sum(prices[-20:]) / 20

    if short_average > long_average:
        return "BUY"

    if short_average < long_average:
        return "SELL"

    return "WAIT"


# =========================================
# MARKET INDICATORS
# =========================================

def fetch_market_indicators() -> Dict[str, Any]:
    """
    Collect market factors.

    Priority:
    1. Yahoo intraday for EURUSD and US10Y.
    2. FRED daily data if Yahoo is unavailable.

    FRED fallback is clearly marked DAILY.
    """

    gold_intraday = fetch_gold_intraday()

    # Gold direction
    gold_trend = None

    if gold_intraday:
        prices = [
            point["price"]
            for point in gold_intraday["points"]
        ]

        gold_trend = _trend_from_prices(prices)

    # USD direction: EURUSD inverse
    eurusd = fetch_yahoo_series("EURUSD=X")

    usd_daily = None
    usd_trend = None

    if eurusd and eurusd.get("trend") in {"UP", "DOWN"}:

        usd_trend = (
            "DOWN" if eurusd["trend"] == "UP"
            else "UP"
        )

    else:
        usd_daily = fetch_fred_series("DTWEXBGS")

        if usd_daily:
            usd_trend = usd_daily["trend"]

    # US 10Y yield direction
    treasury = fetch_yahoo_series("^TNX")

    treasury_daily = None
    yields_trend = None

    if treasury and treasury.get("trend") in {"UP", "DOWN"}:

        yields_trend = treasury["trend"]

    else:
        treasury_daily = fetch_fred_series("DGS10")

        if treasury_daily:
            yields_trend = treasury_daily["trend"]

    # Technical bias from gold intraday
    technical_bias = calculate_technical_bias(
        gold_intraday
    )

    factors = {
        "gold_trend": gold_trend,
        "usd_trend": usd_trend,
        "yields_trend": yields_trend,
        "technical_bias": technical_bias
    }

    independent_factors = [
        gold_trend,
        usd_trend,
        yields_trend
    ]

    available_independent = sum(
        1 for value in independent_factors
        if value in {"UP", "DOWN"}
    )

    available_total = sum(
        1 for value in factors.values()
        if value in {"UP", "DOWN", "BUY", "SELL"}
    )

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),

        "source": {
            "gold": "XAUS",
            "usd_intraday": "YAHOO_FINANCE EURUSD=X",
            "usd_fallback": "FRED DTWEXBGS",
            "treasury_intraday": "YAHOO_FINANCE ^TNX",
            "treasury_fallback": "FRED DGS10"
        },

        "factors": factors,

        "indicators": {
            "gold_intraday": gold_intraday,
            "eurusd": eurusd,
            "usd_daily": usd_daily,
            "us10y": treasury,
            "us10y_daily": treasury_daily
        },

        "available_factors": available_total,
        "available_independent_factors": available_independent
    }


# =========================================
# MARKET REACTION
# =========================================

def calculate_market_reaction(
    previous_price: Any,
    current_price: Any
) -> Dict[str, Any]:

    previous = _to_float(previous_price)
    current = _to_float(current_price)

    if previous is None or current is None or previous == 0:
        return {
            "gold": "UNKNOWN",
            "change": None,
            "change_percent": None,
            "confirmed": False
        }

    change = current - previous
    percent = (change / previous) * 100

    direction = (
        "UP" if change > 0
        else "DOWN" if change < 0
        else "NEUTRAL"
    )

    return {
        "gold": direction,
        "change": round(change, 4),
        "change_percent": round(percent, 6),
        "confirmed": direction in {"UP", "DOWN"}
    }


# =========================================
# POST-NEWS EVENT REACTION
# =========================================

def calculate_event_reaction(
    intraday_data: Dict[str, Any],
    event_timestamp: str,
    window_minutes: int = 15
) -> Dict[str, Any]:

    if not isinstance(intraday_data, dict):
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Intraday data unavailable."
        }

    points = intraday_data.get("points", [])

    if not isinstance(points, list):
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Invalid intraday data."
        }

    event_time = _parse_timestamp(event_timestamp)

    if event_time is None:
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Invalid event timestamp."
        }

    event_unix = event_time.timestamp()

    before = [
        point for point in points
        if point["unix_time"] <= event_unix
        and event_unix - point["unix_time"] <= window_minutes * 60
    ]

    after = [
        point for point in points
        if point["unix_time"] >= event_unix
        and point["unix_time"] - event_unix <= window_minutes * 60
    ]

    if not before or not after:
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Insufficient observations around release."
        }

    before_point = max(
        before,
        key=lambda point: point["unix_time"]
    )

    after_point = min(
        after,
        key=lambda point: point["unix_time"]
    )

    if before_point["unix_time"] == after_point["unix_time"]:
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Separate pre/post prices required."
        }

    result = calculate_market_reaction(
        before_point["price"],
        after_point["price"]
    )

    result["before_timestamp"] = before_point["timestamp"]
    result["after_timestamp"] = after_point["timestamp"]
    result["source"] = "XAUS"

    return result


# =========================================
# LOCAL TEST
# =========================================

if __name__ == "__main__":

    print("RY NEWS - MARKET DATA TEST")

    gold = fetch_gold_price()
    intraday = fetch_gold_intraday()
    indicators = fetch_market_indicators()

    print("Gold available:", bool(gold))
    print("Intraday points:", intraday["count"] if intraday else 0)

    print(
        "Market factors:",
        json.dumps(indicators["factors"], indent=2)
    )

    print(
        "Available factors:",
        indicators["available_factors"]
    )

    print(
        "Independent factors:",
        indicators["available_independent_factors"]
    )

    print(
        "Sources:",
        json.dumps(indicators["source"], indent=2)
    )
