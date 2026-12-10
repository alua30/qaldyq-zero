import asyncio
import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import Notification, Offer, User
from .schemas import OfferOut

log = logging.getLogger("qaldyq")


async def notify(db: AsyncSession, user_id: int, text: str, offer_id: int | None = None) -> None:
    db.add(Notification(user_id=user_id, offer_id=offer_id, text=text[:500]))


def _send_sync(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
        try:
            s.starttls()
        except smtplib.SMTPException:
            pass
        if settings.SMTP_USER:
            s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        s.send_message(msg)


async def send_emails(items: list[tuple[str, str, str]]) -> None:
    """items: (to, subject, body). SMTP бапталмаса — тек лог."""
    for to, subject, body in items:
        if not settings.SMTP_HOST:
            log.info("[email-demo] to=%s subject=%s", to, subject)
            continue
        try:
            await asyncio.to_thread(_send_sync, to, subject, body)
        except Exception as e:  # noqa: BLE001
            log.warning("email failed to %s: %s", to, e)


def offer_out(
    o: Offer,
    dist_m: float | None = None,
    claim_id: int | None = None,
    claimed_by: str | None = None,
    show_contacts: bool = False,
    reason: str | None = None,
) -> OfferOut:
    d: User = o.donor
    return OfferOut(
        id=o.id,
        title=o.title,
        category=o.category,
        description=o.description or "",
        quantity=o.quantity,
        unit=o.unit,
        price=o.price,
        old_price=o.old_price,
        pickup_from=o.pickup_from,
        pickup_until=o.pickup_until,
        expires_at=o.expires_at,
        storage_conditions=o.storage_conditions,
        photo_url=o.photo_url,
        status=o.status,
        lat=o.lat,
        lon=o.lon,
        created_at=o.created_at,
        donor_id=o.donor_id,
        donor_name=d.org_name,
        donor_type=d.org_type,
        donor_phone=d.phone if show_contacts else None,
        donor_address=d.address,
        donor_map_url=d.map_url,
        distance_km=round(dist_m / 1000, 2) if dist_m is not None else None,
        claim_id=claim_id,
        claimed_by=claimed_by,
        reason=reason,
    )
