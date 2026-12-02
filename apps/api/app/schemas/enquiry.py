import re
import uuid
from datetime import date

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.tracking import Tracking

_PHONE_RE = re.compile(r"^[6-9]\d{9}$")


def normalize_phone(raw: str) -> str:
    """Normalise an Indian mobile number to 10 digits (strips +91 / 0 / spaces / dashes)."""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not _PHONE_RE.match(digits):
        raise ValueError("Enter a valid 10-digit Indian mobile number")
    return digits


class EnquiryIn(BaseModel):
    @field_validator("tracking", mode="before")
    @classmethod
    def lenient_tracking(cls, v: object) -> Tracking | None:
        return Tracking.lenient(v) if isinstance(v, dict) else None

    name: str = Field(min_length=2, max_length=160)
    phone: str
    email: EmailStr | None = None
    service_interest: str | None = Field(default=None, max_length=120)
    event_date: date | None = None
    message: str | None = Field(default=None, max_length=2000)
    tracking: Tracking | None = None
    turnstile_token: str | None = None
    website: str | None = None  # honeypot: real users never fill this

    @field_validator("name", "message", "service_interest")
    @classmethod
    def strip(cls, v: str | None) -> str | None:
        return v.strip() if v else v

    @field_validator("phone")
    @classmethod
    def phone_ok(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("event_date")
    @classmethod
    def not_past(cls, v: date | None) -> date | None:
        if v and v < date.today():
            raise ValueError("Event date cannot be in the past")
        return v


class EnquiryOut(BaseModel):
    id: uuid.UUID | None = None
    status: str = "received"
