
"""
RY NEWS - Economic News Calendar

Data source:
XOOMAR Economic Calendar API

API:
https://xoomar.com/api/markets/calendar?importance=high

No API key required.

Timezone:
UTC -> Asia/Jakarta (WIB)
"""

import json
import urllib.request
import urllib.error

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional


# =========================================
# CONFIGURATION
# =========================================

API_URL = (
    "https://xoomar.com/api/markets/calendar"
    "?importance=high"
)

TIMEZONE = ZoneInfo("Asia/Jakarta")

SUPPORTED_EVENTS = [
    "NFP",
    "CPI",
    "PPI",
    "PCE",
    "FOMC"
]

PRE_NEWS_MINUTES = 30
REQUEST_TIMEOUT = 15
MAX_RESPONSE_SIZE = 2 * 1024 * 1024


# =========================================
# EVENT NORMALIZATION
# =========================================

def normalize_event(event: str) -> Optional[str]:
    """Map provider event names to RY News events."""

    if not event:
        return None

    value = str(event).strip().upper()

    if "NONFARM PAYROLL" in value:
        return "NFP"

    if "NON-FARM PAYROLL" in value:
        return "NFP"

    if "EMPLOYMENT SITUATION" in value:
        return "NFP"

    if "CONSUMER PRICE INDEX" in value:
        return "CPI"

    if value == "CPI":
        return "CPI"

    if "PRODUCER PRICE INDEX" in value:
        return "PPI"

    if value == "PPI":
        return "PPI"

    if "PERSONAL INCOME AND OUTLAYS" in value:
        return "PCE"

    if "PCE PRICE INDEX" in value:
        return "PCE"

    if value == "PCE":
        return "PCE"

    if "FOMC" in value and (
        "RATE DECISION" in value
        or "MEETING" in value
        or "MINUTES" in value
    ):
        return "FOMC"

    return None


# =========================================
# TIMESTAMP HELPERS
# =========================================

def parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse an ISO timestamp and normalize to UTC."""

    if not isinstance(value, str) or not value:
        return None

    try:
        result = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if result.tzinfo is None:
            return None

        return result.astimezone(timezone.utc)

    except ValueError:
        return None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_wib(value: datetime) -> datetime:
    return value.astimezone(TIMEZONE)


# =========================================
# API REQUEST
# =========================================

def fetch_calendar() -> Optional[Dict[str, Any]]:
    """
    Fetch high-importance economic events
    from XOOMAR.
    """

    request = urllib.request.Request(
        API_URL,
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

            raw = response.read(
                MAX_RESPONSE_SIZE + 1
            )

            if len(raw) > MAX_RESPONSE_SIZE:
                return None

            payload = json.loads(
                raw.decode("utf-8")
            )

            if not isinstance(payload, dict):
                return None

            if not isinstance(payload.get("data"), list):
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


# =========================================
# EVENT NORMALIZATION
# =========================================

def normalize_calendar_event(
    item: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """Convert a XOOMAR event into RY News format."""

    if not isinstance(item, dict):
        return None

    event = normalize_event(
        item.get("eventName")
    )

    if event not in SUPPORTED_EVENTS:
        return None

    event_time = parse_timestamp(
        item.get("scheduledAt")
    )

    if event_time is None:
        return None

    analysis_time = (
        event_time -
        timedelta(minutes=PRE_NEWS_MINUTES)
    )

    return {
        "event": event,
        "event_name": item.get("eventName"),
        "event_timestamp": event_time.isoformat(),
        "datetime_utc": event_time.isoformat(),
        "datetime_wib": to_wib(event_time).isoformat(),
        "analysis_time_utc": analysis_time.isoformat(),
        "analysis_time_wib": to_wib(analysis_time).isoformat(),

        "date_wib": to_wib(event_time).strftime("%Y-%m-%d"),
        "time_wib": to_wib(event_time).strftime("%H:%M"),

        "period": item.get("periodLabel"),
        "importance": item.get("importance"),

        "actual": item.get("actual"),
        "forecast": item.get("forecast"),
        "previous": item.get("previous"),
        "unit": item.get("unit"),

        "currency": "USD",
        "source": "XOOMAR",
        "timezone": "Asia/Jakarta"
    }


# =========================================
# PREPARE CALENDAR
# =========================================

def prepare_calendar(
    raw_events: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Normalize, filter and sort calendar events."""

    if not isinstance(raw_events, list):
        return []

    events = []

    for item in raw_events:
        normalized = normalize_calendar_event(item)

        if normalized:
            events.append(normalized)

    events.sort(
        key=lambda item: item["event_timestamp"]
    )

    return events


# =========================================
# GET UPCOMING EVENTS
# =========================================

def get_upcoming_events(
    events: Optional[List[Dict[str, Any]]] = None,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """
    Return upcoming events.

    If events are not supplied, fetch from XOOMAR.
    """

    if events is None:
        payload = fetch_calendar()

        if not payload:
            return []

        events = prepare_calendar(
            payload["data"]
        )

    now = utc_now()

    upcoming = []

    for event in events:
        event_time = parse_timestamp(
            event.get("event_timestamp")
        )

        if event_time and event_time >= now:
            upcoming.append(event)

    return upcoming[:max(0, limit)]


# =========================================
# PRE-NEWS READY EVENTS
# =========================================

def get_analysis_ready_events(
    events: List[Dict[str, Any]],
    window_minutes: int = 35,
    now: Optional[datetime] = None
) -> List[Dict[str, Any]]:
    """
    Find events inside the PRE-NEWS analysis window.

    The window starts 30 minutes before release.
    A grace period helps a scheduled workflow
    that does not run at an exact minute.
    """

    current = now or utc_now()

    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    current = current.astimezone(timezone.utc)

    ready = []

    for event in events:
        event_time = parse_timestamp(
            event.get("event_timestamp")
        )

        analysis_time = parse_timestamp(
            event.get("analysis_time_utc")
        )

        if not event_time or not analysis_time:
            continue

        window_end = analysis_time + timedelta(
            minutes=window_minutes
        )

        if (
            analysis_time <= current <= window_end
            and current < event_time
        ):
            ready.append(event)

    return ready


# =========================================
# RELEASED EVENTS
# =========================================

def get_released_events(
    events: List[Dict[str, Any]],
    lookback_minutes: int = 60,
    now: Optional[datetime] = None
) -> List[Dict[str, Any]]:
    """Find events released within the lookback period."""

    current = now or utc_now()

    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    current = current.astimezone(timezone.utc)

    released = []

    for event in events:
        event_time = parse_timestamp(
            event.get("event_timestamp")
        )

        if not event_time:
            continue

        elapsed = (
            current - event_time
        ).total_seconds()

        if 0 <= elapsed <= lookback_minutes * 60:
            released.append(event)

    return released


# =========================================
# EVENT STATUS
# =========================================

def get_event_status(
    event: Dict[str, Any],
    now: Optional[datetime] = None
) -> str:
    """Determine the current status of an event."""

    current = now or utc_now()

    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    current = current.astimezone(timezone.utc)

    event_time = parse_timestamp(
        event.get("event_timestamp")
    )

    analysis_time = parse_timestamp(
        event.get("analysis_time_utc")
    )

    if not event_time or not analysis_time:
        return "INVALID"

    if current < analysis_time:
        return "UPCOMING"

    if current < event_time:
        return "PRE_NEWS"

    return "RELEASED"


# =========================================
# MAIN TEST
# =========================================

if __name__ == "__main__":

    print("RY News - Economic Calendar")
    print("=" * 45)

    payload = fetch_calendar()

    if not payload:
        print("Calendar API unavailable.")
        raise SystemExit(1)

    events = prepare_calendar(
        payload["data"]
    )

    print("Source: XOOMAR")
    print("Events found:", len(events))
    print()

    for event in events:

        print(
            event["event"],
            "|",
            event["date_wib"],
            event["time_wib"],
            "WIB"
        )

        print(
            "Status:",
            get_event_status(event)
        )

        print(
            "Actual:",
            event["actual"],
            "| Forecast:",
            event["forecast"]
        )

        print("-" * 45)
