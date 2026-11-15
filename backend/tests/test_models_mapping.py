from sqlalchemy.orm import configure_mappers

from backend.app.core.database import Base
import backend.app.models as models


def physical_columns(table_name: str) -> set[str]:
    return {column.name for column in Base.metadata.tables[table_name].columns}


def test_all_schema_tables_are_registered():
    expected_tables = {
        "roles", "users", "user_roles", "user_sessions", "departments",
        "administrative_classes", "students", "lecturers", "subjects",
        "semesters", "classrooms", "class_sections", "enrollments",
        "schedules", "schedule_change_logs", "face_profiles",
        "attendance_sessions", "attendance_records", "recognition_attempts",
        "attendance_round_records", "attendance_adjustments", "attendance_review_requests",
        "face_challenges", "audit_logs", "email_otps", "department_subjects",
    }
    assert set(Base.metadata.tables) == expected_tables
    configure_mappers()


def test_named_primary_keys_and_composite_user_role_key():
    expected_primary_keys = {
        "roles": {"role_id"},
        "users": {"user_id"},
        "departments": {"department_id"},
        "administrative_classes": {"administrative_class_id"},
        "students": {"student_id"},
        "lecturers": {"lecturer_id"},
    }
    for table_name, expected in expected_primary_keys.items():
        columns = Base.metadata.tables[table_name].primary_key.columns
        assert {column.name for column in columns} == expected

    user_roles_pk = Base.metadata.tables["user_roles"].primary_key.columns
    assert {column.name for column in user_roles_pk} == {"user_id", "role_id"}
    assert not any(column.name == "id" for column in Base.metadata.tables["user_roles"].columns)


def test_academic_physical_columns_match_schema():
    assert {"name", "department_id", "admission_year"} <= physical_columns("administrative_classes")
    assert {"administrative_class_id", "student_status"} <= physical_columns("students")
    assert not {"department_id", "gender"} & physical_columns("students")
    assert {"staff_code", "lecturer_status"} <= physical_columns("lecturers")
    assert not {"academic_degree", "updated_at"} & physical_columns("lecturers")
    assert {"name", "credit_count"} <= physical_columns("subjects")
    assert not {"department_id", "created_at"} & physical_columns("subjects")
    assert {"name", "starts_on", "ends_on", "semester_status"} <= physical_columns("semesters")
    assert {"campus_code", "building_code", "room_code", "capacity", "is_active"} <= physical_columns("classrooms")
    assert {"capacity", "section_status"} <= physical_columns("class_sections")
    assert "current_enrollment" not in physical_columns("class_sections")


def test_attendance_and_biometric_physical_columns_match_schema():
    assert {"weekday", "starts_at", "ends_at", "effective_from", "effective_until", "schedule_status"} <= physical_columns("schedules")
    assert {"registered_by", "consented_at", "encryption_key_version", "model_version", "consent_version", "profile_status", "revoked_at"} <= physical_columns("face_profiles")
    assert not {"is_active", "quality_score"} & physical_columns("face_profiles")
    assert {"scheduled_start_at", "scheduled_end_at", "opened_at", "closed_at", "late_after_minutes", "created_by"} <= physical_columns("attendance_sessions")
    assert "session_code" in physical_columns("attendance_sessions")
    assert "lecturer_id" not in physical_columns("attendance_sessions")
    assert {"class_section_id", "recognition_status", "similarity_score", "attendance_source", "marked_at", "updated_by"} <= physical_columns("attendance_records")
    assert {"class_section_id", "outcome", "model_name", "model_version", "attempted_at"} <= physical_columns("recognition_attempts")
    assert {"changed_by", "old_status", "new_status", "changed_at"} <= physical_columns("attendance_adjustments")
    assert "round_type" in physical_columns("attendance_adjustments")
    assert {
        "attendance_session_id", "class_section_id", "student_id", "round_type",
        "attendance_status", "marked_at", "updated_by",
    } <= physical_columns("attendance_round_records")
    assert {"actor_user_id", "action_code", "occurred_at"} <= physical_columns("audit_logs")
    assert {"token_hash", "revoked_at"} <= physical_columns("user_sessions")


def test_required_composite_foreign_keys_are_mapped():
    attendance_records = Base.metadata.tables["attendance_records"]
    record_fk_pairs = {
        tuple(element.parent.name for element in constraint.elements)
        for constraint in attendance_records.constraints
        if constraint.__class__.__name__ == "ForeignKeyConstraint"
    }
    assert ("attendance_session_id", "class_section_id") in record_fk_pairs
    assert ("student_id", "class_section_id") in record_fk_pairs

    recognition_attempts = Base.metadata.tables["recognition_attempts"]
    attempt_fk_pairs = {
        tuple(element.parent.name for element in constraint.elements)
        for constraint in recognition_attempts.constraints
        if constraint.__class__.__name__ == "ForeignKeyConstraint"
    }
    assert ("attendance_session_id", "class_section_id") in attempt_fk_pairs
    assert ("student_id", "class_section_id") in attempt_fk_pairs

    round_records = Base.metadata.tables["attendance_round_records"]
    round_fk_pairs = {
        tuple(element.parent.name for element in constraint.elements)
        for constraint in round_records.constraints
        if constraint.__class__.__name__ == "ForeignKeyConstraint"
    }
    assert ("attendance_session_id", "class_section_id") in round_fk_pairs
    assert ("student_id", "class_section_id") in round_fk_pairs
