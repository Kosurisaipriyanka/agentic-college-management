from datetime import datetime
from sqlalchemy import Column,Integer,String,DateTime,Text,ForeignKey
from app.database import Base

class AcademicImportBatch(Base):
    __tablename__="academic_import_batches"
    id=Column(Integer,primary_key=True,index=True)
    import_type=Column(String,nullable=False,index=True)
    source_filename=Column(String,nullable=False)
    source_sha256=Column(String,nullable=False,index=True)
    uploaded_by=Column(Integer,ForeignKey("users.id"),nullable=False)
    status=Column(String,nullable=False,default="PREVIEWED",index=True)
    total_rows=Column(Integer,nullable=False,default=0)
    valid_rows=Column(Integer,nullable=False,default=0)
    invalid_rows=Column(Integer,nullable=False,default=0)
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
    approved_at=Column(DateTime,nullable=True)
    approved_by=Column(Integer,ForeignKey("users.id"),nullable=True)

class AcademicImportRow(Base):
    __tablename__="academic_import_rows"
    id=Column(Integer,primary_key=True,index=True)
    batch_id=Column(Integer,ForeignKey("academic_import_batches.id"),nullable=False,index=True)
    source_sheet=Column(String,nullable=True)
    source_row=Column(Integer,nullable=False)
    normalized_data=Column(Text,nullable=False)
    validation_errors=Column(Text,nullable=False,default="[]")
    status=Column(String,nullable=False,default="VALID")
