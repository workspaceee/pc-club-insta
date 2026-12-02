"""Secret storage: integration secrets are encrypted at rest (Fernet) and never
returned to the browser in full."""
from cryptography.fernet import Fernet, InvalidToken

from core.config import APP_ENCRYPTION_KEY

_fernet = Fernet(APP_ENCRYPTION_KEY.encode()) if APP_ENCRYPTION_KEY else None


def encrypt(value: str) -> str:
    if not _fernet:
        raise RuntimeError("APP_ENCRYPTION_KEY is not configured")
    return _fernet.encrypt(value.encode()).decode()


def decrypt(value: str | None) -> str:
    if not value or not _fernet:
        return ""
    try:
        return _fernet.decrypt(value.encode()).decode()
    except InvalidToken:
        return ""


def mask(plain: str) -> str:
    if not plain:
        return ""
    if len(plain) <= 8:
        return "••••"
    return f"{plain[:4]}••••{plain[-4:]}"


def secret_view(enc_value: str | None) -> dict:
    plain = decrypt(enc_value)
    return {"set": bool(plain), "masked": mask(plain)}
