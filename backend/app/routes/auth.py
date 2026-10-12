
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from jose import jwt
from datetime import datetime, timedelta, timezone
from passlib.context import CryptContext

from app.database import SessionLocal
from app.models.user import User
from app.utils.auth_utils import get_current_user, require_role
import os
from dotenv import load_dotenv

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from .env")
ALGORITHM = "HS256"

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


class LoginRequest(BaseModel):
    user_id: str
    password: str


@router.post("/login")
def login(data: LoginRequest):
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.user_id == data.user_id
        ).first()

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Invalid user ID or password"
            )

        stored_password = user.password_hash or ""

        # Support existing plaintext accounts temporarily.
        # New or migrated accounts should store bcrypt hashes.
        if stored_password.startswith("$2"):
            password_valid = pwd_context.verify(
                data.password,
                stored_password
            )
        else:
            password_valid = stored_password == data.password

            # Upgrade a valid plaintext password to a hash.
            if password_valid:
                user.password_hash = pwd_context.hash(
                    data.password
                )
                db.commit()

        if not password_valid:
            raise HTTPException(
                status_code=401,
                detail="Invalid user ID or password"
            )

        token_data = {
            "user_id": user.user_id,
            "role": user.role,
            "exp": datetime.now(timezone.utc) + timedelta(hours=2)
        }

        token = jwt.encode(
            token_data,
            SECRET_KEY,
            algorithm=ALGORITHM
        )

        return {
            "message": "Login successful",
            "access_token": token,
            "token_type": "bearer",
            "role": user.role
        }

    finally:
        db.close()


@router.get("/me")
def get_my_profile(
    current_user=Depends(get_current_user)
):
    return {
        "message": "Authenticated successfully",
        "user": current_user
    }


@router.get("/student-only")
def student_only(
    current_user=Depends(require_role("student"))
):
    return {
        "message": "Student access granted",
        "user": current_user
    }
