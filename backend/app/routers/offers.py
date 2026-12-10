import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

import ai
from ai import keywords as kw
from ai import matching
from ..config import settings
from ..constants import BLOCKED_CATEGORIES, CATEGORIES
from ..database import get_db
from ..deps import get_current_user, require_role
from ..geo import distance_m
from ..models import Claim, Offer, User
from ai.photos import stock_photo
from ..schemas import OfferCreate, OfferOut, RecipientOut
from ..services import notify, offer_out, send_emails

router = APIRouter(prefix="/api/offers", tags=["offers"])

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.post("/analyze")
async def analyze(file: UploadFile = File(...), user: User = Depends(require_role("donor", "admin"))):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, "Тек JPG, PNG немесе WEBP суреттері қабылданады")
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(400, "Сурет тым үлкен (максимум 8 МБ)")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ALLOWED_TYPES[file.content_type]}"
    with open(os.path.join(settings.UPLOAD_DIR, name), "wb") as f:
        f.write(data)
    suggestion = await ai.analyze_image(data, file.content_type, file.filename or "")
    return {"photo_url": f"/uploads/{name}", "suggestion": suggestion}


@router.post("", response_model=OfferOut)
async def create_offer(
    data: OfferCreate,
    bg: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("donor")),
):
    if data.category in BLOCKED_CATEGORIES:
        raise HTTPException(400, "Бұл санаттағы өнімдерді платформа арқылы беруге болмайды")
    if not data.safety_confirmed:
        raise HTTPException(400, "Өнімнің қауіпсіздігі мен жарамдылық мерзімін растау міндетті")
    if data.pickup_until <= _now():
        raise HTTPException(400, "Алу уақыты өткен болмауы керек")
    if data.pickup_from and data.pickup_from >= data.pickup_until:
        raise HTTPException(400, "Алу уақытының басы аяғынан кейін болмауы керек")
    if data.expires_at < _now().date():
        raise HTTPException(400, "Жарамдылық мерзімі өтіп кеткен өнімді жариялауға болмайды")
    if data.photo_url and not data.photo_url.startswith("/uploads/"):
        raise HTTPException(400, "Сурет сілтемесі қате")

    offer = Offer(
        donor_id=user.id,
        donor=user,
        title=data.title.strip(),
        category=data.category,
        description=data.description.strip(),
        quantity=data.quantity,
        unit=data.unit,
        price=data.price,
        old_price=data.old_price if data.old_price and data.old_price > data.price else None,
        pickup_from=data.pickup_from,
        pickup_until=data.pickup_until,
        expires_at=data.expires_at,
        storage_conditions=data.storage_conditions.strip(),
        photo_url=data.photo_url or stock_photo(data.title, data.category),
        ai_json=data.ai_suggestion,
        safety_confirmed=True,
        lat=data.lat if data.lat is not None else user.lat,
        lon=data.lon if data.lon is not None else user.lon,
    )
    db.add(offer)
    await db.flush()

    # Жақын маңдағы сәйкес алушыларға хабарлама
    dist = distance_m("users", offer.lat, offer.lon)
    rows = (await db.execute(
        select(User, dist.label("dist")).where(User.role == "receiver", dist <= settings.NOTIFY_RADIUS_KM * 1000)
    )).all()
    emails = []
    price_txt = "тегін" if offer.price == 0 else f"{offer.price:g} ₸"
    for u, d in rows:
        cats = [c for c in u.accepted_categories.split(",") if c]
        if cats and offer.category not in cats:
            continue
        text = f"Жаңа ұсыныс: {offer.title} — {user.org_name} ({round(d / 1000, 1)} км, {price_txt})"
        await notify(db, u.id, text, offer.id)
        if u.email:
            emails.append((u.email, "Qaldyq Zero: жаңа ұсыныс", text))
    await db.commit()
    bg.add_task(send_emails, emails)
    await db.refresh(offer)
    return offer_out(offer, show_contacts=True)


@router.get("", response_model=list[OfferOut])
async def list_offers(
    q: str | None = None,
    category: str | None = None,
    free_only: bool = False,
    donor_id: int | None = None,
    donor_type: str | None = None,
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    sort: str = Query("distance", pattern="^(distance|price|pickup|new|discount)$"),
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    radius_km: float | None = Query(None, gt=0, le=500),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    now = _now()
    conds = [Offer.status == "available", Offer.pickup_until > now, Offer.expires_at >= now.date()]
    if q:
        like = f"%{q.strip()}%"
        donor_ids = select(User.id).where(User.org_name.ilike(like))
        # Синонимдер: «хлеб» → нан, батон...; «жеміс» → бүкіл жеміс-көкөніс санаты
        terms, cats = kw.search_terms(q)
        alts = [Offer.title.ilike(f"%{t}%") for t in terms[:40]]
        if cats:
            alts.append(Offer.category.in_(cats))
        conds.append(or_(Offer.title.ilike(like), Offer.description.ilike(like), Offer.donor_id.in_(donor_ids), *alts))
    if category and category in CATEGORIES:
        conds.append(Offer.category == category)
    if free_only:
        conds.append(Offer.price == 0)
    if donor_id:
        conds.append(Offer.donor_id == donor_id)
    if donor_type:
        conds.append(Offer.donor_id.in_(select(User.id).where(User.org_type == donor_type)))
    if min_price is not None:
        conds.append(Offer.price >= min_price)
    if max_price is not None:
        conds.append(Offer.price <= max_price)

    order = {
        "price": [Offer.price, Offer.pickup_until],
        "pickup": [Offer.pickup_until],
        "new": [Offer.created_at.desc()],
        "discount": [func.coalesce(1 - Offer.price / func.nullif(Offer.old_price, 0), 0).desc(), Offer.price],
    }
    has_geo = lat is not None and lon is not None
    if has_geo:
        dist = distance_m("offers", lat, lon)
        if radius_km:
            conds.append(dist <= radius_km * 1000)
        by = [dist] if sort == "distance" else order[sort]
        stmt = select(Offer, dist.label("dist")).where(*conds).order_by(*by)
        rows = (await db.execute(stmt)).unique().all()
        return [offer_out(o, d) for o, d in rows]

    by = order.get(sort, [Offer.pickup_until])
    stmt = select(Offer).where(*conds).order_by(*by)
    rows = (await db.execute(stmt)).unique().scalars().all()
    return [offer_out(o) for o in rows]


@router.get("/recommended", response_model=list[OfferOut])
async def recommended(
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    limit: int = Query(6, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Пайдаланушыға арналған ұсыныстар. Балл есептеу — ai/matching.py."""
    now = _now()
    la, lo = (lat, lon) if lat is not None and lon is not None else (user.lat, user.lon)
    dist = distance_m("offers", la, lo)
    rows = (await db.execute(
        select(Offer, dist.label("dist")).where(
            Offer.status == "available", Offer.pickup_until > now, Offer.expires_at >= now.date(),
            dist <= 20_000,
        )
    )).unique().all()
    cats = [c for c in (user.accepted_categories or "").split(",") if c]
    scored = []
    for o, d in rows:
        score, why = matching.score_offer_for_user(
            category=o.category, price=o.price, old_price=o.old_price, km=d / 1000,
            hours_left=(o.pickup_until - now).total_seconds() / 3600,
            user_categories=cats, user_org_type=user.org_type,
        )
        scored.append((score, o, d, why))
    scored.sort(key=lambda x: -x[0])
    return [offer_out(o, d, reason=r) for _, o, d, r in scored[:limit]]


@router.get("/mine", response_model=list[OfferOut])
async def my_offers(db: AsyncSession = Depends(get_db), user: User = Depends(require_role("donor"))):
    offers = (await db.execute(
        select(Offer).where(Offer.donor_id == user.id).order_by(Offer.created_at.desc())
    )).unique().scalars().all()
    ids = [o.id for o in offers]
    claims = {}
    if ids:
        res = (await db.execute(
            select(Claim).where(Claim.offer_id.in_(ids), Claim.status.in_(["reserved", "completed"]))
        )).unique().scalars().all()
        claims = {c.offer_id: c for c in res}
    out = []
    for o in offers:
        c = claims.get(o.id)
        out.append(offer_out(
            o,
            claim_id=c.id if c and c.status == "reserved" else None,
            claimed_by=c.receiver.org_name if c else None,
            show_contacts=True,
        ))
    return out


@router.get("/{offer_id}/recipients", response_model=list[RecipientOut])
async def recipients(
    offer_id: int,
    radius_km: float = Query(15, gt=0, le=500),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("donor", "admin")),
):
    offer = await db.get(Offer, offer_id)
    if not offer or (user.role == "donor" and offer.donor_id != user.id):
        raise HTTPException(404, "Ұсыныс табылмады")
    dist = distance_m("users", offer.lat, offer.lon)
    rows = (await db.execute(
        select(User, dist.label("dist")).where(User.role == "receiver", dist <= radius_km * 1000)
    )).all()
    out = []
    for u, d in rows:
        cats = [c for c in (u.accepted_categories or "").split(",") if c]
        km = d / 1000
        score, match = matching.score_recipient(
            offer_category=offer.category, recipient_categories=cats,
            km=km, radius_km=radius_km, org_type=u.org_type,
        )
        out.append(RecipientOut(
            id=u.id, org_name=u.org_name, org_type=u.org_type, address=u.address, phone=u.phone,
            distance_km=round(km, 2), category_match=match, score=score,
        ))
    out.sort(key=lambda r: -r.score)
    return out


@router.post("/{offer_id}/claim")
async def claim_offer(
    offer_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("receiver")),
):
    offer = await db.scalar(select(Offer).where(Offer.id == offer_id).with_for_update(of=Offer))
    if not offer:
        raise HTTPException(404, "Ұсыныс табылмады")
    now = _now()
    if offer.status != "available" or offer.pickup_until <= now or offer.expires_at < now.date():
        raise HTTPException(400, "Ұсыныс енді қолжетімсіз")
    offer.status = "reserved"
    claim = Claim(offer_id=offer.id, receiver_id=user.id, status="reserved")
    db.add(claim)
    await notify(db, offer.donor_id, f"«{offer.title}» ұсынысын {user.org_name} броньдады", offer.id)
    await db.commit()
    return {"claim_id": claim.id, "status": "reserved"}


@router.post("/{offer_id}/cancel")
async def cancel_offer(
    offer_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    offer = await db.scalar(select(Offer).where(Offer.id == offer_id).with_for_update(of=Offer))
    if not offer or (user.role != "admin" and offer.donor_id != user.id):
        raise HTTPException(404, "Ұсыныс табылмады")
    if offer.status in ("completed", "cancelled", "expired"):
        raise HTTPException(400, "Бұл ұсынысты бас тартуға болмайды")
    res = await db.execute(select(Claim).where(Claim.offer_id == offer.id, Claim.status == "reserved"))
    for c in res.unique().scalars().all():
        c.status = "cancelled"
        await notify(db, c.receiver_id, f"«{offer.title}» ұсынысы жойылды", offer.id)
    offer.status = "cancelled"
    await db.commit()
    return {"status": "cancelled"}
