
"""
RY NEWS - MARKET DATA ENGINE

Sources:
- XAUS: XAUUSD spot and intraday
- Yahoo Finance: EURUSD and US 10Y
- FRED: fallback USD Index and US 10Y daily data

Only real observations are used.
Unavailable or stale data is rejected.
"""

import csv
import io
import json
import math
import urllib.error
import urllib.parse
import urllib.request

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


SPOT_API_URL = "https://xaus.com/api/v1/spot?compact=1"
INTRADAY_API_URL = (
    "https://xaus.com/api/v1/intraday?symbol=xau&hours=24"
)
YAHOO_CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/"
)

REQUEST_TIMEOUT = 15
MAX_RESPONSE_SIZE = 2 * 1024 * 1024
MAX_PRICE_AGE_SECONDS = 15 * 60
MAX_INDICATOR_AGE_SECONDS = 30 * 60
MAX_FRED_AGE_DAYS = 7


def _request_json(url: str) -> Optional[Dict[str, Any]]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
            ),
            "Accept": "application/json"
        }
    )

    try:
        with urllib.request.urlopen(
            request, timeout=REQUEST_TIMEOUT
        ) as response:
            raw = response.read(MAX_RESPONSE_SIZE + 1)

        if len(raw) > MAX_RESPONSE_SIZE:
            return None

        payload = json.loads(raw.decode("utf-8"))
        return payload if isinstance(payload, dict) else None

    except (
        urllib.error.URLError,
        urllib.error.HTTPError,
        TimeoutError,
        OSError,
        ValueError,
        json.JSONDecodeError
    ):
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
            unix_time, tz=timezone.utc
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

    if (
        latest_age < -120
        or latest_age > MAX_PRICE_AGE_SECONDS
    ):
        return None

    return {
        "symbol": "XAUUSD",
        "source": "XAUS",
        "status": "fresh",
        "interval_seconds": payload.get("interval_seconds"),
        "count": len(points),
        "points": points
    }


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
        "status": "fresh"
    }


def fetch_fred_series(
    series_id: str
) -> Optional[Dict[str, Any]]:
    """
    Fetch daily macroeconomic observations from FRED CSV.
    Only approved series are accepted.
    """

    if series_id not in {"DTWEXBGS", "DGS10"}:
        return None

    url = (
        "https://fred.stlouisfed.org/graph/fredgraph.csv"
        f"?id={series_id}"
    )

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "RY-News/1.0"}
    )

    try:
        with urllib.request.urlopen(
            request, timeout=REQUEST_TIMEOUT
        ) as response:
            raw = response.read(MAX_RESPONSE_SIZE + 1)

        if len(raw) > MAX_RESPONSE_SIZE:
            return None

        reader = csv.DictReader(
            io.StringIO(raw.decode("utf-8-sig"))
        )

        observations = []

        for row in reader:
            date_value = (
                row.get("observation_date")
                or row.get("DATE")
            )

            value = _to_float(row.get(series_id))

            if not date_value or value is None:
                continue

            try:
                datetime.strptime(date_value, "%Y-%m-%d")
            except ValueError:
                continue

            observations.append({
                "date": date_value,
                "price": value
            })

        if len(observations) < 5:
            return None

        observations.sort(key=lambda item: item["date"])

        latest = observations[-1]

        latest_date = datetime.strptime(
            latest["date"], "%Y-%m-%d"
        ).replace(tzinfo=timezone.utc)

        age_days = (
            datetime.now(timezone.utc) - latest_date
        ).total_seconds() / 86400

        if age_days < -1 or age_days > MAX_FRED_AGE_DAYS:
            return None

        previous = observations[-5]["price"]
        current = latest["price"]

        if current > previous:
            trend = "UP"
        elif current < previous:
            trend = "DOWN"
        else:
            trend = "NEUTRAL"

        return {
            "symbol": series_id,
            "price": current,
            "date": latest["date"],
            "trend": trend,
            "observations": len(observations),
            "source": "FRED",
            "frequency": "DAILY",
            "status": "fresh"
        }

    except (
        urllib.error.URLError,
        urllib.error.HTTPError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        ValueError
    ):
        return None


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


def fetch_market_indicators() -> Dict[str, Any]:
    """
    Collect market observations for PRE-NEWS analysis.
    FRED is used when Yahoo does not provide a usable trend.
    """

    gold_intraday = fetch_gold_intraday()

    # Yahoo primary sources
    eurusd = fetch_yahoo_series("EURUSD=X")
    treasury = fetch_yahoo_series("^TNX")

    # FRED daily fallback sources
    usd_fred = fetch_fred_series("DTWEXBGS")
    yields_fred = fetch_fred_series("DGS10")

    gold_trend = None

    if gold_intraday:
        prices = [
            point["price"]
            for point in gold_intraday["points"]
        ]
        gold_trend = _trend_from_prices(prices)

    # EURUSD rising means USD weakening against EUR.
    # EURUSD falling means USD strengthening against EUR.
    usd_trend = None
    usd_source = None

    if eurusd and eurusd.get("trend") in {"UP", "DOWN"}:
        usd_trend = (
            "DOWN" if eurusd["trend"] == "UP"
            else "UP"
        )
        usd_source = "YAHOO_EURUSD"

    elif usd_fred and usd_fred.get("trend") in {"UP", "DOWN"}:
        usd_trend = usd_fred["trend"]
        usd_source = "FRED_DTWEXBGS"

    yields_trend = None
    yields_source = None

    if treasury and treasury.get("trend") in {"UP", "DOWN"}:
        yields_trend = treasury["trend"]
        yields_source = "YAHOO_TNX"

    elif yields_fred and yields_fred.get("trend") in {"UP", "DOWN"}:
        yields_trend = yields_fred["trend"]
        yields_source = "FRED_DGS10"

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

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),

        "source": {
            "gold": "XAUS",
            "usd": usd_source,
            "treasury_yield": yields_source
        },

        "factors": factors,

        "indicators": {
            "eurusd": eurusd,
            "us10y": treasury,
            "usd_fred": usd_fred,
            "yields_fred": yields_fred
        },

        "available_factors": sum(
            1 for value in factors.values()
            if value in {"UP", "DOWN", "BUY", "SELL"}
        ),

        "available_independent_factors": sum(
            1 for value in independent_factors
            if value in {"UP", "DOWN"}
        )
    }


def calculate_market_reaction(
    previous_price: Any,
    current_price: Any
) -> Dict[str, Any]:

    previous = _to_float(previous_price)
    current = _to_float(current_price)

    if previous is None or current is None:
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


if __name__ == "__main__":
    print("RY NEWS - MARKET DATA TEST")

    gold = fetch_gold_price()
    intraday = fetch_gold_intraday()
    indicators = fetch_market_indicators()

    print("Gold:", gold)
    print("Intraday:", intraday["count"] if intraday else 0)
    print("Market factors:", indicators["factors"])
    print("Available factors:", indicators["available_factors"])
    print(
        "Independent factors:",
        indicators["available_independent_factors"]
    )
    print("Sources:", indicators["source"])
