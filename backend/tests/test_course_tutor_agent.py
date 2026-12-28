from app.agents.course_tutor_agent import build_course_learning_guidance


def test_course_tutor_does_not_treat_registration_as_completion(monkeypatch):
    monkeypatch.setattr(
        "app.agents.course_tutor_agent.build_student_academic_record",
        lambda _db, _student: {
            "registered_courses": [{
                "course_code": "IOT101",
                "course_name": "Introduction to IoT",
                "semester": "1",
                "academic_year": "2026-27",
                "registration_status": "REGISTERED",
                "marks": [],
            }]
        },
    )
    result = build_course_learning_guidance(None, object(), "Introduction to IoT")
    assert result["topic"] == "course_specific"
    assert result["courses"][0]["assessment_records"] == 0
    assert "cannot judge your performance" in result["answer"]
    assert result["grounded"] is True


def test_course_tutor_reports_missing_registration_data(monkeypatch):
    monkeypatch.setattr(
        "app.agents.course_tutor_agent.build_student_academic_record",
        lambda _db, _student: {"registered_courses": []},
    )
    result = build_course_learning_guidance(None, object(), "Help me study")
    assert result["courses"] == []
    assert "cannot see any registered course records" in result["answer"].lower()
