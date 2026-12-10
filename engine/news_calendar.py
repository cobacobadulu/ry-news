"""
RY NEWS - Economic News Calendar

Mengelola kalender berita ekonomi utama Amerika Serikat.

Supported:
- NFP
- CPI
- PPI
- PCE
- FOMC

Timezone:
- Internal: UTC
- Dashboard: Asia/Jakarta (WIB)

Tidak membuat jadwal berita palsu.
Jadwal harus berasal dari sumber kalender ekonomi valid.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from zoneinfo import ZoneInfo


WIB = ZoneInfo("Asia/Jakarta")
UTC = timezone.utc

SUPPORTED_EVENTS = {
    "NFP",
    "CPI",
    "PPI",
    "PCE",
    "FOMC",
}

PRE_NEWS_MINUTES = 30


def now_utc() -> datetime:
    """Return current UTC time."""
    return datetime.now(UTC)


def parse_datetime(value: Any) -> datetime:
    """
    Parse ISO 8601 datetime and normalize to UTC.

    Example:
    2026-12-10T13:30:00Z
    2026-12-10T20:30:00+07:00
    """

    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            "Datetime harus berupa string ISO yang valid."
        )

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
    except ValueError as error:
        raise ValueError(
            "Format datetime tidak valid."
        ) from error

    if parsed.tzinfo is None:
        raise ValueError(
            "Datetime wajib memiliki timezone."
        )

    return parsed.astimezone(UTC)


def normalize_event(
    event: Dict[str, Any],
) -> Dict[str, Any]:
    """Validate and normalize one economic event."""

    if not isinstance(event, dict):
        raise TypeError(
            "Event harus berupa dictionary."
        )

    name = str(
        event.get("event", "")
    ).strip().upper()

    if name not in SUPPORTED_EVENTS:
        raise ValueError(
            f"Event tidak didukung: {name}"
        )

    release_time = parse_datetime(
        event.get("datetime")
    )

    analysis_time = release_time - timedelta(
        minutes=PRE_NEWS_MINUTES
    )

    return {
        "event": name,
        "datetime_utc": release_time.isoformat(),
        "datetime_wib": release_time.astimezone(
            WIB
        ).isoformat(),

        "analysis_time_utc": analysis_time.isoformat(),
        "analysis_time_wib": analysis_time.astimezone(
            WIB
        ).isoformat(),

        "currency": "USD",
        "impact": "HIGH",
        "pre_news_minutes": PRE_NEWS_MINUTES,
        "source": event.get("source", "unknown"),
    }


def prepare_calendar(
    events: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Validate, normalize, and sort calendar events.

    Invalid events are skipped.
    """

    if not isinstance(events, list):
        raise TypeError(
            "Calendar harus berupa list."
        )

    normalized = []

    for event in events:
        try:
            normalized.append(
                normalize_event(event)
            )

        except (TypeError, ValueError) as error:
            print(
                f"[RY NEWS] Event dilewati: {error}"
            )

    return sorted(
        normalized,
        key=lambda item: item["datetime_utc"],
    )


def get_upcoming_events(
    events: List[Dict[str, Any]],
    hours: int = 168,
) -> List[Dict[str, Any]]:
    """
    Get economic events within the next specified hours.
    """

    if hours < 0:
        raise ValueError(
            "Hours tidak boleh negatif."
        )

    now = now_utc()
    limit = now + timedelta(hours=hours)

    calendar = prepare_calendar(events)

    return [
        event
        for event in calendar
        if now <= parse_datetime(
            event["datetime_utc"]
        ) <= limit
    ]


def get_analysis_ready_events(
    events: List[Dict[str, Any]],
    window_minutes: int = 5,
) -> List[Dict[str, Any]]:
    """
    Find events whose PRE-NEWS analysis time is due.

    Example:
    Release: 20:30 WIB
    Analysis: 20:00 WIB

    With window_minutes=5, an event becomes ready
    when its analysis time is between now and 5 minutes ahead.
    """

    if window_minutes < 0:
        raise ValueError(
            "Window tidak boleh negatif."
        )

    now = now_utc()

    window_end = now + timedelta(
        minutes=window_minutes
    )

    calendar = prepare_calendar(events)

    ready = []

    for event in calendar:

        analysis_time = parse_datetime(
            event["analysis_time_utc"]
        )

        if now <= analysis_time <= window_end:
            ready.append(event)

    return ready


def get_released_events(
    events: List[Dict[str, Any]],
    lookback_minutes: int = 60,
) -> List[Dict[str, Any]]:
    """
    Find events released within the lookback period.

    These events can be processed by POST-NEWS analysis.
    """

    if lookback_minutes < 0:
        raise ValueError(
            "Lookback tidak boleh negatif."
        )

    now = now_utc()

    start_time = now - timedelta(
        minutes=lookback_minutes
    )

    calendar = prepare_calendar(events)

    released = []

    for event in calendar:

        release_time = parse_datetime(
            event["datetime_utc"]
        )

        if start_time <= release_time <= now:
            released.append(event)

    return released


def get_event_status(
    event: Dict[str, Any],
    current_time: datetime = None,
) -> Dict[str, Any]:
    """
    Determine the current lifecycle status of an event.

    Possible statuses:
    - UPCOMING
    - PRE_NEWS
    - RELEASED
    """

    normalized = normalize_event(event)

    current = current_time or now_utc()

    if current.tzinfo is None:
        raise ValueError(
            "Current time wajib memiliki timezone."
        )

    current = current.astimezone(UTC)

    release_time = parse_datetime(
        normalized["datetime_utc"]
    )

    analysis_time = parse_datetime(
        normalized["analysis_time_utc"]
    )

    if current >= release_time:
        status = "RELEASED"

    elif current >= analysis_time:
        status = "PRE_NEWS"

    else:
        status = "UPCOMING"

    normalized["status"] = status

    return normalized


if __name__ == "__main__":

    # Contoh format pengujian saja.
    # Bukan jadwal berita resmi.

    sample_calendar = [
        {
            "event": "CPI",
            "datetime": "2026-12-15T13:30:00Z",
            "source": "test",
        },
        {
            "event": "NFP",
            "datetime": "2027-01-08T13:30:00Z",
            "source": "test",
        },
    ]

    print("UPCOMING EVENTS")
    print(get_upcoming_events(sample_calendar))

    print("\nPRE-NEWS READY EVENTS")
    print(
        get_analysis_ready_events(
            sample_calendar,
            window_minutes=5,
        )
    )

    print("\nRECENTLY RELEASED EVENTS")
    print(
        get_released_events(
            sample_calendar,
            lookback_minutes=60,
        )
    )
