
"""
RY NEWS - Economic News Calendar

Manages major US economic news events.

Supported:
- NFP
- CPI
- PPI
- PCE
- FOMC

Internal timezone: UTC
Dashboard timezone: Asia/Jakarta (WIB)

Event schedules must come from a valid calendar source.
No fabricated schedules.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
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

# Tolerance allows delayed scheduled workflow executions.
PRE_NEWS_GRACE_MINUTES = 35

# POST-NEWS processing window.
POST_NEWS_LOOKBACK_MINUTES = 60


def now_utc() -> datetime:
    return datetime.now(UTC)


def parse_datetime(value: Any) -> datetime:
    """
    Parse timezone-aware ISO 8601 datetime.
    Normalize result to UTC.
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

        "event_timestamp": release_time.isoformat(),

        "datetime_utc": release_time.isoformat(),

        "datetime_wib": release_time.astimezone(
            WIB
        ).isoformat(),

        "analysis_time_utc": analysis_time.isoformat(),

        "analysis_time_wib": analysis_time.astimezone(
            WIB
        ).isoformat(),

        "currency": str(
            event.get("currency") or "USD"
        ).upper(),

        "impact": str(
            event.get("impact") or "HIGH"
        ).upper(),

        "pre_news_minutes": PRE_NEWS_MINUTES,

        "source": str(
            event.get("source") or "UNKNOWN"
        ),
    }


def prepare_calendar(
    events: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:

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
    window_minutes: int = 35,
) -> List[Dict[str, Any]]:
    """
    Find PRE-NEWS events that are due or recently missed.

    Example:
    Release: 20:30 WIB
    Analysis: 20:00 WIB

    With a 35-minute grace period, an event remains
    eligible until 35 minutes after its analysis time.

    The caller must prevent duplicate processing.
    """

    if window_minutes < 0:
        raise ValueError(
            "Window tidak boleh negatif."
        )

    now = now_utc()

    calendar = prepare_calendar(events)

    ready = []

    for event in calendar:

        analysis_time = parse_datetime(
            event["analysis_time_utc"]
        )

        release_time = parse_datetime(
            event["datetime_utc"]
        )

        grace_end = analysis_time + timedelta(
            minutes=window_minutes
        )

        # Do not run PRE-NEWS after the actual release.
        if analysis_time <= now <= grace_end:
            if now < release_time:
                ready.append(event)

    return ready


def get_released_events(
    events: List[Dict[str, Any]],
    lookback_minutes: int = POST_NEWS_LOOKBACK_MINUTES,
) -> List[Dict[str, Any]]:
    """
    Find recently released events eligible for POST-NEWS.

    The caller must verify that actual economic data
    and XAUUSD reaction are available before analysis.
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
    current_time: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Determine event lifecycle.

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

    # TEST DATA ONLY.
    # These are not official economic release schedules.

    sample_calendar = [
        {
            "event": "CPI",
            "datetime": "2026-12-15T13:30:00Z",
            "source": "TEST",
        },
        {
            "event": "NFP",
            "datetime": "2027-01-08T13:30:00Z",
            "source": "TEST",
        },
    ]

    print("UPCOMING EVENTS")
    print(get_upcoming_events(sample_calendar))

    print("\nPRE-NEWS READY EVENTS")
    print(get_analysis_ready_events(sample_calendar))

    print("\nRECENTLY RELEASED EVENTS")
    print(get_released_events(sample_calendar))
