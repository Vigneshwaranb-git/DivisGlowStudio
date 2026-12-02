import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.schemas.enquiry import normalize_phone
from app.schemas.tracking import Tracking


class CustomerIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    phone: str
    email: EmailStr | None = None
    whatsapp_opt_in: bool = False

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("phone")
    @classmethod
    def phone_ok(cls, v: str) -> str:
        return normalize_phone(v)


class BookingIn(BaseModel):
    booking_type: Literal["service", "class"]
    service_id: uuid.UUID | None = None
    class_batch_id: uuid.UUID | None = None
    event_date: date | None = None
    start_at: datetime | None = None
    addon_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    coupon_code: str | None = Field(default=None, max_length=40)
    customer: CustomerIn
    event_type: str | None = Field(default=None, max_length=80)
    venue_address: str | None = Field(default=None, max_length=500)
    people_count: int = Field(default=1, ge=1, le=50)
    notes: str | None = Field(default=None, max_length=1000)
    source: str | None = Field(default=None, max_length=60)
    tracking: Tracking | None = None
    accept_policies: Literal[True]
    turnstile_token: str | None = None

    @field_validator("tracking", mode="before")
    @classmethod
    def lenient_tracking(cls, v: object) -> Tracking | None:
        # never block a booking on bad tracking
        return Tracking.lenient(v) if isinstance(v, dict) else None

    @field_validator("start_at")
    @classmethod
    def aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("start_at must include a timezone offset")
        return v

    @model_validator(mode="after")
    def target_matches_type(self) -> "BookingIn":
        if self.booking_type == "service":
            if self.service_id is None or self.event_date is None:
                raise ValueError("service_id and event_date are required for service bookings")
            if self.class_batch_id is not None:
                raise ValueError("class_batch_id is not allowed for service bookings")
        else:
            if self.class_batch_id is None:
                raise ValueError("class_batch_id is required for class bookings")
            if self.service_id is not None or self.addon_ids:
                raise ValueError("service_id/addon_ids are not allowed for class bookings")
        return self


class BookingOut(BaseModel):
    ref_code: str
    status: str
    subtotal_paise: int
    discount_paise: int
    travel_fee_paise: int
    total_paise: int
    advance_paise: int
    paid_paise: int
    hold_expires_at: datetime | None = None


class BookingStatusOut(BookingOut):
    model_config = ConfigDict(from_attributes=True)
    booking_type: str
    title: str
    customer_name: str
    event_date: date | None = None
    start_at: datetime | None = None


class PaymentOrderOut(BaseModel):
    order_id: str
    amount_paise: int
    currency: str = "INR"
    key_id: str
    ref_code: str


class VerifyIn(BaseModel):
    razorpay_order_id: str = Field(max_length=80)
    razorpay_payment_id: str = Field(max_length=80)
    razorpay_signature: str = Field(max_length=200)


class CouponCheckIn(BaseModel):
    code: str = Field(max_length=40)
    service_id: uuid.UUID | None = None
    addon_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    class_batch_id: uuid.UUID | None = None


class CouponCheckOut(BaseModel):
    valid: bool
    discount_paise: int = 0
    message: str = ""
