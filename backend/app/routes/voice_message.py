
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter, Depends, File, Form, HTTPException, UploadFile
)
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.user import User
from app.models.parent import Parent
from app.models.student import Student
from app.models.counsellor import Counsellor
from app.models.voice_message import VoiceMessage
from app.utils.auth_utils import get_current_user
from fastapi.responses import FileResponse
import mimetypes
from pydantic import BaseModel, Field
from app.models.message import Message

router = APIRouter(
    prefix="/voice-messages",
    tags=["Voice Messages"]
)

UPLOAD_DIR = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "voice_messages"
)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".webm"}


def get_user(db: Session, user_id: str):
    return db.query(User).filter(User.user_id == user_id).first()


def normalize_department(department):
    if not department:
        return ""
    value = department.strip().lower()
    if value in ("iot", "internet of things"):
        return "iot"
    return value


def can_communicate(db: Session, user1: User, user2: User):
    if {user1.role, user2.role} != {"parent", "counsellor"}:
        return False

    parent_user = user1 if user1.role == "parent" else user2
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


@router.post("/upload")
async def upload_voice_message(
    receiver_user_id: str = Form(...),
    audio_file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    db = SessionLocal()
    saved_path = None

    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(
                status_code=403,
                detail="Only parents and counsellors can send voice messages"
            )

        sender = get_user(db, current_user["user_id"])

        if not sender or sender.role != current_user["role"]:
            raise HTTPException(
                status_code=401,
                detail="User account not found or role mismatch"
            )

        receiver = get_user(db, receiver_user_id)

        if not receiver:
            raise HTTPException(
                status_code=404,
                detail="Receiver not found"
            )

        if not can_communicate(db, sender, receiver):
            raise HTTPException(
                status_code=403,
                detail="Voice messages are allowed only between a parent and a counsellor in the same department"
            )

        extension = Path(audio_file.filename or "").suffix.lower()

        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported audio format"
            )

        audio_data = await audio_file.read(MAX_FILE_SIZE + 1)

        if not audio_data:
            raise HTTPException(
                status_code=400,
                detail="The uploaded audio file is empty"
            )

        if len(audio_data) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Audio file must be 10 MB or smaller"
            )

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        filename = f"{uuid4().hex}{extension}"
        file_path = UPLOAD_DIR / filename

        with open(file_path, "wb") as audio:
            audio.write(audio_data)

        saved_path = file_path

        relative_path = (
            Path("uploads") / "voice_messages" / filename
        ).as_posix()

        voice_message = VoiceMessage(
            sender_id=sender.id,
            receiver_id=receiver.id,
            audio_path=relative_path,
            transcript=None,
            status="SENT"
        )

        db.add(voice_message)
        db.commit()
        db.refresh(voice_message)

        return {
            "message": "Voice message uploaded successfully",
            "voice_message_id": voice_message.id,
            "sender": sender.user_id,
            "receiver": receiver.user_id,
            "audio_path": voice_message.audio_path,
            "transcript": voice_message.transcript,
            "status": voice_message.status
        }

    except Exception:
        db.rollback()

        if saved_path and saved_path.exists():
            saved_path.unlink()

        raise

    finally:
        await audio_file.close()
        db.close()


@router.get("/received")
def get_received_voice_messages(
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(
                status_code=403,
                detail="Only parents and counsellors can view voice messages"
            )

        user = get_user(db, current_user["user_id"])

        if not user or user.role != current_user["role"]:
            raise HTTPException(
                status_code=401,
                detail="User account not found or role mismatch"
            )

        messages = (
            db.query(VoiceMessage)
            .filter(VoiceMessage.receiver_id == user.id)
            .order_by(VoiceMessage.sent_at.desc())
            .all()
        )

        result = []

        for msg in messages:
            sender = db.query(User).filter(
                User.id == msg.sender_id
            ).first()

            if not sender:
                continue

            if not can_communicate(db, user, sender):
                continue

            result.append({
                "voice_message_id": msg.id,
                "sender_user_id": sender.user_id,
                "audio_url": (
                    f"/voice-messages/{msg.id}/audio"
                ),
                "transcript": msg.transcript,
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



@router.get("/sent")
def get_sent_voice_messages(current_user=Depends(get_current_user)):
    db = SessionLocal()
    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(status_code=403, detail="Only parents and counsellors can view voice messages")
        user = get_user(db, current_user["user_id"])
        if not user or user.role != current_user["role"]:
            raise HTTPException(status_code=401, detail="User account not found or role mismatch")
        messages = db.query(VoiceMessage).filter(
            VoiceMessage.sender_id == user.id
        ).order_by(VoiceMessage.sent_at.desc()).all()
        result = []
        for msg in messages:
            receiver = db.query(User).filter(User.id == msg.receiver_id).first()
            if not receiver or not can_communicate(db, user, receiver):
                continue
            result.append({
                "voice_message_id": msg.id,
                "receiver_user_id": receiver.user_id,
                "sender_user_id": user.user_id,
                "audio_url": f"/voice-messages/{msg.id}/audio",
                "transcript": msg.transcript,
                "sent_at": msg.sent_at,
                "status": msg.status
            })
        return {"user_id": user.user_id, "total_messages": len(result), "messages": result}
    finally:
        db.close()


@router.get("/{voice_message_id}/audio")
def play_voice_message(
    voice_message_id: int,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(
                status_code=403,
                detail="Access denied"
            )

        user = get_user(db, current_user["user_id"])

        if not user or user.role != current_user["role"]:
            raise HTTPException(
                status_code=401,
                detail="User account not found or role mismatch"
            )

        msg = db.query(VoiceMessage).filter(
            VoiceMessage.id == voice_message_id
        ).first()

        if not msg:
            raise HTTPException(
                status_code=404,
                detail="Voice message not found"
            )

        # Only the sender or receiver can access this recording.
        if user.id not in (msg.sender_id, msg.receiver_id):
            raise HTTPException(
                status_code=403,
                detail="You cannot access this recording"
            )

        other_user_id = (
            msg.receiver_id
            if user.id == msg.sender_id
            else msg.sender_id
        )

        other_user = db.query(User).filter(
            User.id == other_user_id
        ).first()

        if not other_user or not can_communicate(db, user, other_user):
            raise HTTPException(
                status_code=403,
                detail="You cannot access this recording"
            )

        upload_root = UPLOAD_DIR.resolve()
        file_path = (
            upload_root / Path(msg.audio_path).name
        ).resolve()

        # Prevent access outside the voice-message storage folder.
        if not file_path.is_relative_to(upload_root):
            raise HTTPException(
                status_code=400,
                detail="Invalid audio path"
            )

        if not file_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Audio file not found on server"
            )

        media_type = (
            mimetypes.guess_type(file_path.name)[0]
            or "application/octet-stream"
        )

        return FileResponse(
            path=file_path,
            media_type=media_type,
            filename=file_path.name
        )

    finally:
        db.close()


@router.post("/{voice_message_id}/transcribe")
def transcribe_voice_message(
    voice_message_id: int,
    language: str = "auto",
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(
                status_code=403,
                detail="Only parents and counsellors can transcribe voice messages"
            )

        user = get_user(db, current_user["user_id"])

        if not user or user.role != current_user["role"]:
            raise HTTPException(
                status_code=401,
                detail="User account not found or role mismatch"
            )

        voice_msg = db.query(VoiceMessage).filter(
            VoiceMessage.id == voice_message_id
        ).first()

        if not voice_msg:
            raise HTTPException(
                status_code=404,
                detail="Voice message not found"
            )

        # Only the sender or receiver can transcribe this recording.
        if user.id not in (
            voice_msg.sender_id,
            voice_msg.receiver_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You cannot transcribe this recording"
            )

        other_user_id = (
            voice_msg.receiver_id
            if user.id == voice_msg.sender_id
            else voice_msg.sender_id
        )

        other_user = db.query(User).filter(
            User.id == other_user_id
        ).first()

        if not other_user or not can_communicate(
            db, user, other_user
        ):
            raise HTTPException(
                status_code=403,
                detail="You cannot access this recording"
            )

        if language not in ("auto", "en", "te"):
            raise HTTPException(
                status_code=400,
                detail="Language must be auto, en, or te"
            )

        upload_root = UPLOAD_DIR.resolve()
        file_path = (
            upload_root / Path(voice_msg.audio_path).name
        ).resolve()

        if not file_path.is_relative_to(upload_root):
            raise HTTPException(
                status_code=400,
                detail="Invalid audio path"
            )

        if not file_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Audio file not found on server"
            )

        # Import Whisper only when transcription is requested so API startup and
        # ordinary tests do not need to load the heavyweight ML dependency.
        from app.services.transcription import transcribe_audio

        transcript = transcribe_audio(
            str(file_path),
            language=language
        )

        voice_msg.transcript = transcript
        db.commit()

        return {
            "message": "Transcription completed",
            "voice_message_id": voice_msg.id,
            "language": language,
            "transcript": transcript
        }

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Transcription failed. Check the backend terminal for details."
        )

    finally:
        db.close()



class TranscriptReviewRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=5000)


@router.put("/{voice_message_id}/transcript")
def review_transcript(
    voice_message_id: int,
    data: TranscriptReviewRequest,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(
                status_code=403,
                detail="Only parents and counsellors can review transcripts"
            )

        user = get_user(db, current_user["user_id"])

        if not user or user.role != current_user["role"]:
            raise HTTPException(
                status_code=401,
                detail="User account not found or role mismatch"
            )

        voice_msg = db.query(VoiceMessage).filter(
            VoiceMessage.id == voice_message_id
        ).first()

        if not voice_msg:
            raise HTTPException(
                status_code=404,
                detail="Voice message not found"
            )

        if user.id not in (
            voice_msg.sender_id,
            voice_msg.receiver_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You cannot edit this transcript"
            )

        other_user_id = (
            voice_msg.receiver_id
            if user.id == voice_msg.sender_id
            else voice_msg.sender_id
        )

        other_user = db.query(User).filter(
            User.id == other_user_id
        ).first()

        if not other_user or not can_communicate(
            db, user, other_user
        ):
            raise HTTPException(
                status_code=403,
                detail="You cannot access this transcript"
            )

        voice_msg.transcript = data.transcript.strip()

        if not voice_msg.transcript:
            raise HTTPException(
                status_code=400,
                detail="Transcript cannot be empty"
            )

        db.commit()

        return {
            "message": "Transcript updated successfully",
            "voice_message_id": voice_msg.id,
            "transcript": voice_msg.transcript
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update transcript"
        )

    finally:
        db.close()


@router.post("/{voice_message_id}/send-transcript")
def send_transcript_as_message(
    voice_message_id: int,
    current_user=Depends(get_current_user)
):
    db = SessionLocal()

    try:
        if current_user["role"] not in ("parent", "counsellor"):
            raise HTTPException(
                status_code=403,
                detail="Only parents and counsellors can send transcripts"
            )

        user = get_user(db, current_user["user_id"])

        if not user or user.role != current_user["role"]:
            raise HTTPException(
                status_code=401,
                detail="User account not found or role mismatch"
            )

        voice_msg = db.query(VoiceMessage).filter(
            VoiceMessage.id == voice_message_id
        ).first()

        if not voice_msg:
            raise HTTPException(
                status_code=404,
                detail="Voice message not found"
            )

        # Only the original sender can send the transcript.
        if user.id != voice_msg.sender_id:
            raise HTTPException(
                status_code=403,
                detail="Only the voice-message sender can send its transcript"
            )

        receiver = db.query(User).filter(
            User.id == voice_msg.receiver_id
        ).first()

        if not receiver or not can_communicate(
            db, user, receiver
        ):
            raise HTTPException(
                status_code=403,
                detail="You cannot message this receiver"
            )

        if not voice_msg.transcript or not voice_msg.transcript.strip():
            raise HTTPException(
                status_code=400,
                detail="Please transcribe and review the message first"
            )

        new_message = Message(
            sender_id=user.id,
            receiver_id=receiver.id,
            message=voice_msg.transcript.strip(),
            status="SENT"
        )

        db.add(new_message)
        db.commit()
        db.refresh(new_message)

        return {
            "message": "Reviewed transcript sent successfully",
            "text_message_id": new_message.id,
            "sender": user.user_id,
            "receiver": receiver.user_id,
            "text": new_message.message
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not send transcript as a text message"
        )

    finally:
        db.close()
