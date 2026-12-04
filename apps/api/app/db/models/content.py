import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, IdMixin, JsonB, TimestampMixin


class GalleryItem(Base, IdMixin, TimestampMixin):
    __tablename__ = "gallery_items"

    media_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("media.id"))
    category: Mapped[str] = mapped_column(String(40))
    caption: Mapped[str | None] = mapped_column(String(300))
    look_name: Mapped[str | None] = mapped_column(String(160))
    before_media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)


class Testimonial(Base, IdMixin, TimestampMixin):
    __tablename__ = "testimonials"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="rating"),)

    customer_name: Mapped[str] = mapped_column(String(160))
    service_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("services.id"))
    rating: Mapped[int] = mapped_column(SmallInteger)
    body: Mapped[str] = mapped_column(Text)
    media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    source: Mapped[str | None] = mapped_column(String(40))
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Faq(Base, IdMixin, TimestampMixin):
    __tablename__ = "faqs"

    group_name: Mapped[str] = mapped_column(String(60))
    question: Mapped[str] = mapped_column(String(300))
    answer_md: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)


class SiteSetting(Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JsonB)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Enquiry(Base, IdMixin, TimestampMixin):
    __tablename__ = "enquiries"
    __table_args__ = (
        CheckConstraint("status IN ('new','contacted','converted','closed')", name="status"),
    )

    name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    service_interest: Mapped[str | None] = mapped_column(String(120))
    event_date: Mapped[date | None] = mapped_column(Date)
    message: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="new")
    booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bookings.id"))
    tracking: Mapped[dict | None] = mapped_column(JsonB)  # attribution (schemas/tracking.py)


class Location(Base, IdMixin, TimestampMixin):
    """Town landing page at /bridal-makeup-<slug>, written by the owner (services/locations.py)."""

    __tablename__ = "locations"

    slug: Mapped[str] = mapped_column(String(80), unique=True)
    town: Mapped[str] = mapped_column(String(80))
    headline: Mapped[str | None] = mapped_column(String(160))
    intro: Mapped[str] = mapped_column(Text, default="")
    body: Mapped[str] = mapped_column(Text, default="")
    travel_note: Mapped[str | None] = mapped_column(Text)
    faqs: Mapped[list | None] = mapped_column(JsonB)  # [{"q": ..., "a": ...}]
    seo_title: Mapped[str | None] = mapped_column(String(70))
    seo_description: Mapped[str | None] = mapped_column(String(170))
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class BlogPost(Base, IdMixin, TimestampMixin):
    """Blog article (English or Tamil); `translation_slug` links its twin in the other language."""

    __tablename__ = "blog_posts"
    __table_args__ = (CheckConstraint("lang IN ('en','ta')", name="lang"),)

    slug: Mapped[str] = mapped_column(String(120), unique=True)
    lang: Mapped[str] = mapped_column(String(2), default="en", server_default="en")
    title: Mapped[str] = mapped_column(String(200))
    excerpt: Mapped[str] = mapped_column(Text, default="")
    body: Mapped[str] = mapped_column(Text, default="")
    cover_media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    author: Mapped[str | None] = mapped_column(String(120))
    translation_slug: Mapped[str | None] = mapped_column(String(120))
    seo_title: Mapped[str | None] = mapped_column(String(70))
    seo_description: Mapped[str | None] = mapped_column(String(170))
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApiKey(Base, IdMixin, TimestampMixin):
    """Key for the agent API (/agent/v1): only a hash is stored; scopes limit what it can do."""

    __tablename__ = "api_keys"

    name: Mapped[str] = mapped_column(String(120))
    key_prefix: Mapped[str] = mapped_column(String(16))  # shown in the admin to tell keys apart
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)  # sha256 of the full key
    scopes: Mapped[list] = mapped_column(JsonB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ContentTranslation(Base, IdMixin, TimestampMixin):
    """Tamil text for a service, class or FAQ (English stays in the original row)."""

    __tablename__ = "content_translations"
    __table_args__ = (
        UniqueConstraint("entity", "entity_id", "lang", name="uq_content_translations_key"),
    )

    entity: Mapped[str] = mapped_column(String(12))  # service | class | faq
    entity_id: Mapped[uuid.UUID] = mapped_column()
    lang: Mapped[str] = mapped_column(String(2), default="ta", server_default="ta")
    fields: Mapped[dict] = mapped_column(JsonB)


class ClassLesson(Base, IdMixin, TimestampMixin):
    """A recorded lesson of a class, shown only to students enrolled in that class (private video)."""

    __tablename__ = "class_lessons"

    class_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("classes.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    video_key: Mapped[str | None] = mapped_column(String(300))  # key in the private bucket
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class Notification(Base, IdMixin, TimestampMixin):
    __tablename__ = "notifications"

    booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bookings.id"))
    channel: Mapped[str] = mapped_column(String(20))
    template: Mapped[str] = mapped_column(String(80))
    to_address: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    provider_msg_id: Mapped[str | None] = mapped_column(String(120))
    error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # outbox: rows are queued in the same transaction as the event, then sent by the worker
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict | None] = mapped_column(JsonB)  # template context + rendered preview
    dedupe_key: Mapped[str | None] = mapped_column(String(200), unique=True)
    provider: Mapped[str | None] = mapped_column(String(40))


class AuditLog(Base, IdMixin, TimestampMixin):
    __tablename__ = "audit_log"

    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[uuid.UUID | None] = mapped_column()
    diff: Mapped[dict | None] = mapped_column(JsonB)


class Certificate(Base, IdMixin, TimestampMixin):
    __tablename__ = "certificates"

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"))
    cert_no: Mapped[str] = mapped_column(String(40), unique=True)
    pdf_media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
