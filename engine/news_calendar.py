"""
RY NEWS - Economic News Calendar

Mengelola jadwal berita ekonomi utama Amerika Serikat.
Timezone utama dashboard: Asia/Jakarta.

Jadwal harus berasal dari sumber data kalender ekonomi
yang valid. File ini tidak membuat tanggal rilis sendiri.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List
from zoneinfo import ZoneInfo


WIB = ZoneInfo("Asia/Jakarta")
UTC = ZoneInfo("UTC")

SUPPORTED_EVENTS = {
    "NFP",
    "CPI",
    "PPI",
    "PCE",
    "FOMC",
}


def parse_datetime(value: str) -> datetime:
    """Parse ISO datetime and normalize it to UTC."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError("Datetime harus berupa string ISO yang valid.")

    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if parsed.tzinfo is None:
        raise ValueError(
            "Datetime wajib memiliki informasi timezone."
        )

    return parsed.astimezone(UTC)


def normalize_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalize one calendar event."""

    if not isinstance(event, dict):
        raise TypeError("Event harus berupa dictionary.")

    name = str(event.get("event", "")).strip().upper()

    if name not in SUPPORTED_EVENTS:
        raise ValueError(f"Event tidak didukung: {name}")

    release_time = parse_datetime(event.get("datetime", ""))

    return {
        "event": name,
        "datetime_utc": release_time.isoformat(),
        "datetime_wib": release_time.astimezone(WIB).isoformat(),
        "currency": "USD",
        "impact": "HIGH",
        "analysis_time_wib": (
            release_time - timedelta(minutes=30)
        ).astimezone(WIB).isoformat(),
    }


def prepare_calendar(
    events: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Validate, normalize, and sort calendar events."""

    if not isinstance(events, list):
        raise TypeError("Calendar harus berupa list.")

    normalized = []

    for event in events:
        try:
            normalized.append(normalize_event(event))
        except (TypeError, ValueError) as error:
            print(f"[RY NEWS] Event dilewati: {error}")

    return sorted(
        normalized,
        key=lambda item: item["datetime_utc"],
    )


def get_upcoming_events(
    events: List[Dict[str, Any]],
    hours: int = 168,
) -> List[Dict[str, Any]]:
    """Return events occurring within the next specified hours."""

    if hours < 0:
        raise ValueError("Hours tidak boleh negatif.")

    now = datetime.now(UTC)
    limit = now + timedelta(hours=hours)

    calendar = prepare_calendar(events)

    return [
        event
        for event in calendar
        if now <= parse_datetime(event["datetime_utc"]) <= limit
    ]


def get_analysis_ready_events(
    events: List[Dict[str, Any]],
    window_minutes: int = 5,
) -> List[Dict[str, Any]]:
    """
    Return events whose 30-minute pre-news analysis time
    is within the specified window.
    """

    if window_minutes < 0:
        raise ValueError("Window tidak boleh negatif.")

    now = datetime.now(UTC)
    window_end = now + timedelta(minutes=window_minutes)

    calendar = prepare_calendar(events)

    ready = []

    for event in calendar:
        release_time = parse_datetime(event["datetime_utc"])
        analysis_time = release_time - timedelta(minutes=30)

        if now <= analysis_time <= window_end:
            ready.append(event)

    return ready


if __name__ == "__main__":
    # Contoh format saja, bukan jadwal berita sungguhan.
    sample_calendar = [
        {
            "event": "CPI",
            "datetime": "2026-12-15T13:30:00Z",
        },
        {
            "event": "NFP",
            "datetime": "2027-01-08T13:30:00Z",
        },
    ]

    print("Upcoming events:")
    print(get_upcoming_events(sample_calendar))

    print("\nAnalysis-ready events:")
    print(get_analysis_ready_events(sample_calendar))
