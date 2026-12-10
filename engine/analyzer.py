
"""
RY NEWS - Economic News Analyzer

Analysis modes:
1. PRE_NEWS  : Preliminary prediction before release.
2. POST_NEWS : Confirmation after release.

Output:
BUY / SELL / WAIT

Timezone:
UTC internally. Dashboard uses WIB.
"""

import math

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
    return datetime.now(timezone.utc).isoformat()


def _to_number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (TypeError, ValueError):
        return None


def _normalize_direction(value: Any) -> Optional[str]:
    direction = str(value or "").strip().upper()

    if direction in VALID_DIRECTIONS:
        return direction

    return None


def _normalize_event_timestamp(value: Any) -> Optional[str]:
    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            return None

        return parsed.astimezone(timezone.utc).isoformat()

    except (TypeError, ValueError):
        return None


def _base_result(
    event: str,
    mode: str,
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:

    data = data or {}

    return {
        "event": event or "UNKNOWN",
        "mode": mode,
        "direction": "WAIT",
        "signal": "WAIT",
        "bias": "NEUTRAL",
        "status": "WAITING",
        "reason": "",
        "timestamp": _timestamp(),
        "event_timestamp": _normalize_event_timestamp(
            data.get("event_timestamp")
        ),
        "timezone": "UTC",
        "source": str(data.get("source") or "UNSPECIFIED"),
        "score": None,
        "factors_used": 0,
        "factor_details": [],
        "actual": None,
        "forecast": None,
        "difference": None,
        "expected_gold": None,
        "market_reaction": None,
    }


def analyze_pre_news(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze real market conditions before an economic release.

    Required factors:

    gold_trend:
        UP / DOWN

    usd_trend:
        UP / DOWN

    yields_trend:
        UP / DOWN

    technical_bias:
        BUY / SELL / WAIT

    Scoring:
        Gold trend:       weight 2
        USD trend:        weight 1 (inverse)
        Yields trend:     weight 1 (inverse)
        Technical bias:   weight 1

    Minimum valid factors: 3

    BUY: score >= 3
    SELL: score <= -3
    WAIT: otherwise

    This function does not fetch market data.
    """

    if not isinstance(data, dict):
        raise TypeError("Input data must be a dictionary.")

    event = str(data.get("event", "")).strip().upper()

    result = _base_result(event, "PRE_NEWS", data)

    if event not in SUPPORTED_EVENTS:
        result["reason"] = "Event tidak didukung."
        return result

    factors = data.get("factors")

    if not isinstance(factors, dict):
        result["reason"] = (
            "Data faktor pasar belum tersedia."
        )
        return result

    score = 0
    valid_count = 0
    factor_details = []

    # GOLD TREND

    gold_trend = str(
        factors.get("gold_trend", "")
    ).strip().upper()

    if gold_trend in {"UP", "DOWN"}:

        score += 2 if gold_trend == "UP" else -2

        valid_count += 1

        factor_details.append({
            "factor": "gold_trend",
            "value": gold_trend,
            "weight": 2,
        })

    # USD TREND

    usd_trend = str(
        factors.get("usd_trend", "")
    ).strip().upper()

    if usd_trend in {"UP", "DOWN"}:

        score += -1 if usd_trend == "UP" else 1

        valid_count += 1

        factor_details.append({
            "factor": "usd_trend",
            "value": usd_trend,
            "weight": 1,
        })

    # US YIELDS TREND

    yields_trend = str(
        factors.get("yields_trend", "")
    ).strip().upper()

    if yields_trend in {"UP", "DOWN"}:

        score += -1 if yields_trend == "UP" else 1

        valid_count += 1

        factor_details.append({
            "factor": "yields_trend",
            "value": yields_trend,
            "weight": 1,
        })

    # TECHNICAL BIAS

    technical_bias = _normalize_direction(
        factors.get("technical_bias")
    )

    if technical_bias in {"BUY", "SELL"}:

        score += 1 if technical_bias == "BUY" else -1

        valid_count += 1

        factor_details.append({
            "factor": "technical_bias",
            "value": technical_bias,
            "weight": 1,
        })

    result["score"] = score
    result["factors_used"] = valid_count
    result["factor_details"] = factor_details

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

        result["status"] = "NEUTRAL_BIAS"

        result["reason"] = (
            "Arah faktor pasar belum cukup kuat atau masih "
            "bercampur. Sistem memilih WAIT sebelum berita."
        )

    else:

        result["status"] = "PRELIMINARY"

        result["reason"] = (
            f"Prediksi PRE-NEWS {direction} berdasarkan "
            f"{valid_count} faktor pasar. "
            "Belum merupakan konfirmasi."
        )

    return result


def analyze_post_news(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze economic data after publication.

    NFP / CPI / PPI / PCE:

    {
        "event": "CPI",
        "actual": 3.5,
        "forecast": 3.3,
        "market_reaction": "DOWN"
    }

    FOMC:

    {
        "event": "FOMC",
        "tone": "HAWKISH",
        "market_reaction": "DOWN"
    }

    Confirmation requires macro bias and observed
    XAUUSD reaction to agree.
    """

    if not isinstance(data, dict):
        raise TypeError("Input data must be a dictionary.")

    event = str(data.get("event", "")).strip().upper()

    result = _base_result(event, "POST_NEWS", data)

    if event not in SUPPORTED_EVENTS:
        result["reason"] = "Event tidak didukung."
        return result

    reaction = str(
        data.get("market_reaction", "")
    ).strip().upper()

    if reaction not in VALID_REACTIONS:

        result["reason"] = (
            "Reaksi harga emas belum tersedia atau tidak valid."
        )

        return result

    result["market_reaction"] = reaction

    if reaction == "NEUTRAL":

        result["reason"] = (
            "Pergerakan emas belum menunjukkan arah yang jelas. "
            "Sistem memilih WAIT."
        )

        return result

    macro_bias = None

    # FOMC

    if event == "FOMC":

        tone = str(
            data.get("tone", "")
        ).strip().upper()

        if tone == "HAWKISH":
            macro_bias = "SELL"

        elif tone == "DOVISH":
            macro_bias = "BUY"

        else:

            result["reason"] = (
                "Nada kebijakan FOMC belum dapat ditentukan."
            )

            return result

    # NFP / CPI / PPI / PCE

    else:

        actual = _to_number(data.get("actual"))
        forecast = _to_number(data.get("forecast"))

        if actual is None or forecast is None:

            result["reason"] = (
                "Data actual atau forecast belum tersedia "
                "atau tidak valid."
            )

            return result

        difference = actual - forecast

        result["actual"] = actual
        result["forecast"] = forecast
        result["difference"] = difference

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

    result["expected_gold"] = expected_reaction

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
    Main analysis dispatcher.

    Supported modes:
        PRE_NEWS
        POST_NEWS

    Default:
        POST_NEWS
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

    event = str(
        data.get("event", "")
    ).strip().upper()

    result = _base_result(event, mode, data)

    result["reason"] = "Mode analisis tidak dikenali."

    return result


if __name__ == "__main__":

    # TEST DATA ONLY.
    # These examples are not actual market data or signals.

    pre_news_test = {
        "event": "CPI",
        "mode": "PRE_NEWS",
        "event_timestamp": "2026-12-10T13:30:00Z",
        "source": "TEST",
        "factors": {
            "gold_trend": "UP",
            "usd_trend": "DOWN",
            "yields_trend": "DOWN",
            "technical_bias": "BUY",
        },
    }

    post_news_test = {
        "event": "CPI",
        "mode": "POST_NEWS",
        "event_timestamp": "2026-12-10T13:30:00Z",
        "source": "TEST",
        "actual": 3.5,
        "forecast": 3.3,
        "market_reaction": "DOWN",
    }

    print("PRE-NEWS RESULT:")
    print(analyze_news(pre_news_test))

    print("\nPOST-NEWS RESULT:")
    print(analyze_news(post_news_test))
