
from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile
from fastapi.responses import FileResponse, Response
from pathlib import Path
from uuid import uuid4
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_

from app.database import SessionLocal
from app.models.user import User
from app.models.message import Message
from app.models.parent import Parent
from app.models.parent_student_link import ParentStudentLink
from app.models.student import Student
from app.models.counsellor import Counsellor
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.image_message import ImageMessage
from app.utils.auth_utils import get_current_user
from app.services.file_storage import store_file, read_file, delete_file, key_from_record_path, StorageError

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


def can_communicate(db, user1: User, user2: User) -> bool:
    # Communication is only between a parent and a counsellor.
    if {user1.role, user2.role} != {"parent", "counsellor"}:
        return False

    parent_user = (
        user1 if user1.role == "parent" else user2
    )
    counsellor_user = (
        user1 if user1.role == "counsellor" else user2
    )

    parent_profile = db.query(Parent).filter(
        Parent.user_id == parent_user.id
    ).first()

    counsellor_profile = db.query(Counsellor).filter(
        Counsellor.user_id == counsellor_user.id
    ).first()

    if not parent_profile or not counsellor_profile:
        return False

    linked_student_ids = {parent_profile.student_id}
    linked_student_ids.update(
        row.student_id for row in db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == parent_profile.id
        ).all()
    )
    students = db.query(Student).filter(Student.id.in_(linked_student_ids)).all()
    eligible_student_ids = [
        student.id for student in students
        if normalize_department(student.department) == normalize_department(counsellor_profile.department)
    ]
    if not eligible_student_ids:
        return False

    # Communication is allowed when this counsellor is assigned to at least one linked child.
    assignment = db.query(StudentCounsellorAssignment).filter(
        StudentCounsellorAssignment.student_id.in_(eligible_student_ids),
        StudentCounsellorAssignment.counsellor_id == counsellor_profile.id
    ).first()
    return assignment is not None


def get_allowed_current_user(db, token_user):
    if token_user["role"] not in ("parent", "counsellor"):
        raise HTTPException(
            status_code=403,
            detail="Only parents and counsellors can use messaging"
        )

    user = get_user(db, token_user["user_id"])

    if not user or user.role != token_user["role"]:
        raise HTTPException(
            status_code=401,
            detail="User account not found or role mismatch"
        )

    return user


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

MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
IMAGE_SIGNATURES = {
    ".png": lambda data: data.startswith(bytes.fromhex("89504e470d0a1a0a")),
    ".jpg": lambda data: data.startswith(bytes.fromhex("ffd8ff")),
    ".jpeg": lambda data: data.startswith(bytes.fromhex("ffd8ff")),
    ".webp": lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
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
    stored_key = None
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
        linked = db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == (parent.id if parent else -1),
            ParentStudentLink.student_id == (student.id if student else -1)
        ).first() if parent and student else None
        if not parent or not student or (parent.student_id != student.id and not linked):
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

        filename = f"{uuid4().hex}{extension}"
        stored_key = store_file(
            f"images/{filename}",
            data,
            IMAGE_MEDIA_TYPES[extension],
        )
        # Keep the existing DB path shape for compatibility with historical rows.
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
        if stored_key:
            try:
                delete_file(stored_key)
            except StorageError:
                pass
        raise
    except StorageError as exc:
        db.rollback()
        if stored_key:
            try:
                delete_file(stored_key)
            except StorageError:
                pass
        raise HTTPException(status_code=503, detail="Image storage is unavailable") from exc
    except Exception:
        db.rollback()
        if stored_key:
            try:
                delete_file(stored_key)
            except StorageError:
                pass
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
        try:
            image_data = read_file(key_from_record_path(record.image_path))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Image file not found") from exc
        except StorageError as exc:
            raise HTTPException(status_code=503, detail="Image storage is unavailable") from exc
        extension = Path(record.image_path).suffix.lower()
        media_type = IMAGE_MEDIA_TYPES.get(extension, "application/octet-stream")
        return Response(content=image_data, media_type=media_type)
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

