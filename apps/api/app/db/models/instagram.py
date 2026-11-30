import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, IdMixin, TimestampMixin


class InstagramPost(Base, IdMixin, TimestampMixin):
    """A post shown in the site's Instagram grid.

    source='sync'   : copied from the Instagram API by the worker (media copied to our storage,
                      because Instagram CDN URLs expire).
    source='manual' : hand-picked by the admin (fallback when the API is not connected).
    """

    __tablename__ = "instagram_posts"
    __table_args__ = (
        CheckConstraint("source IN ('sync','manual')", name="source"),
        Index("ix_instagram_posts_posted_at", "posted_at"),
    )

    instagram_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    source: Mapped[str] = mapped_column(String(10), default="sync")
    media_type: Mapped[str] = mapped_column(String(20), default="IMAGE")
    caption: Mapped[str | None] = mapped_column(Text)
    permalink: Mapped[str] = mapped_column(String(500))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    pin_order: Mapped[int | None] = mapped_column(Integer)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class InstagramAccount(Base, TimestampMixin):
    """Single-row connection state. The long-lived token is stored encrypted and rotates."""

    __tablename__ = "instagram_account"

    key: Mapped[str] = mapped_column(String(20), primary_key=True, default="primary")
    username: Mapped[str | None] = mapped_column(String(80))
    ig_user_id: Mapped[str | None] = mapped_column(String(40))
    access_token_enc: Mapped[str | None] = mapped_column(Text)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_refreshed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_status: Mapped[str | None] = mapped_column(String(10))  # ok | error
    last_error: Mapped[str | None] = mapped_column(Text)
