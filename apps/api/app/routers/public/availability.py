import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Service
from app.db.session import get_session
from app.services.availability import day_slots, month_availability

router = APIRouter(tags=["public"])


@router.get("/availability")
async def availability(
    service_id: uuid.UUID,
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    day: date | None = None,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Calendar for a month (available/limited/booked/blocked/past) or the slots for one day."""
    svc = await session.get(Service, service_id)
    if svc is None or not svc.is_active:
        raise HTTPException(404, "Service not found")
    if day is not None:
        return {"day": day.isoformat(), "slots": await day_slots(session, svc, day)}
    if month is None:
        raise HTTPException(422, "Provide month=YYYY-MM or day=YYYY-MM-DD")
    y, m = (int(x) for x in month.split("-"))
    return {"month": month, "days": await month_availability(session, svc, y, m)}
