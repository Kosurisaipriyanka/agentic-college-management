from app.services.academic_import_service import SRC_REQUIRED, SRC_ALIASES

def test_src_import_requires_real_university_export_columns():
    assert SRC_REQUIRED == {"university_id", "coursecode", "ltps", "academicyear", "semester"}

def test_src_column_mapping_does_not_turn_group_into_degree_category():
    assert SRC_ALIASES["group"] == "source_group"
    assert "degree_category" not in SRC_ALIASES.values()

def test_src_mapping_preserves_course_and_student_source_metadata():
    expected = {"profileid", "name", "bucket", "course_nature", "study_year", "section", "registerdate", "course_ref_id", "offered_to", "offered_by"}
    assert expected.issubset(SRC_ALIASES.keys())

def test_src_mapping_does_not_invent_credits():
    assert "applicable_credits" not in SRC_ALIASES.values()
