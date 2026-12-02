"""Marketing attribution sent by the website with a booking or an enquiry (spec section 15).

Everything here is optional and best-effort: a bad or missing value must never block a booking, so strings are
cleaned and truncated rather than rejected. Identifiers that can follow a person across sites (Meta browser
id, click ids) are stored only when the visitor accepted analytics cookies (`consent`).
"""

import re
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_CONSENT_ONLY = ("fbp", "fbc", "fbclid", "gclid", "event_id", "captured_at")


class Tracking(BaseModel):
    model_config = ConfigDict(extra="ignore")

    utm_source: str | None = Field(default=None, max_length=100)
    utm_medium: str | None = Field(default=None, max_length=100)
    utm_campaign: str | None = Field(default=None, max_length=150)
    utm_content: str | None = Field(default=None, max_length=150)
    utm_term: str | None = Field(default=None, max_length=150)
    referrer: str | None = Field(default=None, max_length=300)
    landing_path: str | None = Field(default=None, max_length=200)
    fbclid: str | None = Field(default=None, max_length=200)
    gclid: str | None = Field(default=None, max_length=200)
    fbp: str | None = Field(default=None, max_length=120)
    fbc: str | None = Field(default=None, max_length=250)
    event_id: str | None = Field(default=None, max_length=64)
    captured_at: int | None = Field(
        default=None, ge=0
    )  # ms since epoch when the visitor first landed
    consent: bool = False  # accepted analytics/marketing cookies

    @field_validator("*", mode="before")
    @classmethod
    def clean(cls, v: object) -> object:
        if isinstance(v, str):
            v = _CONTROL.sub("", v).strip()
            return v or None
        return v

    @classmethod
    def lenient(cls, raw: dict | None) -> "Tracking | None":
        """Build from untrusted input, truncating over-long strings instead of failing the request."""
        if not raw or not isinstance(raw, dict):
            return None
        limits = {
            name: m.max_length
            for name, f in cls.model_fields.items()
            for m in f.metadata
            if getattr(m, "max_length", None)
        }
        fixed = {
            k: (v[: limits[k]] if isinstance(v, str) and k in limits else v) for k, v in raw.items()
        }
        try:
            return cls.model_validate(fixed)
        except ValueError:
            return None

    def source_label(self) -> str | None:
        """Short label for reports: utm_source, else the referrer's host, else None (= direct)."""
        if self.utm_source:
            return self.utm_source.lower()[:60]
        if self.referrer:
            host = (urlparse(self.referrer).hostname or "").removeprefix("www.")
            return host[:60] or None
        return None

    def for_storage(self) -> dict:
        data = self.model_dump(exclude_none=True)
        if not self.consent:
            for k in _CONSENT_ONLY:
                data.pop(k, None)
        label = self.source_label()
        if label:
            data["source"] = label
        return data
