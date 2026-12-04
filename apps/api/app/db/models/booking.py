import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    PrimaryKeyConstraint,
    Sequence,
    SmallInteger,
    String,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, IdMixin, JsonB, TimestampMixin

# Human-friendly booking references: DGS-<yy>-<5 digits>. Created by migration 0004.
booking_ref_seq = Sequence("booking_ref_seq", metadata=Base.metadata)


class Customer(Base, IdMixin, TimestampMixin):
    __tablename__ = "customers"

    name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    email: Mapped[str | None] = mapped_column(String(255))
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    city: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)


class Coupon(Base, IdMixin, TimestampMixin):
    __tablename__ = "coupons"
    __table_args__ = (CheckConstraint("kind IN ('percent','flat')", name="kind"),)

    code: Mapped[str] = mapped_column(String(40), unique=True)
    kind: Mapped[str] = mapped_column(String(10))
    value: Mapped[int] = mapped_column(Integer)  # percent, or paise for flat
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_uses: Mapped[int | None] = mapped_column(Integer)
    used_count: Mapped[int] = mapped_column(Integer, default=0)
    applies_to: Mapped[dict | None] = mapped_column(JsonB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # coupon | voucher (gift) | referral (customer share code) | reward (thank-you)
    category: Mapped[str] = mapped_column(String(12), default="coupon", server_default="coupon")
    referrer_customer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customers.id"))
    note: Mapped[str | None] = mapped_column(String(200))


class Booking(Base, IdMixin, TimestampMixin):
    """Service bookings and class enrolments.

    Double-booking protection is enforced in services/booking.py with a locked
    transaction (SELECT ... FOR UPDATE on the service row) because max_per_day may be > 1.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("booking_type IN ('service','class')", name="booking_type"),
        CheckConstraint(
            "status IN ('held','pending_approval','awaiting_payment','confirmed',"
            "'completed','cancelled','no_show')",
            name="status",
        ),
        CheckConstraint(
            "(booking_type = 'service' AND service_id IS NOT NULL) OR "
            "(booking_type = 'class' AND class_batch_id IS NOT NULL)",
            name="target_matches_type",
        ),
        Index("ix_bookings_event_date", "event_date"),
        Index("ix_bookings_status", "status"),
        Index("ix_bookings_customer_id", "customer_id"),
        Index("ix_bookings_service_date", "service_id", "event_date"),
        Index("ix_bookings_class_batch_id", "class_batch_id"),
    )

    ref_code: Mapped[str] = mapped_column(String(30), unique=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"))
    booking_type: Mapped[str] = mapped_column(String(10))
    service_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("services.id"))
    class_batch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("class_batches.id"))
    event_date: Mapped[date | None] = mapped_column(Date)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    event_type: Mapped[str | None] = mapped_column(String(80))
    venue_address: Mapped[str | None] = mapped_column(Text)
    people_count: Mapped[int] = mapped_column(Integer, default=1)
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="held")
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0)
    discount_paise: Mapped[int] = mapped_column(Integer, default=0)
    travel_fee_paise: Mapped[int] = mapped_column(Integer, default=0)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)
    advance_paise: Mapped[int] = mapped_column(Integer, default=0)
    paid_paise: Mapped[int] = mapped_column(Integer, default=0)
    coupon_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("coupons.id"))
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str | None] = mapped_column(String(60))  # web/whatsapp/voice/admin + UTM
    tracking: Mapped[dict | None] = mapped_column(JsonB)  # attribution (schemas/tracking.py)


class BookingAddon(Base):
    __tablename__ = "booking_addons"
    __table_args__ = (PrimaryKeyConstraint("booking_id", "addon_id"),)

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    addon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_addons.id"))
    price_paise: Mapped[int] = mapped_column(Integer)


class BookingAttachment(Base, IdMixin, TimestampMixin):
    __tablename__ = "booking_attachments"

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    media_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("media.id"))


class BlockedDate(Base, IdMixin, TimestampMixin):
    __tablename__ = "blocked_dates"

    date: Mapped[date] = mapped_column(Date, unique=True)
    reason: Mapped[str | None] = mapped_column(String(200))


class AvailabilityRule(Base, IdMixin, TimestampMixin):
    __tablename__ = "availability_rules"

    weekday: Mapped[int] = mapped_column(SmallInteger)  # 0=Mon
    open_time: Mapped[time] = mapped_column(Time)
    close_time: Mapped[time] = mapped_column(Time)
    slot_minutes: Mapped[int] = mapped_column(Integer, default=60)


class Payment(Base, IdMixin, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('created','paid','failed','refunded','partial_refund')", name="status"
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    provider: Mapped[str] = mapped_column(String(20), default="razorpay")
    provider_order_id: Mapped[str] = mapped_column(String(80), unique=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(80), unique=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="created")
    method: Mapped[str | None] = mapped_column(String(40))
    raw: Mapped[dict | None] = mapped_column(JsonB)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Refund(Base, IdMixin, TimestampMixin):
    __tablename__ = "refunds"

    payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("payments.id"))
    amount_paise: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(String(300))
    provider_refund_id: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="created")
