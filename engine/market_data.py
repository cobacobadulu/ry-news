"""
RY NEWS - Market Data Engine

Mengambil data harga XAUUSD dari sumber API.
Menghitung perubahan harga dan reaksi pasar.

Catatan:
- Tidak menggunakan harga buatan.
- Jika API gagal atau data tidak valid, hasilnya None.
- API key disimpan melalui environment variable.
- Timestamp wajib berasal dari API.
- Data harga yang terlalu lama akan ditolak.
"""

import json
import math
import os
import urllib.error
import urllib.request

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional


API_KEY = os.getenv("GOLD_API_KEY", "")
API_URL = os.getenv("GOLD_API_URL", "")

REQUEST_TIMEOUT = 15

# Harga lebih lama dari batas ini dianggap kedaluwarsa.
MAX_PRICE_AGE_MINUTES = int(
    os.getenv("GOLD_MAX_PRICE_AGE_MINUTES", "15")
)

# Toleransi timestamp yang sedikit lebih maju dari waktu server.
MAX_FUTURE_SECONDS = 120


def _to_float(value: Any) -> Optional[float]:
    """Mengubah nilai menjadi float positif yang valid."""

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
    """Memvalidasi timestamp dan mengubahnya ke UTC."""

    if not value or not isinstance(value, str):
        return None

    try:
        normalized = value.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)

        # Timestamp tanpa timezone tidak boleh dianggap UTC.
        if parsed.tzinfo is None:
            return None

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError, OverflowError):
        return None


def _is_timestamp_valid(timestamp: datetime) -> bool:
    """Memeriksa apakah timestamp masih layak digunakan."""

    now = datetime.now(timezone.utc)

    if timestamp > now + timedelta(seconds=MAX_FUTURE_SECONDS):
        print("[RY NEWS] Timestamp API berada di masa depan.")
        return False

    age = now - timestamp

    if age > timedelta(minutes=MAX_PRICE_AGE_MINUTES):
        print("[RY NEWS] Data harga sudah kedaluwarsa.")
        return False

    return True


def fetch_gold_price() -> Optional[Dict[str, Any]]:
    """
    Mengambil harga XAUUSD terbaru.

    API_URL dan GOLD_API_KEY harus disesuaikan dengan
    dokumentasi penyedia API yang digunakan.

    Format respons yang diharapkan:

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
                    f"[RY NEWS] API status tidak valid: "
                    f"{response.status}"
                )
                return None

            raw_data = response.read().decode("utf-8")
            payload = json.loads(raw_data)

        if not isinstance(payload, dict):
            print("[RY NEWS] Format respons API bukan objek JSON.")
            return None

        price = _to_float(payload.get("price"))

        if price is None:
            print("[RY NEWS] Harga dari API tidak valid.")
            return None

        timestamp = _parse_timestamp(
            payload.get("timestamp")
        )

        if timestamp is None:
            print("[RY NEWS] Timestamp API tidak valid atau tidak tersedia.")
            return None

        if not _is_timestamp_valid(timestamp):
            return None

        return {
            "symbol": "XAUUSD",
            "price": price,
            "timestamp": timestamp.isoformat(),
            "source": "configured_api",
        }

    except urllib.error.HTTPError as error:
        print(
            f"[RY NEWS] HTTP error: "
            f"{error.code} - {error.reason}"
        )
        return None

    except urllib.error.URLError as error:
        print(f"[RY NEWS] Koneksi API gagal: {error.reason}")
        return None

    except (
        TimeoutError,
        json.JSONDecodeError,
        UnicodeDecodeError,
        ValueError,
        TypeError,
        OSError,
    ) as error:
        print(f"[RY NEWS] Gagal mengambil harga: {error}")
        return None


def calculate_market_reaction(
    previous_price: Any,
    current_price: Any,
    minimum_change: float = 0.01,
) -> Dict[str, Any]:
    """
    Membandingkan dua harga XAUUSD.

    Returns:
        UP, DOWN, NEUTRAL, atau UNKNOWN.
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
            "minimum_change harus berupa angka "
            "valid dan tidak boleh negatif."
        )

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
        print("Latest XAUUSD price:")
        print(json.dumps(price_data, indent=4))

    else:
        print("Harga XAUUSD belum tersedia atau tidak valid.")
