import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import core as ai
from app.constants import DONOR_TYPES, RECEIVER_TYPES
from app.database import get_db
from app.deps import get_current_user, require_role
from app.geo import distance_m
from app.models import Offer, User
from app.schemas import ChatIn, ParseOfferIn
from app.services import offer_out

router = APIRouter(prefix="/api/ai", tags=["ai"])
KZ_TZ = timezone(timedelta(hours=5))


@router.post("/chat")
async def chat(data: ChatIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    """Сайт және өнімдер бойынша AI көмекші. Қазіргі ұсыныстар контекст ретінде беріледі."""
    now = datetime.now(timezone.utc)
    la, lo = (data.lat, data.lon) if data.lat is not None and data.lon is not None else (user.lat, user.lon)
    dist = distance_m("offers", la, lo)
    rows = (await db.execute(
        select(Offer, dist.label("dist"))
        .where(Offer.status == "available", Offer.pickup_until > now, Offer.expires_at >= now.date())
        .order_by(dist).limit(40)
    )).unique().all()
    offers = []
    for o, d in rows:
        item = offer_out(o, d).model_dump()
        item["pickup_until_local"] = o.pickup_until.astimezone(KZ_TZ).strftime("%d.%m %H:%M")
        item["pickup_until_iso"] = o.pickup_until.isoformat()
        offers.append(item)

    # Хабарламалар user-дан басталып, кезектесуі керек
    msgs = [m.model_dump() for m in data.messages][-12:]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    merged: list[dict] = []
    for m in msgs:
        if merged and merged[-1]["role"] == m["role"]:
            merged[-1]["content"] += "\n" + m["content"]
        else:
            merged.append(dict(m))
    if not merged or merged[-1]["role"] != "user":
        return {"reply": {"ru": "Напишите ваш вопрос.", "en": "Please type your question."}.get(data.lang, "Сұрағыңызды жазыңыз."), "offers": [], "demo": True}

    role = "әкімші" if user.role == "admin" else (DONOR_TYPES.get(user.org_type) or RECEIVER_TYPES.get(user.org_type) or user.org_type)
    info = f"{user.org_name} ({role}), мекенжайы: {user.address or 'көрсетілмеген'}"
    res = await ai.chat(merged, offers, info, data.lang)
    by_id = {o["id"]: o for o in offers}
    mentioned: list[dict] = []
    for num in re.findall(r"#(\d+)", res["reply"]) + [str(i) for i in res.get("offer_ids", [])]:
        o = by_id.get(int(num))
        if o and o not in mentioned:
            mentioned.append(o)
    for o in mentioned:
        o.pop("pickup_until_local", None)
        o.pop("pickup_until_iso", None)
    return {"reply": res["reply"], "offers": mentioned[:6], "demo": res["demo"]}


@router.post("/parse-offer")
async def parse_offer(data: ParseOfferIn, user: User = Depends(require_role("donor"))):
    """Еркін мәтіннен («20 дана нан, 150 ₸, 21:00 дейін») ұсыныс формасын толтыру."""
    return await ai.parse_offer_text(data.text)
