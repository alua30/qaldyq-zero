"""Тіркелмеген қонаққа арналған басты бет деректері (байланыс мәліметтерінсіз)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..constants import UNIT_TO_KG
from ..database import get_db
from ..models import Offer
from ..services import offer_out
from .stores import list_stores

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/summary")
async def summary(db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    active = [Offer.status == "available", Offer.pickup_until > now, Offer.expires_at >= now.date()]
    available = await db.scalar(select(func.count()).select_from(Offer).where(*active)) or 0
    done = (await db.execute(
        select(Offer.unit, func.sum(Offer.quantity)).where(Offer.status == "completed").group_by(Offer.unit)
    )).all()
    saved = sum(float(q) * UNIT_TO_KG.get(u, 0.3) for u, q in done)
    preview = (await db.execute(
        select(Offer).where(*active).order_by(Offer.created_at.desc()).limit(6)
    )).unique().scalars().all()
    stores = await list_stores(db, None, None, show_phone=False)
    return {
        "available_offers": available,
        "stores": len(stores),
        "saved_kg_estimate": round(saved, 1),
        "preview": [offer_out(o) for o in preview],
        "top_stores": [s for s in stores if s.offers_count][:6],
    }
