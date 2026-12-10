"""
RY NEWS - Economic News Analyzer

Two analysis modes:
1. PRE_NEWS  : Prediction before economic news release.
2. POST_NEWS : Confirmation after economic news release.

Output:
BUY / SELL / WAIT

Timezone:
UTC internally. WIB is used by the dashboard.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional


SUPPORTED_EVENTS = {
    "NFP",
    "CPI",
    "PPI",
    "PCE",
    "FOMC",
}

VALID_DIRECTIONS = {
    "BUY",
    "SELL",
    "WAIT",
}

VALID_REACTIONS = {
    "UP",
    "DOWN",
    "NEUTRAL",
}


def _timestamp() -> str:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def _to_number(value: Any) -> Optional[float]:
    """Convert a value to float safely."""

    if value is None or isinstance(value, bool):
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_direction(value: Any) -> Optional[str]:
    """Normalize BUY, SELL, or WAIT values."""

    direction = str(value or "").strip().upper()

    if direction in VALID_DIRECTIONS:
        return direction

    return None


def _base_result(event: str, mode: str) -> Dict[str, Any]:
    """Create a standard analysis result."""

    return {
        "event": event or "UNKNOWN",
        "mode": mode,
        "direction": "WAIT",
        "signal": "WAIT",
        "bias": "NEUTRAL",
        "status": "WAITING",
        "reason": "",
        "timestamp": _timestamp(),
        "timezone": "UTC",
    }


def analyze_pre_news(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze market conditions before a news release.

    Expected input:

    {
        "event": "CPI",
        "factors": {
            "gold_trend": "UP",
            "usd_trend": "DOWN",
            "yields_trend": "DOWN",
            "technical_bias": "BUY"
        }
    }

    Valid factor values:
        UP / DOWN / NEUTRAL
        BUY / SELL / WAIT

    Scoring:
        Gold trend:       weight 2
        USD trend:        weight 1 (inverse for gold)
        Yields trend:     weight 1 (inverse for gold)
        Technical bias:   weight 1

    At least 3 valid factors are required.
    A score of +3 or higher produces BUY.
    A score of -3 or lower produces SELL.
    Otherwise the result is WAIT.

    IMPORTANT:
    Factors must come from real market data.
    This function does not fetch market data itself.
    """

    if not isinstance(data, dict):
        raise TypeError("Input data must be a dictionary.")

    event = str(data.get("event", "")).strip().upper()
    result = _base_result(event, "PRE_NEWS")

    if event not in SUPPORTED_EVENTS:
        result["reason"] = "Event tidak didukung."
        return result

    factors = data.get("factors")

    if not isinstance(factors, dict):
        result["reason"] = "Data faktor pasar belum tersedia."
        return result

    score = 0
    valid_count = 0
    factor_details = []

    # Gold trend: follows the direction of gold.
    gold_trend = str(
        factors.get("gold_trend", "")
    ).strip().upper()

    if gold_trend in {"UP", "DOWN"}:
        score += 2 if gold_trend == "UP" else -2
        valid_count += 1
        factor_details.append("Gold trend tersedia.")

    # USD trend: inverse relationship is a general macro tendency.
    usd_trend = str(
        factors.get("usd_trend", "")
    ).strip().upper()

    if usd_trend in {"UP", "DOWN"}:
        score += -1 if usd_trend == "UP" else 1
        valid_count += 1
        factor_details.append("USD trend tersedia.")

    # Bond yields: rising yields can pressure gold, generally.
    yields_trend = str(
        factors.get("yields_trend", "")
    ).strip().upper()

    if yields_trend in {"UP", "DOWN"}:
        score += -1 if yields_trend == "UP" else 1
        valid_count += 1
        factor_details.append("US yields trend tersedia.")

    # Technical bias: supplied by a separate technical analysis module.
    technical_bias = _normalize_direction(
        factors.get("technical_bias")
    )

    if technical_bias in {"BUY", "SELL"}:
        score += 1 if technical_bias == "BUY" else -1
        valid_count += 1
        factor_details.append("Technical bias tersedia.")

    result["score"] = score
    result["factors_used"] = valid_count

    if valid_count < 3:
        result["reason"] = (
            "Faktor pasar belum cukup untuk menghasilkan "
            "prediksi PRE-NEWS. Minimal 3 faktor valid diperlukan."
        )
        return result

    if score >= 3:
        direction = "BUY"

    elif score <= -3:
        direction = "SELL"

    else:
        direction = "WAIT"

    result["direction"] = direction
    result["signal"] = direction
    result["bias"] = direction

    if direction == "WAIT":
        result["status"] = "WAITING"
        result["reason"] = (
            "Arah faktor pasar belum cukup kuat atau masih "
            "bercampur. Sistem memilih WAIT sebelum berita."
        )
    else:
        result["status"] = "PRELIMINARY"
        result["reason"] = (
            f"Prediksi PRE-NEWS {direction} berdasarkan "
            f"{valid_count} faktor pasar. "
            "Ini prediksi awal, belum merupakan konfirmasi."
        )

    result["factor_details"] = factor_details

    return result


def analyze_post_news(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze an economic release after publication.

    NFP, CPI, PPI, PCE input:

    {
        "event": "CPI",
        "actual": 3.5,
        "forecast": 3.3,
        "market_reaction": "DOWN"
    }

    FOMC input:

    {
        "event": "FOMC",
        "tone": "HAWKISH",
        "market_reaction": "DOWN"
    }

    Gold reaction:
        UP      = Gold price moves upward.
        DOWN    = Gold price moves downward.
        NEUTRAL = No clear direction.

    A BUY or SELL is only confirmed when the macro bias
    and observed gold reaction agree.
    """

    if not isinstance(data, dict):
        raise TypeError("Input data must be a dictionary.")

    event = str(data.get("event", "")).strip().upper()

    reaction = str(
        data.get("market_reaction", "")
    ).strip().upper()

    result = _base_result(event, "POST_NEWS")

    if event not in SUPPORTED_EVENTS:
        result["reason"] = "Event tidak didukung."
        return result

    if reaction not in VALID_REACTIONS:
        result["reason"] = (
            "Reaksi harga emas belum tersedia atau tidak valid."
        )
        return result

    if reaction == "NEUTRAL":
        result["reason"] = (
            "Pergerakan emas belum menunjukkan arah yang jelas. "
            "Sistem memilih WAIT."
        )
        return result

    macro_bias = None

    if event == "FOMC":
        tone = str(data.get("tone", "")).strip().upper()

        if tone == "HAWKISH":
            macro_bias = "SELL"

        elif tone == "DOVISH":
            macro_bias = "BUY"

        else:
            result["reason"] = (
                "Nada kebijakan FOMC belum dapat ditentukan."
            )
            return result

    else:
        actual = _to_number(data.get("actual"))
        forecast = _to_number(data.get("forecast"))

        if actual is None or forecast is None:
            result["reason"] = (
                "Data actual atau forecast belum tersedia."
            )
            return result

        if event in {"NFP", "CPI", "PPI", "PCE"}:

            if actual > forecast:
                macro_bias = "SELL"

            elif actual < forecast:
                macro_bias = "BUY"

            else:
                result["reason"] = (
                    "Actual sama dengan forecast. "
                    "Belum ada kejutan data yang jelas."
                )
                return result

    result["bias"] = macro_bias

    expected_reaction = (
        "UP" if macro_bias == "BUY" else "DOWN"
    )

    if reaction != expected_reaction:
        result["reason"] = (
            f"Bias makro mengarah {macro_bias}, tetapi "
            "reaksi XAUUSD tidak searah. Sistem memilih WAIT."
        )
        return result

    result["direction"] = macro_bias
    result["signal"] = macro_bias
    result["status"] = "CONFIRMED"

    result["reason"] = (
        f"Data {event} dan reaksi XAUUSD searah. "
        f"Arah yang terkonfirmasi: {macro_bias}."
    )

    return result


def analyze_news(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Backward-compatible analysis function.

    mode:
        PRE_NEWS
        POST_NEWS

    If mode is omitted, POST_NEWS is used.
    """

    if not isinstance(data, dict):
        raise TypeError("Input data must be a dictionary.")

    mode = str(
        data.get("mode", "POST_NEWS")
    ).strip().upper()

    if mode == "PRE_NEWS":
        return analyze_pre_news(data)

    if mode == "POST_NEWS":
        return analyze_post_news(data)

    result = _base_result(
        str(data.get("event", "")).strip().upper(),
        mode,
    )

    result["reason"] = "Mode analisis tidak dikenali."

    return result


if __name__ == "__main__":

    # TEST 1: PRE-NEWS
    # Contoh faktor untuk menguji fungsi.
    # Bukan data pasar aktual atau sinyal trading.

    pre_news_test = {
        "event": "CPI",
        "mode": "PRE_NEWS",
        "factors": {
            "gold_trend": "UP",
            "usd_trend": "DOWN",
            "yields_trend": "DOWN",
            "technical_bias": "BUY",
        },
    }

    # TEST 2: POST-NEWS
    # Contoh data untuk menguji fungsi.
    # Bukan rilis ekonomi aktual.

    post_news_test = {
        "event": "CPI",
        "mode": "POST_NEWS",
        "actual": 3.5,
        "forecast": 3.3,
        "market_reaction": "DOWN",
    }

    print("PRE-NEWS RESULT:")
    print(analyze_news(pre_news_test))

    print("\nPOST-NEWS RESULT:")
    print(analyze_news(post_news_test))
