import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import or_, select, text, update

from .config import settings
from .database import Base, SessionLocal, engine
from .models import Claim, Offer, User
from ai import router as assistant
from ai.photos import stock_photo
from .routers import auth, claims, notifications, offers, public, stats, stores
from .security import hash_password

log = logging.getLogger("qaldyq")

# Демо деректер: (username, password, role, org_name, org_type, lat, lon, address, accepted_categories, phone, map_url)
# Дүкендер — Астанадағы нақты орындар (2GIS). Координаталар шамамен, ал «Картада» сілтемесі 2GIS-тегі дүкеннің өз бетін ашады.
# Ұсыныстар (өнімдер мен бағалар) — демо үшін ойдан жасалған мысалдар.
G = "https://2gis.kz/astana/firm/"
SEED_USERS = [
    ("admin", "admin123", "admin", "Әкімші", "admin", 51.1694, 71.4491, "Астана", "", None, None),
    ("bakery1", "demo123", "donor", "«Буlки» наубайханасы", "bakery", 51.1186, 71.4296,
     "Астана, Есіл ауданы, Қабанбай батыр даңғылы, 46а", "", None, G + "70000001083965965"),
    ("cafe1", "demo123", "donor", "«Центр лагмана и плова» кафесі", "cafe", 51.1858, 71.4117,
     "Астана, Сарыарқа ауданы, Бейбітшілік көшесі, 77", "", None, G + "70000001019430376"),
    ("store1", "demo123", "donor", "«Magnum» дүкені", "store", 51.1448, 71.4744,
     "Астана, Алматы ауданы, Тәуелсіздік даңғылы, 34 (ТЦ Астана Молл)", "", None, G + "70000001046650532"),
    ("store2", "demo123", "donor", "«Bek market» жеміс-көкөніс дүкені", "store", 51.0905, 71.4155,
     "Астана, Нұра ауданы, Әйтеке би көшесі, 11п", "", None, G + "70000001095656334"),
    ("farmer1", "demo123", "donor", "«Small» дүкені", "store", 51.1705, 71.4248,
     "Астана, Сарыарқа ауданы, Кенесары көшесі, 4", "", None, G + "70000001018364376"),
    ("cafe2", "demo123", "donor", "«Happy baker» наубайханасы", "bakery", 51.1812, 71.4098,
     "Астана, Сарыарқа ауданы, Жеңіс даңғылы, 43/4", "", None, G + "70000001041066257"),
    ("charity1", "demo123", "receiver", "«Meiirim» қайырымдылық қоры", "charity", 51.1801, 71.4460,
     "Астана, Байқоңыр ауданы, Бейбітшілік көшесі, 8", "bakery,fruits_veg,ready_meals", "+7 700 000 00 00", None),
    ("buyer1", "demo123", "receiver", "Айгерім", "buyer", 51.1500, 71.4600,
     "Астана, Алматы ауданы, Мәңгілік Ел даңғылы, 20", "", "+7 700 000 00 01", None),
]

# Әр дүкеннің демо өнімдері: (title, category, qty, unit, price, old_price, hours_left, expires_in_days, storage, description)
SEED_OFFERS = {
    "bakery1": [
        ("Бүгінгі ақ нан", "bakery", 15, "pcs", 120, 250, 5, 1, "Бөлме температурасы", "Таңертең пісірілген, кешке дейін сатылмай қалды."),
        ("Круассан (ассорти)", "bakery", 12, "pcs", 200, 450, 6, 1, "Бөлме температурасы", "Шоколад және жеміс салмасы бар круассандар."),
        ("Қара бидай наны", "bakery", 6, "pcs", 0, None, 4, 1, "Бөлме температурасы", "Қайырымдылыққа тегін береміз."),
    ],
    "cafe1": [
        ("Палау (порциялық)", "ready_meals", 10, "portion", 600, 1800, 3, 1, "Тоңазытқышта +2…+6°C", "Бүгін дайындалған, контейнерде."),
        ("Лағман", "ready_meals", 6, "portion", 700, 1900, 3, 1, "Тоңазытқышта +2…+6°C", "Түскі ас мәзірінен қалған порциялар."),
        ("Көкөніс салаты", "ready_meals", 8, "portion", 0, None, 2, 1, "Тоңазытқышта +2…+6°C", "Тегін — тек бүгін алып кетіңіз."),
    ],
    "store1": [
        ("Айран 1 л", "dairy", 20, "pcs", 250, 520, 20, 2, "Тоңазытқышта +2…+6°C", "Жарамдылық мерзімі жақындаған айран."),
        ("Йогурт (жеміс қосылған)", "dairy", 24, "pcs", 150, 320, 20, 2, "Тоңазытқышта +2…+6°C", "Әртүрлі дәмдер."),
        ("Гречка 900 г", "dry_goods", 10, "pcs", 350, 650, 30, 30, "Құрғақ, салқын жерде", "Қаптамасы сәл мыжылған, өнім бүтін."),
        ("Апельсин шырыны 1 л", "drinks", 12, "pcs", 400, 890, 26, 3, "Бөлме температурасы", "Жабық қаптамада."),
    ],
    "store2": [
        ("Алма (Апорт)", "fruits_veg", 8, "kg", 300, 700, 24, 3, "Салқын жерде", "Сыртқы түрі мінсіз емес, бірақ дәмді."),
        ("Қызанақ", "fruits_veg", 5, "kg", 400, 1100, 10, 2, "Салқын жерде", "Тез пісіп кеткен қызанақтар — салатқа өте жақсы."),
        ("Банан", "fruits_veg", 6, "kg", 0, None, 8, 1, "Бөлме температурасы", "Қабығы қарайған, ішінен тәтті. Тегін."),
        ("Картоп", "fruits_veg", 15, "kg", 120, 250, 30, 10, "Құрғақ, салқын жерде", "Ұсақ картоп."),
    ],
    "farmer1": [
        ("Сиыр сүті 1 л", "dairy", 15, "l", 250, 450, 12, 2, "Тоңазытқышта +2…+6°C", "Жарамдылық мерзімі ертең бітеді."),
        ("Ірімшік (үй)", "dairy", 3, "kg", 1500, 3200, 20, 3, "Тоңазытқышта +2…+6°C", "Ірімшік, салмақпен."),
        ("Қаймақ", "dairy", 10, "pcs", 300, 600, 14, 2, "Тоңазытқышта +2…+6°C", "500 г банкада."),
    ],
    "cafe2": [
        ("Даршын тоқашы", "bakery", 9, "pcs", 250, 600, 4, 1, "Бөлме температурасы", "Кешкі қалдық, жұмсақ әрі жаңа."),
        ("Сэндвич (тауық)", "ready_meals", 7, "pcs", 500, 1300, 3, 1, "Тоңазытқышта +2…+6°C", "Бүгін жиналған сэндвичтер."),
        ("Маффин", "bakery", 10, "pcs", 0, None, 5, 1, "Бөлме температурасы", "Тегін — қайырымдылыққа."),
    ],
}
# Статистика бос болмауы үшін бұрын берілген ұсыныстар: (donor, title, category, qty, unit, days_ago)
SEED_HISTORY = [
    ("bakery1", "Нан-тоқаш жиынтығы", "bakery", 30, "pcs", 1), ("cafe1", "Дайын тағам", "ready_meals", 20, "portion", 2),
    ("store2", "Көкөніс партиясы", "fruits_veg", 25, "kg", 3), ("farmer1", "Сүт", "dairy", 20, "l", 4),
    ("store1", "Йогурттар", "dairy", 30, "pcs", 5), ("cafe2", "Тоқаштар", "bakery", 15, "pcs", 6),
]


async def seed():
    async with SessionLocal() as db:
        users: dict[str, User] = {}
        for u, p, role, org, typ, lat, lon, addr, cats, phone, murl in SEED_USERS:
            obj = await db.scalar(select(User).where(User.username == u))
            if not obj:
                obj = User(username=u, password_hash=hash_password(p), role=role, org_name=org, org_type=typ,
                           lat=lat, lon=lon, address=addr, accepted_categories=cats, phone=phone,
                           map_url=murl, email=f"{u}@example.com")
                db.add(obj)
            elif role != "admin":
                # демо аккаунттардың мекенжайын жаңартамыз (ескі дерекқор үшін)
                obj.org_name, obj.org_type, obj.lat, obj.lon, obj.address, obj.phone, obj.map_url = org, typ, lat, lon, addr, phone, murl
            users[u] = obj
        await db.flush()

        now = datetime.now(timezone.utc)
        receiver = users["charity1"]
        if not await db.scalar(select(Offer.id).where(Offer.status == "completed").limit(1)):
            for uname, title, cat, qty, unit, days in SEED_HISTORY:
                d = users[uname]
                when = now - timedelta(days=days)
                o = Offer(donor_id=d.id, title=title, category=cat, quantity=qty, unit=unit, price=0,
                          pickup_until=when, expires_at=when.date(), storage_conditions="—",
                          safety_confirmed=True, status="completed", lat=d.lat, lon=d.lon, created_at=when)
                db.add(o)
                await db.flush()
                db.add(Claim(offer_id=o.id, receiver_id=receiver.id, status="completed", completed_at=when))

        # Әр демо дүкенде белсенді өнім болмаса — жаңа өнімдер қосамыз
        for uname, items in SEED_OFFERS.items():
            d = users[uname]
            has_active = await db.scalar(select(Offer.id).where(
                Offer.donor_id == d.id, Offer.status == "available", Offer.pickup_until > now).limit(1))
            if has_active:
                continue
            for title, cat, qty, unit, price, old, hours, days, storage, desc in items:
                db.add(Offer(
                    donor_id=d.id, title=title, category=cat, description=desc, quantity=qty, unit=unit,
                    price=price, old_price=old, pickup_from=now, pickup_until=now + timedelta(hours=hours),
                    expires_at=(now + timedelta(days=days)).date(), storage_conditions=storage,
                    safety_confirmed=True, status="available", lat=d.lat, lon=d.lon,
                    photo_url=stock_photo(title, cat),
                ))
        await db.flush()
        # Суреті жоқ ескі ұсыныстарға атауы бойынша фото қоямыз
        for o in (await db.execute(select(Offer).where(Offer.photo_url.is_(None)))).unique().scalars().all():
            o.photo_url = stock_photo(o.title, o.category)
        await db.commit()


async def expire_loop():
    """Уақыты немесе жарамдылық мерзімі өткен ұсыныстарды жасырады."""
    while True:
        try:
            now = datetime.now(timezone.utc)
            async with SessionLocal() as db:
                await db.execute(
                    update(Offer)
                    .where(Offer.status == "available", or_(Offer.pickup_until <= now, Offer.expires_at < now.date()))
                    .values(status="expired")
                )
                await db.commit()
        except Exception as e:  # noqa: BLE001
            log.warning("expire loop error: %s", e)
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        await conn.run_sync(Base.metadata.create_all)
        # Ескі дерекқорға жаңа баған (Alembic-сіз жеңіл миграция)
        await conn.execute(text("ALTER TABLE offers ADD COLUMN IF NOT EXISTS old_price DOUBLE PRECISION"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS map_url VARCHAR(300)"))
    await seed()
    task = asyncio.create_task(expire_loop())
    yield
    task.cancel()


app = FastAPI(title="Qaldyq Zero API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

for r in (auth, offers, claims, stats, notifications, stores, public, assistant):
    app.include_router(r.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "ai": "live" if settings.ANTHROPIC_API_KEY else "demo"}
