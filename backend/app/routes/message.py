
from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile
from fastapi.responses import FileResponse
from pathlib import Path
from uuid import uuid4
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_

from app.database import SessionLocal
from app.models.user import User
from app.models.message import Message
from app.models.parent import Parent
from app.models.student import Student
from app.models.counsellor import Counsellor
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.image_message import ImageMessage
from app.utils.auth_utils import get_current_user

def clean_message_text(message: str) -> str:
    """Normalize user message text and reject whitespace-only messages."""
    message_text = message.strip()
    if not message_text:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    return message_text


router = APIRouter(
    prefix="/messages",
    tags=["Messages"]
)


class MessageRequest(BaseModel):
    receiver_user_id: str
    message: str = Field(min_length=1, max_length=5000)


def get_user(db, user_id: str):
    return db.query(User).filter(
        User.user_id == user_id
    ).first()


def normalize_department(department: str) -> str:
    value = department.strip().lower()
    if value in ("iot", "internet of things"):
        return "iot"
    return value


def has_effective_role(db, user: User, role: str) -> bool:
    if user.role == role:
        return True
    if role != "counsellor":
        return False
    return (
        db.query(Counsellor)
        .filter(Counsellor.user_id == user.id)
        .first()
        is not None
    )


def can_communicate(db, user1: User, user2: User) -> bool:
    # Communication is only between a parent and a counsellor.
    user1_is_parent = has_effective_role(db, user1, "parent")
    user2_is_parent = has_effective_role(db, user2, "parent")
    user1_is_counsellor = has_effective_role(db, user1, "counsellor")
    user2_is_counsellor = has_effective_role(db, user2, "counsellor")
    if user1_is_parent and user2_is_counsellor:
        parent_user, counsellor_user = user1, user2
    elif user2_is_parent and user1_is_counsellor:
        parent_user, counsellor_user = user2, user1
    else:
        return False

    parent_profile = db.query(Parent).filter(
        Parent.user_id == parent_user.id
    ).first()

    counsellor_profile = db.query(Counsellor).filter(
        Counsellor.user_id == counsellor_user.id
    ).first()

    if not parent_profile or not counsellor_profile:
        return False

    student = db.query(Student).filter(
        Student.id == parent_profile.student_id
    ).first()

    if not student:
        return False

    if normalize_department(student.department) != normalize_department(counsellor_profile.department):
        return False

    # A parent can communicate only with the counsellor assigned to their child.
    assignment = db.query(StudentCounsellorAssignment).filter(
        StudentCounsellorAssignment.student_id == student.id,
        StudentCounsellorAssignment.counsellor_id == counsellor_profile.id
    ).first()
    return assignment is not None


def get_allowed_current_user(db, token_user):
    roles = token_user.get("roles", [token_user.get("role")])
    if not any(role in roles for role in ("parent", "counsellor")):
        raise HTTPException(
            status_code=403,
            detail="Only parents and counsellors can use messaging"
        )

    user = get_user(db, token_user["user_id"])

    if not user or user.role != token_user.get("role"):
        raise HTTPException(
            status_code=401,
            detail="User account not found or role mismatch"
        )

    if "parent" in roles and user.role == "parent":
        return user
    if "counsellor" in roles and has_effective_role(db, user, "counsellor"):
        return user

    raise HTTPException(
        status_code=403,
        detail="Only parents and counsellors can use messaging"
    )


@router.post("/send")
def send_message(
    data: MessageRequest,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        sender = get_allowed_current_user(db, current_user)
        receiver = get_user(db, data.receiver_user_id)

        if not receiver:
            raise HTTPException(
                status_code=404,
                detail="Receiver not found"
            )

        if not can_communicate(db, sender, receiver):
            raise HTTPException(
                status_code=403,
                detail="Messaging is allowed only between a parent "
                       "and a counsellor in the same department"
            )

        message_text = clean_message_text(data.message)

        new_message = Message(
            sender_id=sender.id,
            receiver_id=receiver.id,
            message=message_text,
            status="SENT"
        )

        db.add(new_message)
        db.commit()
        db.refresh(new_message)

        return {
            "message": "Message sent successfully",
            "message_id": new_message.id,
            "sender": sender.user_id,
            "receiver": receiver.user_id,
            "sent_at": new_message.sent_at
        }

    finally:
        db.close()


@router.get("/received")
def get_received_messages(
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        user = get_allowed_current_user(db, current_user)

        messages = db.query(Message).filter(
            Message.receiver_id == user.id
        ).order_by(
            Message.sent_at.desc()
        ).all()

        result = []

        for msg in messages:
            sender = db.query(User).filter(
                User.id == msg.sender_id
            ).first()

            result.append({
                "message_id": msg.id,
                "sender_user_id": sender.user_id if sender else None,
                "message": msg.message,
                "sent_at": msg.sent_at,
                "status": msg.status
            })

        return {
            "user_id": user.user_id,
            "total_messages": len(result),
            "messages": result
        }

    finally:
        db.close()


@router.get("/conversation/{other_user_id}")
def get_conversation(
    other_user_id: str,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        user = get_allowed_current_user(db, current_user)
        other_user = get_user(db, other_user_id)

        if not other_user:
            raise HTTPException(
                status_code=404,
                detail="Other user not found"
            )

        if not can_communicate(db, user, other_user):
            raise HTTPException(
                status_code=403,
                detail="You cannot access this conversation"
            )

        messages = db.query(Message).filter(
            or_(
                and_(
                    Message.sender_id == user.id,
                    Message.receiver_id == other_user.id
                ),
                and_(
                    Message.sender_id == other_user.id,
                    Message.receiver_id == user.id
                )
            )
        ).order_by(Message.sent_at.asc()).all()

        return {
            "current_user": user.user_id,
            "other_user": other_user.user_id,
            "total_messages": len(messages),
            "messages": [
                {
                    "message_id": msg.id,
                    "sender_user_id": (
                        user.user_id
                        if msg.sender_id == user.id
                        else other_user.user_id
                    ),
                    "receiver_user_id": (
                        user.user_id
                        if msg.receiver_id == user.id
                        else other_user.user_id
                    ),
                    "message": msg.message,
                    "sent_at": msg.sent_at,
                    "status": msg.status
                }
                for msg in messages
            ]
        }

    finally:
        db.close()

IMAGE_DIR = Path(__file__).resolve().parents[2] / "uploads" / "images"
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_SIGNATURES = {
    ".png": lambda data: data.startswith(bytes.fromhex("89504e470d0a1a0a")),
    ".jpg": lambda data: data.startswith(bytes.fromhex("ffd8ff")),
    ".jpeg": lambda data: data.startswith(bytes.fromhex("ffd8ff")),
    ".webp": lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}
IMAGE_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


@router.post("/send-image")
async def send_image_message(
    receiver_user_id: str = Form(...),
    student_registration_number: str = Form(...),
    caption: str = Form(default=""),
    image_file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    """Send an image to the parent account linked to a student."""
    db = SessionLocal()
    saved_path = None
    try:
        sender = get_user(db, current_user["user_id"])
        if not sender or sender.role != current_user["role"]:
            raise HTTPException(status_code=401, detail="User account not found or role mismatch")
        if sender.role not in {"hod", "counsellor"}:
            raise HTTPException(status_code=403, detail="Only HOD or counsellor can send image messages")
        receiver = get_user(db, receiver_user_id)
        if not receiver or receiver.role != "parent":
            raise HTTPException(status_code=404, detail="Parent receiver not found")

        parent = db.query(Parent).filter(Parent.user_id == receiver.id).first()
        student = db.query(Student).filter(
            Student.student_id == student_registration_number,
            Student.department.in_(["IoT", "Internet of Things"])
        ).first()
        if not parent or not student or parent.student_id != student.id:
            raise HTTPException(status_code=403, detail="Parent is not linked to this IoT student")

        if sender.role == "counsellor":
            counsellor = db.query(Counsellor).filter(Counsellor.user_id == sender.id).first()
            assignment = db.query(StudentCounsellorAssignment).filter(
                StudentCounsellorAssignment.student_id == student.id,
                StudentCounsellorAssignment.counsellor_id == counsellor.id if counsellor else -1
            ).first()
            if not assignment:
                raise HTTPException(status_code=403, detail="Student is not assigned to this counsellor")

        extension = Path(image_file.filename or "").suffix.lower()
        if extension not in IMAGE_SIGNATURES:
            raise HTTPException(status_code=400, detail="Only PNG, JPG, JPEG, and WEBP images are supported")
        data = await image_file.read(MAX_IMAGE_BYTES + 1)
        if not data:
            raise HTTPException(status_code=400, detail="Image file is empty")
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Image must be 5 MiB or smaller")
        if not IMAGE_SIGNATURES[extension](data):
            raise HTTPException(status_code=400, detail="File contents do not match a supported image format")

        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{uuid4().hex}{extension}"
        saved_path = IMAGE_DIR / filename
        saved_path.write_bytes(data)
        relative_path = (Path("uploads") / "images" / filename).as_posix()

        image_message = ImageMessage(
            sender_id=sender.id,
            receiver_id=receiver.id,
            student_id=student.id,
            image_path=relative_path,
            caption=caption.strip()[:1000] or None
        )
        db.add(image_message)
        db.commit()
        db.refresh(image_message)
        return {
            "message": "Image sent successfully",
            "image_message_id": image_message.id,
            "student_id": student.student_id,
            "sender_user_id": sender.user_id,
            "receiver_user_id": receiver.user_id,
            "caption": image_message.caption,
            "image_url": f"/messages/image/{image_message.id}"
        }
    except HTTPException:
        db.rollback()
        if saved_path and saved_path.exists():
            saved_path.unlink()
        raise
    except Exception:
        db.rollback()
        if saved_path and saved_path.exists():
            saved_path.unlink()
        raise HTTPException(status_code=500, detail="Could not send image message")
    finally:
        await image_file.close()
        db.close()


@router.get("/image/{image_message_id}")
def get_image_message(image_message_id: int, current_user=Depends(get_current_user)):
    db = SessionLocal()
    try:
        user = get_user(db, current_user["user_id"])
        if not user or user.role != current_user["role"]:
            raise HTTPException(status_code=401, detail="User account not found or role mismatch")
        if user.role not in {"hod", "counsellor", "parent"}:
            raise HTTPException(status_code=403, detail="Access denied")
        record = db.query(ImageMessage).filter(ImageMessage.id == image_message_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="Image message not found")
        if user.id not in (record.sender_id, record.receiver_id):
            raise HTTPException(status_code=403, detail="Access denied")
        image_root = IMAGE_DIR.resolve()
        image_path = (image_root / Path(record.image_path).name).resolve()
        if not image_path.is_relative_to(image_root):
            raise HTTPException(status_code=400, detail="Invalid image path")
        if not image_path.is_file():
            raise HTTPException(status_code=404, detail="Image file not found")
        media_type = IMAGE_MEDIA_TYPES.get(
            image_path.suffix.lower(),
            "application/octet-stream",
        )
        return FileResponse(path=image_path, media_type=media_type)
    finally:
        db.close()


@router.get("/images/received")
def list_image_messages(current_user=Depends(get_current_user)):
    db = SessionLocal()
    try:
        user = get_user(db, current_user["user_id"])
        if not user or user.role != current_user["role"]:
            raise HTTPException(status_code=401, detail="User account not found or role mismatch")
        if user.role not in {"hod", "counsellor", "parent"}:
            raise HTTPException(status_code=403, detail="Access denied")
        query = db.query(ImageMessage)
        if user.role == "parent":
            query = query.filter(ImageMessage.receiver_id == user.id)
        else:
            query = query.filter(ImageMessage.sender_id == user.id)
        records = query.order_by(ImageMessage.sent_at.desc()).limit(100).all()
        result = []
        for record in records:
            if user.id not in (record.sender_id, record.receiver_id):
                continue
            student = db.query(Student).filter(Student.id == record.student_id).first()
            result.append({
                "image_message_id": record.id,
                "student_id": student.student_id if student else None,
                "caption": record.caption,
                "sent_at": record.sent_at.isoformat() if record.sent_at else None,
                "image_url": "/messages/image/" + str(record.id)
            })
        return {"total_messages": len(result), "messages": result}
    finally:
        db.close()
