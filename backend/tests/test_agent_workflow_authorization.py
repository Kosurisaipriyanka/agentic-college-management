from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models.user import User
from app.models.student import Student
from app.models.parent import Parent
from app.models.parent_student_link import ParentStudentLink
from app.models.counsellor import Counsellor
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.routes.agent_workflow import authorized_student, require_staff_for_student


class FakeQuery:
    def __init__(self, value):
        self.value = value

    def filter(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.value


class FakeDB:
    def __init__(self, values):
        self.values = values

    def query(self, model):
        return FakeQuery(self.values.get(model))


def make_student():
    return SimpleNamespace(
        id=20, student_id="2300100020", user_id=200, department="IoT"
    )


def test_parent_can_access_linked_child_in_agent_workflow():
    student = make_student()
    parent_user = SimpleNamespace(id=300)
    parent = SimpleNamespace(id=30, user_id=300, student_id=10)
    link = SimpleNamespace(parent_id=30, student_id=student.id)
    db = FakeDB({
        Student: student,
        User: parent_user,
        Parent: parent,
        ParentStudentLink: link,
    })

    assert authorized_student(db, student.student_id, {"role": "parent", "user_id": "PARENT"}) is student


def test_parent_cannot_access_unlinked_child_in_agent_workflow():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=300),
        Parent: SimpleNamespace(id=30, user_id=300, student_id=10),
        ParentStudentLink: None,
    })

    with pytest.raises(HTTPException) as exc:
        authorized_student(db, student.student_id, {"role": "parent", "user_id": "PARENT"})
    assert exc.value.status_code == 403


def test_assigned_counsellor_can_access_student_in_agent_workflow():
    student = make_student()
    counsellor_user = SimpleNamespace(id=400)
    counsellor = SimpleNamespace(id=40, user_id=400)
    assignment = SimpleNamespace(student_id=student.id, counsellor_id=40)
    db = FakeDB({
        Student: student,
        User: counsellor_user,
        Counsellor: counsellor,
        StudentCounsellorAssignment: assignment,
    })

    assert authorized_student(db, student.student_id, {"role": "counsellor", "user_id": "COUNSELLOR"}) is student


def test_unassigned_counsellor_cannot_access_student_in_agent_workflow():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=400),
        Counsellor: SimpleNamespace(id=40, user_id=400),
        StudentCounsellorAssignment: None,
    })

    with pytest.raises(HTTPException) as exc:
        authorized_student(db, student.student_id, {"role": "counsellor", "user_id": "COUNSELLOR"})
    assert exc.value.status_code == 403



def test_parent_cannot_review_agent_message_drafts():
    student = make_student()
    with pytest.raises(HTTPException) as exc:
        require_staff_for_student(
            FakeDB({Student: student}),
            student,
            {"role": "parent", "user_id": "PARENT"},
        )
    assert exc.value.status_code == 403


def test_assigned_counsellor_can_review_agent_message_drafts():
    student = make_student()
    reviewer = SimpleNamespace(id=400)
    counsellor = SimpleNamespace(id=40, user_id=400)
    assignment = SimpleNamespace(student_id=student.id, counsellor_id=40)
    db = FakeDB({
        Student: student,
        User: reviewer,
        Counsellor: counsellor,
        StudentCounsellorAssignment: assignment,
    })

    assert require_staff_for_student(
        db, student, {"role": "counsellor", "user_id": "COUNSELLOR"}
    ) is reviewer


def test_unassigned_counsellor_cannot_review_agent_message_drafts():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=400),
        Counsellor: SimpleNamespace(id=40, user_id=400),
        StudentCounsellorAssignment: None,
    })

    with pytest.raises(HTTPException) as exc:
        require_staff_for_student(
            db, student, {"role": "counsellor", "user_id": "COUNSELLOR"}
        )
    assert exc.value.status_code == 403



def test_student_can_access_only_own_agent_record():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=student.user_id),
    })
    assert authorized_student(
        db, student.student_id, {"role": "student", "user_id": "STUDENT"}
    ) is student


def test_student_cannot_access_another_students_agent_record():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=999),
    })
    with pytest.raises(HTTPException) as exc:
        authorized_student(
            db, student.student_id, {"role": "student", "user_id": "OTHER"}
        )
    assert exc.value.status_code == 403


def test_hod_can_access_iot_agent_record():
    student = make_student()
    assert authorized_student(
        FakeDB({Student: student}),
        student.student_id,
        {"role": "hod", "user_id": "HOD"},
    ) is student


def test_hod_cannot_access_other_department_agent_record():
    student = make_student()
    student.department = "CSE"
    with pytest.raises(HTTPException) as exc:
        authorized_student(
            FakeDB({Student: student}),
            student.student_id,
            {"role": "hod", "user_id": "HOD"},
        )
    assert exc.value.status_code == 403



def test_hod_only_agent_report_guard_rejects_non_hod_roles():
    from app.routes.agent_workflow import require_hod_actor

    for role in ("student", "parent", "counsellor"):
        with pytest.raises(HTTPException) as exc:
            require_hod_actor({"role": role, "user_id": "USER"})
        assert exc.value.status_code == 403


def test_hod_only_agent_report_guard_accepts_hod():
    from app.routes.agent_workflow import require_hod_actor

    actor = {"role": "hod", "user_id": "HOD"}
    assert require_hod_actor(actor) is actor


def test_hod_cannot_access_student_with_missing_department():
    student = make_student()
    student.department = None
    with pytest.raises(HTTPException) as exc:
        authorized_student(
            FakeDB({Student: student}),
            student.student_id,
            {"role": "hod", "user_id": "HOD"},
        )
    assert exc.value.status_code == 403


def test_secondary_counsellor_role_can_access_assigned_student_agent_record():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=400),
        Counsellor: SimpleNamespace(id=40, user_id=400),
        StudentCounsellorAssignment: SimpleNamespace(student_id=student.id, counsellor_id=40),
    })
    actor = {"role": "parent", "roles": ["parent", "counsellor"], "user_id": "DUAL"}
    assert authorized_student(db, student.student_id, actor) is student


def test_secondary_counsellor_role_can_review_assigned_student_draft():
    student = make_student()
    reviewer = SimpleNamespace(id=400)
    db = FakeDB({
        Student: student,
        User: reviewer,
        Counsellor: SimpleNamespace(id=40, user_id=400),
        StudentCounsellorAssignment: SimpleNamespace(student_id=student.id, counsellor_id=40),
    })
    actor = {"role": "parent", "roles": ["parent", "counsellor"], "user_id": "DUAL"}
    assert require_staff_for_student(db, student, actor) is reviewer


def test_secondary_counsellor_role_does_not_grant_access_without_assignment():
    student = make_student()
    db = FakeDB({
        Student: student,
        User: SimpleNamespace(id=400),
        Counsellor: SimpleNamespace(id=40, user_id=400),
        StudentCounsellorAssignment: None,
    })
    actor = {"role": "parent", "roles": ["parent", "counsellor"], "user_id": "DUAL"}
    with pytest.raises(HTTPException) as exc:
        authorized_student(db, student.student_id, actor)
    assert exc.value.status_code == 403


def test_secondary_hod_role_can_access_iot_agent_record_and_reports():
    from app.routes.agent_workflow import require_hod_actor
    student = make_student()
    actor = {"role": "parent", "roles": ["parent", "hod"], "user_id": "DUAL-HOD"}
    assert authorized_student(FakeDB({Student: student}), student.student_id, actor) is student
    assert require_hod_actor(actor) is actor


def test_secondary_hod_role_still_cannot_access_other_department():
    student = make_student()
    student.department = "CSE"
    actor = {"role": "parent", "roles": ["parent", "hod"], "user_id": "DUAL-HOD"}
    with pytest.raises(HTTPException) as exc:
        authorized_student(FakeDB({Student: student}), student.student_id, actor)
    assert exc.value.status_code == 403
