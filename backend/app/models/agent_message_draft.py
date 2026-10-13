from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from app.database import Base


class AgentMessageDraft(Base):
    __tablename__ = "agent_message_drafts"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    draft_text = Column(Text, nullable=False)
    verified_summary = Column(Text, nullable=False)
    status = Column(String, default="PENDING", nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)
    review_note = Column(String(1000), nullable=True)
    sent_message_id = Column(Integer, ForeignKey("messages.id"), nullable=True)
