"""Minimal RFC 5545 iCalendar generation for the booking confirmation (add to calendar)."""

from datetime import UTC, date, datetime, timedelta


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> list[str]:
    """Content lines are limited to 75 octets; continuation lines start with a space."""
    raw = line.encode()
    if len(raw) <= 75:
        return [line]
    out: list[str] = []
    cur = ""
    for ch in line:
        limit = 75 if not out else 74  # continuation lines lose one octet to the leading space
        if len((cur + ch).encode()) > limit:
            out.append(cur if not out else f" {cur}")
            cur = ch
        else:
            cur += ch
    out.append(cur if not out else f" {cur}")
    return out


def _utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def booking_ics(
    *,
    ref: str,
    title: str,
    start: datetime | None,
    end: datetime | None,
    event_date: date | None,
    location: str | None = None,
    description: str | None = None,
    now: datetime | None = None,
) -> str:
    """Timed event when `start` is known, otherwise an all-day event on `event_date`."""
    if start is None and event_date is None:
        raise ValueError("booking has no date")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Divi's Glow Studio//Bookings//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{ref}@divisglowstudio",
        f"DTSTAMP:{_utc(now or datetime.now(UTC))}",
    ]
    if start is not None:
        lines.append(f"DTSTART:{_utc(start)}")
        lines.append(f"DTEND:{_utc(end or start + timedelta(hours=1))}")
    else:
        assert event_date is not None
        lines.append(f"DTSTART;VALUE=DATE:{event_date:%Y%m%d}")
        lines.append(f"DTEND;VALUE=DATE:{event_date + timedelta(days=1):%Y%m%d}")
    lines.append(f"SUMMARY:{_escape(title)}")
    if location:
        lines.append(f"LOCATION:{_escape(location)}")
    lines.append(f"DESCRIPTION:{_escape(description or f'Booking reference {ref}')}")
    lines += ["STATUS:CONFIRMED", "END:VEVENT", "END:VCALENDAR"]
    folded = [piece for line in lines for piece in _fold(line)]
    return "\r\n".join(folded) + "\r\n"
