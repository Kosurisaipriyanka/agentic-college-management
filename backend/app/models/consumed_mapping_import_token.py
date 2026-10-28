from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String

from app.database import Base


class ConsumedMappingImportToken(Base):
    __tablename__ = "consumed_mapping_import_tokens"

    token_id = Column(String(64), primary_key=True)
    hod_user_id = Column(String(100), nullable=False, index=True)
    plan_hash = Column(String(64), nullable=False)
    consumed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
