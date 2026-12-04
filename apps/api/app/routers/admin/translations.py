"""Tamil text for services, classes and FAQs (staff and owner). English stays in the original rows."""

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Class, ContentTranslation, Faq, Service, User
from app.db.session import get_session
from app.routers.admin.common import audit
from app.routers.deps import current_user
from app.services.revalidate import revalidate

router = APIRouter(prefix="/admin/translations", tags=["admin-translations"])

Entity = Literal["service", "class", "faq"]
# entity -> (model, {translatable field: attribute holding the English text})
ENTITIES: dict[str, tuple[Any, dict[str, str]]] = {
    "service": (Service, {"name": "name", "short_desc": "short_desc"}),
    "class": (Class, {"name": "name", "summary": "summary"}),
    "faq": (Faq, {"question": "question", "answer_md": "answer_md"}),
}
MAX_LEN = 4000


class Row(BaseModel):
    id: uuid.UUID
    english: dict[str, str]
    tamil: dict[str, str]


class TranslationIn(BaseModel):
    fields: dict[str, str]


@router.get("/{entity}", response_model=list[Row])
async def list_rows(
    entity: Entity, _: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> list[Row]:
    model, fields = ENTITIES[entity]
    rows = list(await session.scalars(select(model)))
    saved = {
        t.entity_id: t.fields
        for t in await session.scalars(
            select(ContentTranslation).where(
                ContentTranslation.entity == entity, ContentTranslation.lang == "ta"
            )
        )
    }
    return [
        Row(
            id=r.id,
            english={f: str(getattr(r, attr) or "") for f, attr in fields.items()},
            tamil={f: str(saved.get(r.id, {}).get(f, "")) for f in fields},
        )
        for r in rows
    ]


@router.put("/{entity}/{item_id}", response_model=Row)
async def save_row(
    entity: Entity,
    item_id: uuid.UUID,
    body: TranslationIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Row:
    model, fields = ENTITIES[entity]
    item = await session.get(model, item_id)
    if item is None:
        raise HTTPException(404, "Not found")
    unknown = set(body.fields) - set(fields)
    if unknown:
        raise HTTPException(422, f"Unknown field(s): {', '.join(sorted(unknown))}")
    clean = {k: v.strip() for k, v in body.fields.items() if v.strip()}
    if any(len(v) > MAX_LEN for v in clean.values()):
        raise HTTPException(422, "Text is too long")
    row = await session.scalar(
        select(ContentTranslation).where(
            ContentTranslation.entity == entity,
            ContentTranslation.entity_id == item_id,
            ContentTranslation.lang == "ta",
        )
    )
    if row is None:
        session.add(ContentTranslation(entity=entity, entity_id=item_id, lang="ta", fields=clean))
    else:
        row.fields = clean
    audit(session, user, "translation.save", entity, item_id, {"lang": "ta"})
    await session.commit()
    await revalidate("translations")
    return Row(
        id=item_id,
        english={f: str(getattr(item, attr) or "") for f, attr in fields.items()},
        tamil={f: clean.get(f, "") for f in fields},
    )
