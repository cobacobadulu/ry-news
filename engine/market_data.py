
"""
RY NEWS - Market Data Engine

Data source:
XAUS Gold API (free, no API key)

Endpoints:
- Spot: https://xaus.com/api/v1/spot?compact=1
- Intraday: https://xaus.com/api/v1/intraday?symbol=xau&hours=24

No fabricated prices.
Stale or unavailable prices are rejected for signal analysis.
"""

import json
import math
import urllib.error
import urllib.request

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


SPOT_API_URL = "https://xaus.com/api/v1/spot?compact=1"

INTRADAY_API_URL = (
    "https://xaus.com/api/v1/intraday"
    "?symbol=xau&hours=24"
)

MAX_PRICE_AGE_SECONDS = 15 * 60
REQUEST_TIMEOUT = 15
MAX_RESPONSE_SIZE = 2 * 1024 * 1024


def _request_json(url: str) -> Optional[Dict[str, Any]]:
    """Fetch JSON from an API endpoint."""

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "RY-News/1.0",
            "Accept": "application/json"
        },
        method="GET"
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=REQUEST_TIMEOUT
        ) as response:

            raw_data = response.read(
                MAX_RESPONSE_SIZE + 1
            )

            if len(raw_data) > MAX_RESPONSE_SIZE:
                return None

            payload = json.loads(
                raw_data.decode("utf-8")
            )

            if not isinstance(payload, dict):
                return None

            return payload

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
    """Convert a value into a valid finite number."""

    try:
        number = float(value)

        if not math.isfinite(number):
            return None

        if number <= 0:
            return None

        return number

    except (TypeError, ValueError):
        return None


def _parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse an ISO timestamp and normalize it to UTC."""

    if not isinstance(value, str) or not value:
        return None

    try:
        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            return None

        return timestamp.astimezone(timezone.utc)

    except ValueError:
        return None


def fetch_gold_price() -> Optional[Dict[str, Any]]:
    """
    Fetch the current XAU/USD spot price.

    Returns None if the price is unavailable,
    stale, invalid, or too old.
    """

    payload = _request_json(SPOT_API_URL)

    if not payload:
        return None

    data_state = payload.get("data_state", {})

    if not isinstance(data_state, dict):
        return None

    if data_state.get("status") != "fresh":
        return None

    price = _to_float(
        payload.get("spot_usd_oz")
    )

    if price is None:
        return None

    timestamp = _parse_timestamp(
        payload.get("price_as_of")
        or data_state.get("as_of")
    )

    if timestamp is None:
        return None

    now = datetime.now(timezone.utc)

    age_seconds = (
        now - timestamp
    ).total_seconds()

    if age_seconds < -120:
        return None

    if age_seconds > MAX_PRICE_AGE_SECONDS:
        return None

    return {
        "symbol": "XAUUSD",
        "price": price,
        "timestamp": timestamp.isoformat(),
        "age_seconds": round(age_seconds, 2),
        "source": "XAUS",
        "status": "fresh",
        "currency": "USD",
        "unit": "troy_oz"
    }


def fetch_gold_intraday(
    hours: int = 24
) -> Optional[Dict[str, Any]]:
    """
    Fetch real intraday XAU/USD observations.

    XAUS records intraday prices approximately
    every five minutes.
    """

    if not isinstance(hours, int):
        return None

    if hours < 1 or hours > 48:
        return None

    url = (
        "https://xaus.com/api/v1/intraday"
        f"?symbol=xau&hours={hours}"
    )

    payload = _request_json(url)

    if not payload:
        return None

    data_state = payload.get("data_state", {})

    if not isinstance(data_state, dict):
        return None

    if data_state.get("status") != "fresh":
        return None

    raw_points = payload.get("points")

    if not isinstance(raw_points, list):
        return None

    points: List[Dict[str, Any]] = []

    for item in raw_points:
        if not isinstance(item, dict):
            continue

        try:
            unix_time = int(item.get("t"))
        except (TypeError, ValueError):
            continue

        price = _to_float(item.get("p"))

        if price is None:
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

    points.sort(
        key=lambda item: item["unix_time"]
    )

    if len(points) < 2:
        return None

    return {
        "symbol": "XAUUSD",
        "source": "XAUS",
        "status": "fresh",
        "interval_seconds": payload.get(
            "interval_seconds"
        ),
        "count": len(points),
        "points": points
    }


def calculate_market_reaction(
    previous_price: Any,
    current_price: Any
) -> Dict[str, Any]:
    """
    Calculate the direction of gold price movement.
    """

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

    change_percent = (
        change / previous
    ) * 100

    if change > 0:
        direction = "UP"
    elif change < 0:
        direction = "DOWN"
    else:
        direction = "NEUTRAL"

    return {
        "gold": direction,
        "change": round(change, 4),
        "change_percent": round(
            change_percent,
            6
        ),
        "confirmed": direction in ["UP", "DOWN"]
    }


def calculate_event_reaction(
    intraday_data: Dict[str, Any],
    event_timestamp: str,
    window_minutes: int = 15
) -> Dict[str, Any]:
    """
    Compare the nearest real price before and after
    an economic release.

    Returns UNKNOWN if valid observations are missing.
    """

    if not isinstance(intraday_data, dict):
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Intraday data is unavailable."
        }

    points = intraday_data.get("points", [])

    if not isinstance(points, list):
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": "Invalid intraday observations."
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
        and event_unix - point["unix_time"]
        <= window_minutes * 60
    ]

    after = [
        point for point in points
        if point["unix_time"] >= event_unix
        and point["unix_time"] - event_unix
        <= window_minutes * 60
    ]

    if not before or not after:
        return {
            "gold": "UNKNOWN",
            "confirmed": False,
            "reason": (
                "Insufficient price observations "
                "around the release."
            )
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
            "reason": (
                "Separate pre-release and "
                "post-release prices are required."
            )
        }

    result = calculate_market_reaction(
        before_point["price"],
        after_point["price"]
    )

    result["before_timestamp"] = (
        before_point["timestamp"]
    )

    result["after_timestamp"] = (
        after_point["timestamp"]
    )

    result["source"] = "XAUS"

    return result


if __name__ == "__main__":

    print("RY News - Market Data Test")
    print("-" * 40)

    gold = fetch_gold_price()

    if gold:
        print("Gold price:", gold["price"])
        print("Timestamp:", gold["timestamp"])
        print("Source:", gold["source"])
    else:
        print("Gold price unavailable or stale.")

    intraday = fetch_gold_intraday()

    if intraday:
        print("Intraday observations:", intraday["count"])
    else:
        print("Intraday data unavailable.")
