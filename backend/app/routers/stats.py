from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..constants import UNIT_TO_KG
from ..database import get_db
from ..deps import get_current_user
from ..models import Offer, User

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("")
async def stats(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    """Донор өз статистикасын, қалғандары жалпы статистиканы көреді."""
    base = []
    if user.role == "donor":
        base.append(Offer.donor_id == user.id)

    counts = dict((await db.execute(
        select(Offer.status, func.count()).where(*base).group_by(Offer.status)
    )).all())

    done = (await db.execute(
        select(Offer.category, Offer.unit, func.sum(Offer.quantity), func.count())
        .where(Offer.status == "completed", *base).group_by(Offer.category, Offer.unit)
    )).all()

    total_kg = 0.0
    by_category: dict[str, float] = {}
    by_unit: dict[str, float] = {}
    for cat, unit, qty, _ in done:
        kg = float(qty) * UNIT_TO_KG.get(unit, 0.3)
        total_kg += kg
        by_category[cat] = by_category.get(cat, 0) + kg
        by_unit[unit] = by_unit.get(unit, 0) + float(qty)

    since = datetime.now(timezone.utc) - timedelta(days=7)
    last = (await db.execute(
        select(func.date(Offer.created_at), func.count())
        .where(Offer.created_at >= since, *base).group_by(func.date(Offer.created_at))
    )).all()

    return {
        "total_offers": sum(counts.values()),
        "available": counts.get("available", 0),
        "reserved": counts.get("reserved", 0),
        "completed": counts.get("completed", 0),
        "expired": counts.get("expired", 0),
        "cancelled": counts.get("cancelled", 0),
        "saved_kg_estimate": round(total_kg, 1),
        "saved_by_unit": {k: round(v, 1) for k, v in by_unit.items()},
        "saved_by_category_kg": {k: round(v, 1) for k, v in by_category.items()},
        "offers_last_7_days": {str(d): n for d, n in last},
        "scope": "own" if user.role == "donor" else "all",
    }
