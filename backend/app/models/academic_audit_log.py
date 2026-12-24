from datetime import datetime
from sqlalchemy import Column,Integer,String,DateTime,Text,ForeignKey
from app.database import Base

class AcademicAuditLog(Base):
    __tablename__="academic_audit_logs"
    id=Column(Integer,primary_key=True,index=True)
    actor_user_id=Column(Integer,ForeignKey("users.id"),nullable=False,index=True)
    action=Column(String,nullable=False,index=True)
    entity_type=Column(String,nullable=False)
    entity_id=Column(Integer,nullable=False,index=True)
    reason=Column(Text,nullable=False)
    before_json=Column(Text,nullable=True)
    after_json=Column(Text,nullable=True)
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
