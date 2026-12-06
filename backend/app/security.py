import base64
import hashlib
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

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


def _fernet() -> Fernet:
    """Derive une cle Fernet 32 octets deterministe a partir de SECRET_KEY."""
    digest = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_token(plain_token: str) -> str:
    """Chiffre un jeton OAuth avant stockage en base (jamais en clair)."""
    if not plain_token:
        return ""
    return _fernet().encrypt(plain_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    """Dechiffre un jeton OAuth stocke en base pour un appel serveur Meta."""
    if not encrypted_token:
        return ""
    try:
        return _fernet().decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Token OAuth chiffre invalide ou cle secrete modifiee") from exc
