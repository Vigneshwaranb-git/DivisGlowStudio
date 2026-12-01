"""Small helpers shared by the admin routers."""

import re
import uuid
from typing import Annotated

from pydantic import StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, User

SLUG_RE = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
Slug = Annotated[str, StringConstraints(pattern=SLUG_RE, min_length=2, max_length=120)]
HTTP_URL_RE = re.compile(r"^https?://[^\s<>\"']+$")


def audit(
    session: AsyncSession,
    user: User,
    action: str,
    entity: str,
    entity_id: uuid.UUID | None,
    diff: dict | None = None,
) -> None:
    session.add(
        AuditLog(user_id=user.id, action=action, entity=entity, entity_id=entity_id, diff=diff)
    )


def changes(patch: dict, obj: object) -> dict:
    """{field: [old, new]} for the audit log."""
    return {k: [str(getattr(obj, k, None)), str(v)] for k, v in patch.items()}
