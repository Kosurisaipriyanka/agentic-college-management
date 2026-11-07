from datetime import datetime, timedelta, timezone
import os

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from jose import jwt
from passlib.context import CryptContext
from pydantic import BaseModel, Field, field_validator

from app.database import SessionLocal
from app.models.counsellor import Counsellor
from app.models.user import User
from app.utils.auth_utils import (
    get_authenticated_user,
    get_current_user,
    password_token_version,
    validate_bcrypt_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

load_dotenv()
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from .env")

ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class LoginRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value):
        return validate_bcrypt_password(value)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("current_password", "new_password")
    @classmethod
    def passwords_fit_bcrypt(cls, value):
        return validate_bcrypt_password(value)


def verify_and_upgrade_password(user: User, password: str, db) -> bool:
    """Verify bcrypt passwords; legacy plaintext passwords must be reset."""
    stored = user.password_hash or ""
    if not stored.startswith("$2"):
        return False
    try:
        return pwd_context.verify(password, stored)
    except (ValueError, TypeError):
        return False


def create_access_token(user: User, db):
    roles = [user.role]
    counsellor_profile = (
        db.query(Counsellor)
        .filter(Counsellor.user_id == user.id)
        .first()
    )
    if counsellor_profile and "counsellor" not in roles:
        roles.append("counsellor")

    token = jwt.encode(
        {
            "user_id": user.user_id,
            "role": user.role,
            "roles": roles,
            "pwdv": password_token_version(user.password_hash),
            "exp": datetime.now(timezone.utc) + timedelta(hours=2),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    return token, roles


@router.post("/login")
def login(data: LoginRequest):
    db = SessionLocal()
    try:
        user = (
            db.query(User)
            .filter(User.user_id == data.user_id.strip())
            .first()
        )
        if not user:
            raise HTTPException(status_code=401, detail="Invalid user ID or password")

        stored_password = user.password_hash or ""
        if not stored_password.startswith("$2"):
            raise HTTPException(
                status_code=401,
                detail=(
                    "This account needs a password reset. "
                    "Contact the college administrator."
                ),
            )

        if not verify_and_upgrade_password(user, data.password, db):
            raise HTTPException(status_code=401, detail="Invalid user ID or password")

        token, roles = create_access_token(user, db)
        return {
            "message": "Login successful",
            "access_token": token,
            "token_type": "bearer",
            "role": user.role,
            "roles": roles,
            "must_change_password": bool(user.must_change_password),
        }
    finally:
        db.close()


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    current_user=Depends(get_authenticated_user),
):
    """Allow authenticated users to change their password."""
    if data.current_password == data.new_password:
        raise HTTPException(
            status_code=400,
            detail="New password must be different from the current password",
        )

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == current_user["user_id"]).first()
        if not user:
            raise HTTPException(status_code=401, detail="Account no longer exists")

        if not verify_and_upgrade_password(user, data.current_password, db):
            raise HTTPException(status_code=400, detail="Current password is incorrect")

        user.password_hash = pwd_context.hash(data.new_password)
        user.must_change_password = False
        token, roles = create_access_token(user, db)
        db.commit()
        return {
            "message": "Password changed successfully",
            "access_token": token,
            "token_type": "bearer",
            "role": user.role,
            "roles": roles,
            "must_change_password": False,
        }
    finally:
        db.close()


@router.get("/me")
def get_my_profile(current_user=Depends(get_current_user)):
    return {"message": "Authenticated successfully", "user": current_user}


@router.get("/student-only")
def student_only(current_user=Depends(get_current_user)):
    if current_user["role"] != "student":
        raise HTTPException(status_code=403, detail="Access denied")
    return {"message": "Student access granted", "user": current_user}
