from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user, require_role
from ..models import Claim, Offer, User
from ..schemas import ClaimOut
from ..services import notify, offer_out

router = APIRouter(prefix="/api/claims", tags=["claims"])


@router.get("/mine", response_model=list[ClaimOut])
async def my_claims(db: AsyncSession = Depends(get_db), user: User = Depends(require_role("receiver"))):
    rows = (await db.execute(
        select(Claim).where(Claim.receiver_id == user.id).order_by(Claim.created_at.desc())
    )).unique().scalars().all()
    return [
        ClaimOut(
            id=c.id, status=c.status, created_at=c.created_at, completed_at=c.completed_at,
            offer=offer_out(c.offer, show_contacts=c.status != "cancelled"),
            receiver_name=c.receiver.org_name,
        )
        for c in rows
    ]


@router.post("/{claim_id}/confirm")
async def confirm_handover(
    claim_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("donor")),
):
    claim = await db.scalar(select(Claim).where(Claim.id == claim_id).with_for_update(of=Claim))
    if not claim or claim.offer.donor_id != user.id:
        raise HTTPException(404, "Бронь табылмады")
    if claim.status != "reserved":
        raise HTTPException(400, "Бронь белсенді емес")
    claim.status = "completed"
    claim.completed_at = datetime.now(timezone.utc)
    claim.offer.status = "completed"
    await notify(db, claim.receiver_id, f"«{claim.offer.title}» беру расталды. Рақмет!", claim.offer_id)
    await db.commit()
    return {"status": "completed"}


@router.post("/{claim_id}/cancel")
async def cancel_claim(
    claim_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    claim = await db.scalar(select(Claim).where(Claim.id == claim_id).with_for_update(of=Claim))
    if not claim or user.id not in (claim.receiver_id, claim.offer.donor_id):
        raise HTTPException(404, "Бронь табылмады")
    if claim.status != "reserved":
        raise HTTPException(400, "Бронь белсенді емес")
    claim.status = "cancelled"
    offer: Offer = claim.offer
    now = datetime.now(timezone.utc)
    if offer.status == "reserved":
        offer.status = "available" if (offer.pickup_until > now and offer.expires_at >= now.date()) else "expired"
    other = offer.donor_id if user.id == claim.receiver_id else claim.receiver_id
    await notify(db, other, f"«{offer.title}» брондауы бас тартылды", offer.id)
    await db.commit()
    return {"status": "cancelled"}
