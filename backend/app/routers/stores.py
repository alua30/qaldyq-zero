from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..constants import DONOR_TYPES
from ..database import get_db
from ..deps import get_current_user
from ..geo import distance_m
from ..models import Offer, User
from ..schemas import StoreOut

router = APIRouter(prefix="/api/stores", tags=["stores"])


async def list_stores(db: AsyncSession, lat: float | None, lon: float | None, show_phone: bool) -> list[StoreOut]:
    now = datetime.now(timezone.utc)
    active = (Offer.status == "available") & (Offer.pickup_until > now) & (Offer.expires_at >= now.date())
    agg = (
        select(
            Offer.donor_id.label("donor_id"),
            func.count().label("cnt"),
            func.min(Offer.price).label("min_price"),
            func.sum(case((Offer.price == 0, 1), else_=0)).label("free_cnt"),
        )
        .where(active)
        .group_by(Offer.donor_id)
        .subquery()
    )
    cols = [User, agg.c.cnt, agg.c.min_price, agg.c.free_cnt]
    has_geo = lat is not None and lon is not None
    if has_geo:
        cols.append(distance_m("users", lat, lon).label("dist"))
    stmt = (
        select(*cols)
        .outerjoin(agg, agg.c.donor_id == User.id)
        .where(User.role == "donor", User.org_type.in_(list(DONOR_TYPES)))
    )
    out = []
    for row in (await db.execute(stmt)).all():
        u = row[0]
        out.append(StoreOut(
            id=u.id, org_name=u.org_name, org_type=u.org_type, address=u.address, map_url=u.map_url,
            phone=u.phone if show_phone else None, lat=u.lat, lon=u.lon,
            offers_count=row[1] or 0, min_price=row[2], free_count=int(row[3] or 0),
            distance_km=round(row[4] / 1000, 2) if has_geo else None,
        ))
    out.sort(key=lambda s: (s.offers_count == 0, s.distance_km if s.distance_km is not None else 0))
    return out


@router.get("", response_model=list[StoreOut])
async def stores(
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await list_stores(db, lat, lon, show_phone=True)
