
import hashlib
import hmac
import os

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

from app.database import SessionLocal
from app.models.user import User
from app.models.counsellor import Counsellor

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from .env")

security = HTTPBearer()

MAX_BCRYPT_PASSWORD_BYTES = 72


def validate_bcrypt_password(password: str) -> str:
    if len(password.encode("utf-8")) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError("Password must not exceed 72 UTF-8 bytes for bcrypt")
    return password


def password_token_version(password_hash: str) -> str:
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        (password_hash or "").encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Validate JWT and resolve the account's current roles."""
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        user_id = payload.get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == user_id).first()
        if not user:
            raise HTTPException(status_code=401, detail="Account no longer exists")

        token_version = payload.get("pwdv")
        if not isinstance(token_version, str) or not hmac.compare_digest(
            token_version,
            password_token_version(user.password_hash),
        ):
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        roles = [user.role]
        profile = db.query(Counsellor).filter(
            Counsellor.user_id == user.id
        ).first()

        if profile and "counsellor" not in roles:
            roles.append("counsellor")

        return {
            "user_id": user.user_id,
            "role": user.role,
            "roles": roles,
            "must_change_password": bool(user.must_change_password),
        }
    finally:
        db.close()


def get_current_user(
    current_user=Depends(get_authenticated_user)
):
    """Require a password change before normal protected operations."""
    if current_user["must_change_password"]:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PASSWORD_CHANGE_REQUIRED",
                "message": "Change your default password before using the application.",
            },
        )
    return current_user


def require_role(required_role: str):
    def role_checker(current_user=Depends(get_current_user)):
        roles = current_user.get("roles", [current_user.get("role")])
        if required_role not in roles:
            raise HTTPException(status_code=403, detail="Access denied")
        return current_user

    return role_checker
