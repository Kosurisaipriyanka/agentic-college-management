"""Deterministic, auditable academic-category transition rules."""
from app.models.academic_profile import AcademicProfile
from app.models.academic_category_history import AcademicCategoryHistory
from app.models.backlog_history import BacklogHistory
from app.models.detention_history import DetentionHistory
from app.models.credit_progress import CreditProgress


def apply_permanent_honors_conversion(
    db, student_id: int, event_type: str, event_id: int, changed_by: int | None = None
) -> bool:
    """Convert verified Honors students to Regular exactly once.

    Only a verified backlog/detention event can trigger conversion. The source
    event is retained, and no reverse transition is implemented.
    """
    event_type = event_type.upper()
    if event_type == "BACKLOG":
        event = db.query(BacklogHistory).filter(
            BacklogHistory.id == event_id,
            BacklogHistory.student_id == student_id,
            BacklogHistory.is_verified.is_(True),
        ).first()
    elif event_type == "DETENTION":
        event = db.query(DetentionHistory).filter(
            DetentionHistory.id == event_id,
            DetentionHistory.student_id == student_id,
            DetentionHistory.is_verified.is_(True),
        ).first()
    else:
        raise ValueError("event_type must be BACKLOG or DETENTION")

    if event is None:
        return False

    profile = db.query(AcademicProfile).filter(
        AcademicProfile.student_id == student_id
    ).first()
    if profile is None:
        return False

    original = (profile.original_admission_category or "").upper()
    current = (profile.current_academic_category or "").upper()
    if original != "HONORS" or current != "HONORS":
        return False

    existing = db.query(AcademicCategoryHistory).filter(
        AcademicCategoryHistory.student_id == student_id,
        AcademicCategoryHistory.triggering_event_type == event_type,
        AcademicCategoryHistory.triggering_event_id == event_id,
    ).first()
    if existing:
        return False

    history = AcademicCategoryHistory(
        student_id=student_id,
        previous_category="HONORS",
        new_category="REGULAR",
        reason="Permanent conversion due to verified " + event_type.lower() + " history",
        triggering_event_type=event_type,
        triggering_event_id=event_id,
        changed_by=changed_by,
    )
    db.add(history)
    profile.current_academic_category = "REGULAR"

    credit_record = db.query(CreditProgress).filter(
        CreditProgress.student_id == student_id
    ).first()
    if credit_record:
        credit_record.program_type = "REGULAR"
    return True
