from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from .database import get_db
from .models import User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(401, "Кіру қажет")
    payload = decode_token(creds.credentials)
    if not payload:
        raise HTTPException(401, "Токен жарамсыз немесе мерзімі өткен")
    user = await db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "Пайдаланушы табылмады")
    return user


def require_role(*roles: str):
    async def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Бұл әрекетке рұқсат жоқ")
        return user

    return checker
