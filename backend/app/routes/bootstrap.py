import hmac
import os

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from passlib.context import CryptContext
from pydantic import BaseModel, Field, field_validator

from app.database import SessionLocal
from app.models.department import Department
from app.models.hod import HOD
from app.models.user import User
from app.utils.auth_utils import validate_bcrypt_password

load_dotenv()

router = APIRouter(prefix="/setup", tags=["Initial Setup"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class HODBootstrapRequest(BaseModel):
    bootstrap_token: str = Field(min_length=20, max_length=256)
    user_id: str = Field(min_length=3, max_length=100)
    name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        return validate_bcrypt_password(value)


@router.post("/create-first-hod")
def create_first_hod(data: HODBootstrapRequest):
    """Create the first HOD account once, protected by a temporary Render secret."""
    expected_token = os.getenv("HOD_BOOTSTRAP_TOKEN", "")
    if not expected_token or not hmac.compare_digest(
        data.bootstrap_token, expected_token
    ):
        raise HTTPException(status_code=403, detail="Setup token is invalid or disabled")

    db = SessionLocal()
    try:
        if db.query(User).filter(User.role == "hod").first():
            raise HTTPException(status_code=409, detail="An HOD account already exists")

        user_id = data.user_id.strip()
        if db.query(User).filter(User.user_id == user_id).first():
            raise HTTPException(status_code=409, detail="This user ID is already in use")

        department = (
            db.query(Department)
            .filter(Department.code == "IoT")
            .first()
        )
        if not department:
            department = (
                db.query(Department)
                .filter(Department.name == "Internet of Things")
                .first()
            )
        if not department:
            department = Department(name="Internet of Things", code="IoT")
            db.add(department)
            db.flush()

        user = User(
            user_id=user_id,
            name=data.name.strip(),
            password_hash=pwd_context.hash(data.password),
            role="hod",
            must_change_password=False,
        )
        db.add(user)
        db.flush()

        db.add(HOD(user_id=user.id, department_id=department.id))
        db.commit()

        return {
            "message": "First HOD account created successfully. Remove HOD_BOOTSTRAP_TOKEN from Render and redeploy.",
            "user_id": user.user_id,
            "role": "hod",
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to create HOD account")
    finally:
        db.close()
