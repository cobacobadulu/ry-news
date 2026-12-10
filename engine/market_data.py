"""
RY NEWS - Market Data Engine

Mengambil data harga XAUUSD dari sumber API.
Menghitung perubahan harga dan reaksi pasar.

Catatan:
- Tidak menggunakan harga buatan.
- Jika API gagal atau data tidak valid, hasilnya None.
- API key disimpan melalui environment variable.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from datetime import datetime, timezone
from typing import Any, Dict, Optional


API_KEY = os.getenv("GOLD_API_KEY", "")
API_URL = os.getenv("GOLD_API_URL", "")

REQUEST_TIMEOUT = 15


def _to_float(value: Any) -> Optional[float]:
    """Convert input safely to float."""

    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)

        if number <= 0:
            return None

        return number

    except (TypeError, ValueError):
        return None


def fetch_gold_price() -> Optional[Dict[str, Any]]:
    """
    Fetch the latest XAUUSD price.

    API_URL and GOLD_API_KEY must be configured according
    to the selected provider's API documentation.

    Expected normalized response:
    {
        "price": 2650.50,
        "timestamp": "2026-12-10T10:00:00Z"
    }
    """

    if not API_URL:
        print("[RY NEWS] GOLD_API_URL belum dikonfigurasi.")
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
                    f"[RY NEWS] API status: {response.status}"
                )
                return None

            payload = json.loads(
                response.read().decode("utf-8")
            )

        price = _to_float(payload.get("price"))

        if price is None:
            print("[RY NEWS] Harga dari API tidak valid.")
            return None

        timestamp = payload.get("timestamp")

        if timestamp:
            parsed = datetime.fromisoformat(
                str(timestamp).replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                print("[RY NEWS] Timestamp tidak memiliki timezone.")
                return None

            timestamp = parsed.astimezone(
                timezone.utc
            ).isoformat()
        else:
            timestamp = datetime.now(
                timezone.utc
            ).isoformat()

        return {
            "symbol": "XAUUSD",
            "price": price,
            "timestamp": timestamp,
            "source": "configured_api",
        }

    except (
        urllib.error.URLError,
        TimeoutError,
        json.JSONDecodeError,
        ValueError,
        TypeError,
    ) as error:
        print(f"[RY NEWS] Gagal mengambil harga: {error}")
        return None


def calculate_market_reaction(
    previous_price: Any,
    current_price: Any,
    minimum_change: float = 0.01,
) -> Dict[str, Any]:
    """
    Compare two gold prices.

    Returns UP, DOWN, or NEUTRAL.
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

    if minimum_change < 0:
        raise ValueError("minimum_change tidak boleh negatif.")

    change = current - previous
    change_percent = (change / previous) * 100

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
        print("Latest gold price:")
        print(json.dumps(price_data, indent=4))

    else:
        print("Harga emas belum tersedia.")
