from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..constants import CATEGORIES, DISTRICTS, DONOR_TYPES, RECEIVER_TYPES, UNITS
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["auth"])


@router.get("/meta")
async def meta():
    return {
        "categories": CATEGORIES,
        "donor_types": DONOR_TYPES,
        "receiver_types": RECEIVER_TYPES,
        "units": UNITS,
        "districts": DISTRICTS,
    }


@router.post("/auth/register", response_model=TokenOut)
async def register(data: RegisterIn, db: AsyncSession = Depends(get_db)):
    exists = await db.scalar(select(User.id).where(User.username == data.username))
    if exists:
        raise HTTPException(400, "Бұл логин бос емес")
    role = "donor" if data.org_type in DONOR_TYPES else "receiver"
    user = User(
        username=data.username,
        password_hash=hash_password(data.password),
        role=role,
        org_name=data.org_name,
        org_type=data.org_type,
        email=data.email,
        phone=data.phone,
        address=data.address,
        lat=data.lat,
        lon=data.lon,
        accepted_categories=",".join(data.accepted_categories) if role == "receiver" else "",
    )
    db.add(user)
    await db.commit()
    return TokenOut(access_token=create_token(user.id, user.role), user=UserOut.model_validate(user))


@router.post("/auth/login", response_model=TokenOut)
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.username == data.username))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Логин немесе құпия сөз қате")
    return TokenOut(access_token=create_token(user.id, user.role), user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user
