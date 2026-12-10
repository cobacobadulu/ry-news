
"""
RY NEWS - Market Data Engine

Fetches real XAUUSD market prices from a configured API.

Rules:
- Never generates synthetic prices.
- Invalid or unavailable data returns None.
- API credentials use environment variables.
- API timestamp is mandatory.
- Stale prices are rejected.
"""

import json
import math
import os
import urllib.error
import urllib.request

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional


API_KEY = os.getenv("GOLD_API_KEY", "").strip()
API_URL = os.getenv("GOLD_API_URL", "").strip()

REQUEST_TIMEOUT = 15
MAX_RESPONSE_BYTES = 1_000_000
MAX_FUTURE_SECONDS = 120


def _get_max_price_age() -> int:
    try:
        value = int(
            os.getenv("GOLD_MAX_PRICE_AGE_MINUTES", "15")
        )

        if value <= 0:
            raise ValueError

        return value

    except (TypeError, ValueError):
        print(
            "[RY NEWS] GOLD_MAX_PRICE_AGE_MINUTES "
            "tidak valid."
        )

        return 15


MAX_PRICE_AGE_MINUTES = _get_max_price_age()


def _to_float(value: Any) -> Optional[float]:
    """Convert a value to a valid positive finite float."""

    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)

        if not math.isfinite(number) or number <= 0:
            return None

        return number

    except (TypeError, ValueError, OverflowError):
        return None


def _parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse timezone-aware ISO 8601 timestamp."""

    if not isinstance(value, str) or not value.strip():
        return None

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            return None

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError, OverflowError):
        return None


def _is_timestamp_valid(timestamp: datetime) -> bool:
    """Reject stale and excessively future timestamps."""

    now = datetime.now(timezone.utc)

    if timestamp > now + timedelta(
        seconds=MAX_FUTURE_SECONDS
    ):
        print(
            "[RY NEWS] Timestamp API berada di masa depan."
        )
        return False

    age = now - timestamp

    if age > timedelta(
        minutes=MAX_PRICE_AGE_MINUTES
    ):
        print(
            "[RY NEWS] Data harga sudah kedaluwarsa."
        )
        return False

    return True


def fetch_gold_price() -> Optional[Dict[str, Any]]:
    """
    Fetch latest XAUUSD price.

    Expected normalized API response:

    {
        "symbol": "XAUUSD",
        "price": 2650.50,
        "timestamp": "2026-12-10T10:00:00Z"
    }

    The actual provider response must match this schema,
    or be adapted according to its official documentation.
    """

    if not API_URL:
        print(
            "[RY NEWS] GOLD_API_URL belum dikonfigurasi."
        )
        return None

    headers = {
        "Accept": "application/json",
        "User-Agent": "RY-News/1.0",
    }

    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    request = urllib.request.Request(
        API_URL,
        headers=headers,
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:

            if response.status != 200:
                print(
                    f"[RY NEWS] API status tidak valid: "
                    f"{response.status}"
                )
                return None

            content_length = response.headers.get(
                "Content-Length"
            )

            if content_length:
                try:
                    if int(content_length) > MAX_RESPONSE_BYTES:
                        print(
                            "[RY NEWS] Respons API terlalu besar."
                        )
                        return None
                except ValueError:
                    pass

            raw_data = response.read(
                MAX_RESPONSE_BYTES + 1
            )

            if len(raw_data) > MAX_RESPONSE_BYTES:
                print(
                    "[RY NEWS] Respons API melewati batas ukuran."
                )
                return None

            payload = json.loads(
                raw_data.decode("utf-8")
            )

        if not isinstance(payload, dict):
            print(
                "[RY NEWS] Format respons API bukan objek JSON."
            )
            return None

        symbol = str(
            payload.get("symbol", "")
        ).strip().upper()

        if symbol != "XAUUSD":
            print(
                "[RY NEWS] Simbol API bukan XAUUSD."
            )
            return None

        price = _to_float(
            payload.get("price")
        )

        if price is None:
            print(
                "[RY NEWS] Harga dari API tidak valid."
            )
            return None

        timestamp = _parse_timestamp(
            payload.get("timestamp")
        )

        if timestamp is None:
            print(
                "[RY NEWS] Timestamp API tidak valid "
                "atau tidak tersedia."
            )
            return None

        if not _is_timestamp_valid(timestamp):
            return None

        age_seconds = max(
            0,
            int(
                (
                    datetime.now(timezone.utc) -
                    timestamp
                ).total_seconds()
            )
        )

        return {
            "symbol": "XAUUSD",
            "price": price,
            "timestamp": timestamp.isoformat(),
            "age_seconds": age_seconds,
            "source": str(
                payload.get("source") or "configured_api"
            ),
        }

    except urllib.error.HTTPError as error:
        print(
            f"[RY NEWS] HTTP error: "
            f"{error.code} - {error.reason}"
        )
        return None

    except urllib.error.URLError as error:
        print(
            f"[RY NEWS] Koneksi API gagal: {error.reason}"
        )
        return None

    except (
        TimeoutError,
        json.JSONDecodeError,
        UnicodeDecodeError,
        ValueError,
        TypeError,
        OSError,
    ) as error:
        print(
            f"[RY NEWS] Gagal mengambil harga: {error}"
        )
        return None


def calculate_market_reaction(
    previous_price: Any,
    current_price: Any,
    minimum_change: float = 0.01,
) -> Dict[str, Any]:
    """
    Compare two valid XAUUSD prices.

    Returns:
        UP
        DOWN
        NEUTRAL
        UNKNOWN
    """

    previous = _to_float(previous_price)
    current = _to_float(current_price)

    if previous is None or current is None:
        return {
            "reaction": "UNKNOWN",
            "change": None,
            "change_percent": None,
            "confirmed": False,
        }

    try:
        minimum_change = float(minimum_change)

        if (
            not math.isfinite(minimum_change)
            or minimum_change < 0
        ):
            raise ValueError

    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            "minimum_change harus berupa angka valid "
            "dan tidak boleh negatif."
        )

    change = current - previous

    change_percent = (
        change / previous
    ) * 100

    if change > minimum_change:
        reaction = "UP"

    elif change < -minimum_change:
        reaction = "DOWN"

    else:
        reaction = "NEUTRAL"

    return {
        "reaction": reaction,
        "change": round(change, 2),
        "change_percent": round(change_percent, 4),
        "confirmed": reaction in {"UP", "DOWN"},
    }


if __name__ == "__main__":

    price_data = fetch_gold_price()

    if price_data:
        print("Latest XAUUSD price:")
        print(
            json.dumps(
                price_data,
                indent=4
            )
        )

    else:
        print(
            "Harga XAUUSD belum tersedia atau tidak valid."
        )
