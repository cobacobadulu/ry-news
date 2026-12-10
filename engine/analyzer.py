"""
RY NEWS - Economic News Analyzer
Analyzes major US economic events for XAUUSD.

Output: BUY / SELL / WAIT
Timezone: Asia/Jakarta for display.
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

VALID_REACTIONS = {
    "UP",
    "DOWN",
}


def _to_number(value: Any) -> Optional[float]:
    """Convert a value to float safely."""
    if value is None or isinstance(value, bool):
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def analyze_news(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze one economic news event.

    Expected input example:

    {
        "event": "CPI",
        "actual": 3.5,
        "forecast": 3.3,
        "market_reaction": "DOWN"
    }

    For FOMC:

    {
        "event": "FOMC",
        "tone": "HAWKISH",
        "market_reaction": "DOWN"
    }

    market_reaction:
        UP   = Gold price is moving upward.
        DOWN = Gold price is moving downward.

    The analyzer only confirms a signal when the macro bias
    and gold's observed reaction point in the same direction.
    """

    if not isinstance(data, dict):
        raise TypeError("Input data must be a dictionary.")

    event = str(data.get("event", "")).strip().upper()
    reaction = str(
        data.get("market_reaction", "")
    ).strip().upper()

    result = {
        "direction": "WAIT",
        "event": event or "UNKNOWN",
        "status": "WAITING",
        "bias": "NEUTRAL",
        "reason": "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if event not in SUPPORTED_EVENTS:
        result["reason"] = "Event tidak didukung atau belum dikenali."
        return result

    if reaction not in VALID_REACTIONS:
        result["reason"] = (
            "Reaksi harga emas belum tersedia atau belum valid."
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
                "Nada kebijakan FOMC belum jelas."
            )
            return result

    else:
        actual = _to_number(data.get("actual"))
        forecast = _to_number(data.get("forecast"))

        if actual is None or forecast is None:
            result["reason"] = (
                "Data aktual atau forecast belum tersedia."
            )
            return result

        if event == "NFP":
            if actual > forecast:
                macro_bias = "SELL"
            elif actual < forecast:
                macro_bias = "BUY"

        elif event in {"CPI", "PPI", "PCE"}:
            if actual > forecast:
                macro_bias = "SELL"
            elif actual < forecast:
                macro_bias = "BUY"

        if macro_bias is None:
            result["reason"] = (
                "Data aktual sama dengan forecast. "
                "Belum ada kejutan ekonomi yang jelas."
            )
            return result

    result["bias"] = macro_bias

    expected_reaction = (
        "DOWN" if macro_bias == "SELL" else "UP"
    )

    if reaction != expected_reaction:
        result["reason"] = (
            "Reaksi emas belum mengonfirmasi bias berita. "
            "Sistem memilih WAIT."
        )
        return result

    result["direction"] = macro_bias
    result["status"] = "CONFIRMED"
    result["reason"] = (
        f"Bias {event} mengarah {macro_bias} dan "
        "reaksi harga emas telah mengonfirmasi arah tersebut."
    )

    return result


if __name__ == "__main__":
    # Test example only. This is NOT a real market signal.
    sample_data = {
        "event": "CPI",
        "actual": 3.5,
        "forecast": 3.3,
        "market_reaction": "DOWN",
    }

    print(analyze_news(sample_data))
