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


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("user_id")
        role = payload.get("role")

        if not user_id or not role:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

        # Resolve permissions from the current database state, not only the JWT.
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.user_id == user_id).first()
            if not user:
                raise HTTPException(status_code=401, detail="Account no longer exists")

            roles = [user.role]
            counsellor_profile = db.query(Counsellor).filter(
                Counsellor.user_id == user.id
            ).first()
            if counsellor_profile and "counsellor" not in roles:
                roles.append("counsellor")

            return {
                "user_id": user.user_id,
                "role": user.role,
                "roles": roles,
            }
        finally:
            db.close()

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )


def require_role(required_role: str):
    def role_checker(
        current_user=Depends(get_current_user)
    ):
        roles = current_user.get("roles", [current_user.get("role")])
        if required_role not in roles:
            raise HTTPException(
                status_code=403,
                detail="Access denied"
            )

        return current_user

    return role_checker
