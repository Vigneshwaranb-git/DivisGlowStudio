import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, IdMixin, JsonB, TimestampMixin


class User(Base, IdMixin, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('owner','staff')", name="role"),)

    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default="staff")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # two-factor sign-in (TOTP). The secret is stored encrypted; recovery codes only as hashes.
    totp_secret_enc: Mapped[str | None] = mapped_column(String(255))
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    recovery_codes: Mapped[list | None] = mapped_column(JsonB)


class Media(Base, IdMixin, TimestampMixin):
    __tablename__ = "media"
    __table_args__ = (
        CheckConstraint("kind IN ('image','video')", name="kind"),
        CheckConstraint("status IN ('draft','published')", name="status"),
    )

    kind: Mapped[str] = mapped_column(String(10))
    storage_key: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_s: Mapped[int | None] = mapped_column(Integer)
    alt_text: Mapped[str | None] = mapped_column(String(300))
    blurhash: Mapped[str | None] = mapped_column(String(100))
    variants: Mapped[dict | None] = mapped_column(JsonB)
    status: Mapped[str] = mapped_column(String(10), default="published")  # agent uploads: draft
    blur_data_url: Mapped[str | None] = mapped_column(Text)
    # Stock/sample imagery shown until the studio supplies its own. Must be gone before launch.
    is_placeholder: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class ServiceCategory(Base, IdMixin, TimestampMixin):
    __tablename__ = "service_categories"

    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Service(Base, IdMixin, TimestampMixin):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("booking_mode IN ('instant','request')", name="booking_mode"),
        CheckConstraint("booking_unit IN ('day','slot')", name="booking_unit"),
    )

    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_categories.id"))
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    short_desc: Mapped[str | None] = mapped_column(String(500))
    description_md: Mapped[str | None] = mapped_column(Text)
    base_price_paise: Mapped[int | None] = mapped_column(Integer)
    price_label: Mapped[str | None] = mapped_column(String(50))
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    booking_mode: Mapped[str] = mapped_column(String(10), default="request")
    booking_unit: Mapped[str] = mapped_column(String(10), default="day")
    advance_percent: Mapped[int] = mapped_column(Integer, default=30)
    max_per_day: Mapped[int] = mapped_column(Integer, default=1)
    inclusions: Mapped[list | None] = mapped_column(JsonB)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    seo_title: Mapped[str | None] = mapped_column(String(70))
    seo_description: Mapped[str | None] = mapped_column(String(170))
    cover_media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))


class ServiceAddon(Base, IdMixin, TimestampMixin):
    __tablename__ = "service_addons"

    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("services.id"))
    name: Mapped[str] = mapped_column(String(200))
    price_paise: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Class(Base, IdMixin, TimestampMixin):
    __tablename__ = "classes"

    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    summary: Mapped[str | None] = mapped_column(String(500))
    description_md: Mapped[str | None] = mapped_column(Text)
    syllabus: Mapped[list | None] = mapped_column(JsonB)
    duration_text: Mapped[str | None] = mapped_column(String(100))
    what_to_bring: Mapped[list | None] = mapped_column(JsonB)
    gives_certificate: Mapped[bool] = mapped_column(Boolean, default=False)
    fee_paise: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    cover_media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    seo_title: Mapped[str | None] = mapped_column(String(70))
    seo_description: Mapped[str | None] = mapped_column(String(170))


class ClassBatch(Base, IdMixin, TimestampMixin):
    __tablename__ = "class_batches"
    __table_args__ = (
        CheckConstraint("status IN ('scheduled','full','completed','cancelled')", name="status"),
    )

    class_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("classes.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    venue: Mapped[str | None] = mapped_column(String(300))
    capacity: Mapped[int] = mapped_column(Integer)
    fee_paise_override: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="scheduled")
