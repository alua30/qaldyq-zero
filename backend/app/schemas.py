from datetime import date, datetime, timedelta, timezone

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .constants import CATEGORIES, DONOR_TYPES, RECEIVER_TYPES, UNITS

KZ_TZ = timezone(timedelta(hours=5))


def _aware(v: datetime | None) -> datetime | None:
    if v is not None and v.tzinfo is None:
        return v.replace(tzinfo=KZ_TZ)
    return v


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=100)
    org_name: str = Field(min_length=2, max_length=150)
    org_type: str
    email: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=250)
    lat: float = Field(default=51.1694, ge=-90, le=90)
    lon: float = Field(default=71.4491, ge=-180, le=180)
    accepted_categories: list[str] = []

    @field_validator("org_type")
    @classmethod
    def _org_type(cls, v: str) -> str:
        if v not in DONOR_TYPES and v not in RECEIVER_TYPES:
            raise ValueError("Ұйым түрі қате")
        return v

    @field_validator("accepted_categories")
    @classmethod
    def _cats(cls, v: list[str]) -> list[str]:
        return [c for c in v if c in CATEGORIES]


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: str
    org_name: str
    org_type: str
    email: str | None
    phone: str | None
    address: str | None
    lat: float
    lon: float
    accepted_categories: str


class TokenOut(BaseModel):
    access_token: str
    user: UserOut


class OfferCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    category: str
    description: str = Field(default="", max_length=1000)
    quantity: float = Field(gt=0, le=100000)
    unit: str
    price: float = Field(default=0, ge=0, le=10_000_000)
    old_price: float | None = Field(default=None, ge=0, le=10_000_000)
    pickup_from: datetime | None = None
    pickup_until: datetime
    expires_at: date
    storage_conditions: str = Field(min_length=3, max_length=300)
    photo_url: str | None = Field(default=None, max_length=300)
    ai_suggestion: dict | None = None
    safety_confirmed: bool
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError("Санат қате")
        return v

    @field_validator("unit")
    @classmethod
    def _unit(cls, v: str) -> str:
        if v not in UNITS:
            raise ValueError("Өлшем бірлігі қате")
        return v

    @field_validator("pickup_from", "pickup_until")
    @classmethod
    def _tz(cls, v):
        return _aware(v)


class OfferOut(BaseModel):
    id: int
    title: str
    category: str
    description: str
    quantity: float
    unit: str
    price: float
    old_price: float | None = None
    pickup_from: datetime | None
    pickup_until: datetime
    expires_at: date
    storage_conditions: str
    photo_url: str | None
    status: str
    lat: float
    lon: float
    created_at: datetime
    donor_id: int
    donor_name: str
    donor_type: str
    donor_phone: str | None = None
    donor_address: str | None = None
    donor_map_url: str | None = None
    distance_km: float | None = None
    claim_id: int | None = None
    claimed_by: str | None = None
    reason: str | None = None


class RecipientOut(BaseModel):
    id: int
    org_name: str
    org_type: str
    address: str | None
    phone: str | None
    distance_km: float
    category_match: bool
    score: float


class ClaimOut(BaseModel):
    id: int
    status: str
    created_at: datetime
    completed_at: datetime | None
    offer: OfferOut
    receiver_name: str


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    offer_id: int | None
    text: str
    is_read: bool
    created_at: datetime


class StoreOut(BaseModel):
    id: int
    org_name: str
    org_type: str
    address: str | None
    map_url: str | None = None
    phone: str | None
    lat: float
    lon: float
    offers_count: int
    min_price: float | None = None
    free_count: int = 0
    distance_km: float | None = None


class ChatMsg(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatIn(BaseModel):
    messages: list[ChatMsg] = Field(min_length=1, max_length=30)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    lang: Literal["kk", "ru", "en"] = "kk"


class ParseOfferIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)
