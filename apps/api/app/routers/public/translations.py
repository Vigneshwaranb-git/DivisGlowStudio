"""Tamil text for catalogue content: {entity: {id: {field: text}}}. Empty fields are left out (the site falls back to English)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ContentTranslation
from app.db.session import get_session
from app.routers.public.cache import public_cache

router = APIRouter(tags=["public"], dependencies=[Depends(public_cache)])


@router.get("/translations/ta")
async def tamil(session: AsyncSession = Depends(get_session)) -> dict[str, dict[str, dict[str, str]]]:
    out: dict[str, dict[str, dict[str, str]]] = {"service": {}, "class": {}, "faq": {}}
    rows = await session.scalars(select(ContentTranslation).where(ContentTranslation.lang == "ta"))
    for t in rows:
        fields = {k: v for k, v in (t.fields or {}).items() if v}
        if fields and t.entity in out:
            out[t.entity][str(t.entity_id)] = fields
    return out
