from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


def _b(password: str) -> bytes:
    return password.encode("utf-8")[:72]  # bcrypt ignore au-dela de 72 octets


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_b(password), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(_b(password), hashed.encode())


def create_access_token(user_id, tenant_id, role: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    payload = {"sub": str(user_id), "tenant_id": str(tenant_id), "role": role, "exp": exp}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
