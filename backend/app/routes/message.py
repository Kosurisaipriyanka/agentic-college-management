
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_

from app.database import SessionLocal
from app.models.user import User
from app.models.message import Message
from app.models.parent import Parent
from app.models.student import Student
from app.models.counsellor import Counsellor
from app.utils.auth_utils import get_current_user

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

    student = db.query(Student).filter(
        Student.id == parent_profile.student_id
    ).first()

    if not student:
        return False

    return (
        normalize_department(student.department)
        == normalize_department(counsellor_profile.department)
    )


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


@router.get("/contacts")
def get_message_contacts(
    current_user=Depends(get_current_user)
):
    """List only parent/counsellor contacts allowed to communicate."""
    db = SessionLocal()
    try:
        user = get_allowed_current_user(db, current_user)
        contacts = []

        if user.role == "parent":
            parent = db.query(Parent).filter(
                Parent.user_id == user.id
            ).first()
            if not parent:
                raise HTTPException(
                    status_code=404,
                    detail="Parent profile not found"
                )
            student = db.query(Student).filter(
                Student.id == parent.student_id
            ).first()
            if not student:
                raise HTTPException(
                    status_code=404,
                    detail="Linked student not found"
                )
            counsellors = (
                db.query(Counsellor, User)
                .join(User, Counsellor.user_id == User.id)
                .all()
            )
            for profile, contact_user in counsellors:
                if normalize_department(profile.department) == normalize_department(student.department):
                    contacts.append({
                        "user_id": contact_user.user_id,
                        "name": contact_user.name,
                        "role": "counsellor",
                        "student_id": student.student_id
                    })
        else:
            profile = db.query(Counsellor).filter(
                Counsellor.user_id == user.id
            ).first()
            if not profile:
                raise HTTPException(
                    status_code=404,
                    detail="Counsellor profile not found"
                )
            parents = (
                db.query(Parent, User, Student)
                .join(User, Parent.user_id == User.id)
                .join(Student, Parent.student_id == Student.id)
                .all()
            )
            for parent_profile, contact_user, student in parents:
                if normalize_department(profile.department) == normalize_department(student.department):
                    contacts.append({
                        "user_id": contact_user.user_id,
                        "name": contact_user.name,
                        "role": "parent",
                        "student_id": student.student_id,
                        "student_name": (
                            db.query(User.name)
                            .filter(User.id == student.user_id)
                            .scalar()
                        ) or "Unknown"
                    })

        contacts.sort(key=lambda item: (item.get("name") or "").lower())
        return {"contacts": contacts, "total_contacts": len(contacts)}
    finally:
        db.close()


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

        message_text = data.message.strip()
        if not message_text:
            raise HTTPException(
                status_code=400,
                detail="Message cannot be empty"
            )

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
