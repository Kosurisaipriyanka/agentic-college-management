"""Course tutor that guides students using their own registered-course records.

It does not invent syllabus content, grading rules, marks, or prerequisites.
"""
from app.services.academic_records_service import build_student_academic_record


def build_course_learning_guidance(db, student, question: str) -> dict:
    normalized = " ".join((question or "").lower().split())
    record = build_student_academic_record(db, student)
    courses = record.get("registered_courses", [])

    if not courses:
        return {
            "agent": "course_tutor",
            "topic": "course_guidance",
            "answer": "I cannot see any registered course records yet. Ask your department to check whether your course registrations have been imported.",
            "grounded": True,
            "source": "registered_course_records",
            "courses": [],
        }

    matching = [
        course for course in courses
        if normalized and (
            normalized in (course.get("course_code") or "").lower()
            or normalized in (course.get("course_name") or "").lower()
            or (course.get("course_code") or "").lower() in normalized
        )
    ]

    if matching:
        selected = matching
        topic = "course_specific"
    else:
        selected = courses
        topic = "registered_courses"

    summaries = []
    for course in selected:
        marks = course.get("marks") or []
        recorded = [
            item for item in marks
            if item.get("marks_obtained") is not None or item.get("grade") or item.get("result")
        ]
        summaries.append({
            "course_code": course.get("course_code"),
            "course_name": course.get("course_name"),
            "semester": course.get("semester"),
            "academic_year": course.get("academic_year"),
            "registration_status": course.get("registration_status"),
            "assessment_records": len(recorded),
            "assessments": recorded,
        })

    if matching:
        names = ", ".join(
            f"{item.get('course_name') or item.get('course_code')} ({item.get('course_code')})"
            for item in matching
        )
        answer = f"I found your registered record for: {names}. "
        if any(item["assessment_records"] for item in summaries):
            answer += "Your available assessment entries are listed below. Use them to identify topics to revise, and confirm the official syllabus and assessment weightage with your faculty."
        else:
            answer += "No assessment marks or grades are recorded for this course yet. I cannot judge your performance from registration alone. Check the official syllabus with your faculty and keep track of upcoming assessments."
    else:
        answer = (
            f"I found {len(courses)} registered course records, but could not confidently match your question to one course. "
            "Here are the registered courses I can see. Ask using the exact course name or course code for course-specific guidance."
        )

    return {
        "agent": "course_tutor",
        "topic": topic,
        "answer": answer,
        "grounded": True,
        "source": "registered_course_records_and_assessment_marks",
        "courses": summaries,
        "study_guidance": [
            "Use the official course syllabus as the source of truth for topics.",
            "Review assessment feedback and recorded marks where available.",
            "Ask the course faculty to clarify topics or marks that are missing or unclear.",
            "Do not treat a course registration as proof of course completion.",
        ],
    }
