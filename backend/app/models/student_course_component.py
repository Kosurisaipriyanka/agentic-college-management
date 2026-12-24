from sqlalchemy import Column,Integer,String,ForeignKey,Text
from app.database import Base

class StudentCourseComponent(Base):
    __tablename__='student_course_components'
    id=Column(Integer,primary_key=True,index=True)
    registration_id=Column(Integer,ForeignKey('student_course_registrations.id'),nullable=False,index=True)
    component=Column(String,nullable=False)
    source_file=Column(String,nullable=True)
    source_sheet=Column(String,nullable=True)
    source_row=Column(Integer,nullable=True)
    source_data=Column(Text,nullable=True)
