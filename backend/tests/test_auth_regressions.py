import pytest
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

import backend.app.models
from backend.app.core.database import Base, get_db
from backend.app.core.security import get_password_hash, hash_otp
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.department import Department
from backend.app.models.email_otp import EmailOTP
from backend.app.models.role import Role
from backend.app.models.student import Student
from backend.app.models.user import AccountStatus, User
from backend.app.models.user_role import UserRole
from backend.app.schemas.academic import StudentAccountStatusUpdate
from backend.app.schemas.auth import LoginRequest, RegisterStudentRequest, VerifyOTPRequest
from backend.app.services.academic_service import academic_service
from backend.app.main import app
from backend.app.services.auth_service import AuthService


@compiles(BIGINT, "sqlite")
def compile_mysql_bigint_as_sqlite_integer(type_, compiler, **kwargs):
    return "INTEGER"


@event.listens_for(Session, "before_flush")
def set_sqlite_timestamps(session, flush_context, instances):
    if session.bind.dialect.name != "sqlite":
        return
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for instance in session.new.union(session.dirty):
        for field in ("created_at", "updated_at", "assigned_at"):
            if not hasattr(instance, field):
                continue
            if field == "updated_at" and instance in session.dirty:
                setattr(instance, field, now)
            elif getattr(instance, field) is None:
                setattr(instance, field, now)


@pytest.fixture
def auth_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    table_names = (
        "roles", "users", "user_roles", "user_sessions", "departments",
        "administrative_classes", "students", "lecturers", "email_otps", "audit_logs",
    )
    tables = [Base.metadata.tables[name] for name in table_names]
    Base.metadata.create_all(engine, tables=tables)
    with Session(engine) as db:
        department = Department(department_code="TEST", department_name="Test Department")
        student_role = Role(role_name="STUDENT", description="Student")
        admin_role = Role(role_name="ADMIN", description="Admin")
        db.add_all([department, student_role, admin_role])
        db.flush()
        admin_class = AdministrativeClass(
            class_code="TEST-01",
            class_name="Test Class",
            department_id=department.id,
            admission_year=2026,
        )
        user = User(
            email="student@example.com",
            password_hash=get_password_hash("CorrectPassword123"),
            display_name="Test Student",
            account_status=AccountStatus.ACTIVE,
        )
        admin_user = User(
            email="admin@example.com",
            password_hash=get_password_hash("AdminPassword123"),
            display_name="Test Admin",
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all([admin_class, user, admin_user])
        db.flush()
        student = Student(
            user_id=user.user_id,
            student_code="STU001",
            administrative_class_id=admin_class.id,
        )
        db.add_all([
            student,
            UserRole(user_id=user.user_id, role_id=student_role.id),
            UserRole(user_id=admin_user.user_id, role_id=admin_role.id),
        ])
        db.commit()
        yield db
    Base.metadata.drop_all(engine, tables=tables)
    engine.dispose()


@pytest.mark.parametrize("identifier", ["student@example.com", "STU001", "student"])
def test_login_accepts_email_or_student_code(auth_db, identifier):
    result = AuthService.login(auth_db, LoginRequest(
        username_or_email=identifier,
        password="CorrectPassword123",
    ))

    assert result["email"] == "student@example.com"
    assert result["student_code"] == "STU001"
    assert result["roles"] == ["STUDENT"]
    assert result["access_token"]


@pytest.mark.parametrize(
    "identifier,password",
    [("missing@example.com", "CorrectPassword123"), ("student@example.com", "WrongPassword123")],
)
def test_login_rejects_invalid_credentials_with_401(auth_db, identifier, password):
    with pytest.raises(HTTPException) as error:
        AuthService.login(auth_db, LoginRequest(
            username_or_email=identifier,
            password=password,
        ))

    assert error.value.status_code == 401


def register_request(auth_db, student_code="STU002", email="newstudent@example.com"):
    department = auth_db.query(Department).first()
    admin_class = auth_db.query(AdministrativeClass).first()
    return RegisterStudentRequest(
        student_code=student_code,
        full_name="New Student",
        email=email,
        password="InitialPassword123",
        administrative_class_id=admin_class.id,
        department_id=department.id,
    )


def mock_otp_delivery(monkeypatch):
    monkeypatch.setattr("backend.app.services.auth_service.generate_otp_code", lambda digits=6: "123456")
    monkeypatch.setattr("backend.app.services.auth_service.email_service.send_otp_email", lambda **kwargs: True)
    monkeypatch.setattr("backend.app.services.auth_service.email_service.send_activation_success_email", lambda *args: True)


def test_admin_creation_starts_pending_and_stores_only_otp_hmac(auth_db, monkeypatch):
    mock_otp_delivery(monkeypatch)
    result = AuthService.register_student(auth_db, register_request(auth_db))
    user = auth_db.query(User).filter(User.email == "newstudent@example.com").one()
    otp = auth_db.query(EmailOTP).filter(EmailOTP.user_id == user.user_id).one()

    assert result["success"] is True
    assert result["otp_sent"] is True
    assert result["account_status"] == "PENDING"
    assert "debug_otp" not in result
    assert user.account_status == AccountStatus.PENDING
    assert otp.otp_hash == hash_otp("123456")
    assert otp.otp_hash != "123456"
    with pytest.raises(HTTPException) as error:
        AuthService.login(auth_db, LoginRequest(username_or_email="STU002", password="InitialPassword123"))
    assert error.value.status_code == 403


@pytest.mark.parametrize("inactive_model", [Department, AdministrativeClass])
def test_student_registration_rejects_inactive_department_or_class(auth_db, inactive_model):
    inactive_record = auth_db.query(inactive_model).first()
    inactive_record.is_active = False
    auth_db.commit()

    with pytest.raises(HTTPException) as error:
        AuthService.register_student(auth_db, register_request(auth_db))

    assert error.value.status_code == 400


def test_unauthenticated_and_student_cannot_create_student(auth_db, monkeypatch):
    original_override = app.dependency_overrides.get(get_db)
    engine = auth_db.get_bind()

    def override_db():
        with Session(engine) as request_db:
            yield request_db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    payload = register_request(auth_db).model_dump(mode="json")
    student_token = AuthService.login(auth_db, LoginRequest(
        username_or_email="student@example.com",
        password="CorrectPassword123",
    ))["access_token"]
    try:
        assert client.post("/api/auth/register-student", json=payload).status_code == 401
        denied = client.post(
            "/api/auth/register-student",
            json=payload,
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert denied.status_code == 403

        mock_otp_delivery(monkeypatch)
        admin_token = AuthService.login(auth_db, LoginRequest(
            username_or_email="admin@example.com",
            password="AdminPassword123",
        ))["access_token"]
        created = client.post(
            "/api/auth/register-student",
            json=payload,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert created.status_code == 200
        created_student_id = created.json()["student_id"]
        assert auth_db.query(User).filter(User.email == "newstudent@example.com").one().account_status == AccountStatus.PENDING
        assert client.patch(
            f"/api/students/{created_student_id}",
            json={"full_name": "Updated Student"},
            headers={"Authorization": f"Bearer {student_token}"},
        ).status_code == 403
        updated = client.patch(
            f"/api/students/{created_student_id}",
            json={"full_name": "Updated Student"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert updated.status_code == 200
        assert updated.json()["full_name"] == "Updated Student"
        disabled = client.patch(
            f"/api/students/{created_student_id}/account-status",
            json={"account_status": "DISABLED"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert disabled.status_code == 200
        assert disabled.json()["account_status"] == "DISABLED"
        reactivation = client.patch(
            f"/api/students/{created_student_id}/account-status",
            json={"account_status": "ACTIVE"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert reactivation.status_code == 400
    finally:
        if original_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = original_override


def test_unverified_disabled_student_must_complete_otp_before_activation(auth_db, monkeypatch):
    mock_otp_delivery(monkeypatch)
    created = AuthService.register_student(auth_db, register_request(auth_db))

    disabled = academic_service.update_student_account_status(
        auth_db,
        created["student_id"],
        StudentAccountStatusUpdate(account_status="DISABLED"),
    )
    assert disabled["account_status"] == "DISABLED"

    with pytest.raises(HTTPException) as error:
        academic_service.update_student_account_status(
            auth_db,
            created["student_id"],
            StudentAccountStatusUpdate(account_status="ACTIVE"),
        )
    assert error.value.status_code == 400
    assert auth_db.query(User).filter(User.user_id == created["user_id"]).one().account_status == AccountStatus.DISABLED

    pending = academic_service.update_student_account_status(
        auth_db,
        created["student_id"],
        StudentAccountStatusUpdate(account_status="PENDING"),
    )
    assert pending["account_status"] == "PENDING"
    AuthService.verify_registration_otp(
        auth_db,
        VerifyOTPRequest(email="newstudent@example.com", otp_code="123456"),
    )
    activated = academic_service.update_student_account_status(
        auth_db,
        created["student_id"],
        StudentAccountStatusUpdate(account_status="ACTIVE"),
    )
    assert activated["account_status"] == "ACTIVE"


def test_verified_disabled_student_can_be_reactivated(auth_db, monkeypatch):
    mock_otp_delivery(monkeypatch)
    created = AuthService.register_student(auth_db, register_request(auth_db))
    AuthService.verify_registration_otp(
        auth_db,
        VerifyOTPRequest(email="newstudent@example.com", otp_code="123456"),
    )
    academic_service.update_student_account_status(
        auth_db,
        created["student_id"],
        StudentAccountStatusUpdate(account_status="DISABLED"),
    )

    result = academic_service.update_student_account_status(
        auth_db,
        created["student_id"],
        StudentAccountStatusUpdate(account_status="ACTIVE"),
    )

    assert result["account_status"] == "ACTIVE"


def test_registration_otp_valid_by_student_code_activates_account(auth_db, monkeypatch):
    mock_otp_delivery(monkeypatch)
    AuthService.register_student(auth_db, register_request(auth_db))
    result = AuthService.verify_registration_otp(
        auth_db,
        VerifyOTPRequest(student_code="STU002", otp_code="123456"),
    )
    user = auth_db.query(User).filter(User.email == "newstudent@example.com").one()

    assert result["success"] is True
    assert user.account_status == AccountStatus.ACTIVE


def test_registration_otp_wrong_and_expired_are_rejected(auth_db, monkeypatch):
    from datetime import timedelta

    mock_otp_delivery(monkeypatch)
    AuthService.register_student(auth_db, register_request(auth_db))
    with pytest.raises(HTTPException) as wrong:
        AuthService.verify_registration_otp(
            auth_db,
            VerifyOTPRequest(identifier="STU002", otp_code="000000"),
        )
    assert wrong.value.status_code == 400
    otp = auth_db.query(EmailOTP).one()
    assert otp.attempts == 1
    otp.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    auth_db.commit()
    with pytest.raises(HTTPException) as expired:
        AuthService.verify_registration_otp(
            auth_db,
            VerifyOTPRequest(identifier="STU002", otp_code="123456"),
        )
    assert expired.value.status_code == 400
    assert "hết hạn" in expired.value.detail


def test_registration_otp_resend_is_rate_limited_and_hashed(auth_db, monkeypatch):
    from datetime import timedelta
    from backend.app.core.config import settings

    mock_otp_delivery(monkeypatch)
    AuthService.register_student(auth_db, register_request(auth_db))
    with pytest.raises(HTTPException) as limited:
        AuthService.resend_otp(auth_db, "STU002")
    assert limited.value.status_code == 429

    otp = auth_db.query(EmailOTP).one()
    otp.created_at = datetime.now(timezone.utc) - timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS + 1)
    auth_db.commit()
    result = AuthService.resend_otp(auth_db, "STU002")
    latest = auth_db.query(EmailOTP).order_by(EmailOTP.id.desc()).first()
    assert result["otp_sent"] is True
    assert latest.otp_hash == hash_otp("123456")
    assert latest.consumed_at is None


def test_registration_otp_hourly_send_limit(auth_db, monkeypatch):
    from datetime import timedelta
    from backend.app.core.config import settings

    mock_otp_delivery(monkeypatch)
    monkeypatch.setattr(settings, "OTP_MAX_SENDS_PER_HOUR", 1)
    AuthService.register_student(auth_db, register_request(auth_db))
    otp = auth_db.query(EmailOTP).one()
    otp.created_at = datetime.now(timezone.utc) - timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS + 1)
    auth_db.commit()

    with pytest.raises(HTTPException) as error:
        AuthService.resend_otp(auth_db, "STU002")
    assert error.value.status_code == 429
    assert "giờ" in error.value.detail


def test_registration_otp_attempt_limit(auth_db, monkeypatch):
    from backend.app.core.config import settings

    mock_otp_delivery(monkeypatch)
    monkeypatch.setattr(settings, "OTP_MAX_ATTEMPTS", 2)
    AuthService.register_student(auth_db, register_request(auth_db))
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        with pytest.raises(HTTPException) as error:
            AuthService.verify_registration_otp(
                auth_db,
                VerifyOTPRequest(identifier="STU002", otp_code="000000"),
            )
        assert error.value.status_code == 400

    with pytest.raises(HTTPException) as exhausted:
        AuthService.verify_registration_otp(
            auth_db,
            VerifyOTPRequest(identifier="STU002", otp_code="123456"),
        )
    assert "vượt quá" in exhausted.value.detail


def test_forgot_password_rate_limiting_and_invalidation(auth_db, monkeypatch):
    from datetime import timedelta
    from backend.app.core.config import settings
    from backend.app.models.email_otp import OTPPurpose

    mock_otp_delivery(monkeypatch)
    res1 = AuthService.forgot_password(auth_db, "student@example.com")
    assert res1["success"] is True

    with pytest.raises(HTTPException) as cd_err:
        AuthService.forgot_password(auth_db, "student@example.com")
    assert cd_err.value.status_code == 429

    otp1 = auth_db.query(EmailOTP).filter(EmailOTP.purpose == OTPPurpose.RESET_PASSWORD).first()
    otp1.created_at = datetime.now(timezone.utc) - timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS + 1)
    auth_db.commit()

    res2 = AuthService.forgot_password(auth_db, "student@example.com")
    assert res2["success"] is True

    auth_db.refresh(otp1)
    assert otp1.consumed_at is not None


def test_forgot_password_smtp_failure_raises_502(auth_db, monkeypatch):
    monkeypatch.setattr("backend.app.services.auth_service.generate_otp_code", lambda digits=6: "654321")
    monkeypatch.setattr("backend.app.services.auth_service.email_service.send_otp_email", lambda **kwargs: False)

    with pytest.raises(HTTPException) as error:
        AuthService.forgot_password(auth_db, "student@example.com")
    assert error.value.status_code == 502


def test_reset_password_revokes_sessions_and_requires_valid_otp(auth_db, monkeypatch):
    from backend.app.schemas.auth import ResetPasswordRequest
    from backend.app.models.user_session import UserSession

    mock_otp_delivery(monkeypatch)
    login_res = AuthService.login(auth_db, LoginRequest(
        username_or_email="student@example.com",
        password="CorrectPassword123",
    ))
    assert auth_db.query(UserSession).filter(UserSession.revoked_at.is_(None)).count() >= 1

    AuthService.forgot_password(auth_db, "student@example.com")

    with pytest.raises(HTTPException) as err1:
        AuthService.reset_password(auth_db, ResetPasswordRequest(
            email="student@example.com",
            otp_code="999999",
            new_password="NewPassword456!",
        ))
    assert err1.value.status_code == 400

    reset_res = AuthService.reset_password(auth_db, ResetPasswordRequest(
        email="student@example.com",
        otp_code="123456",
        new_password="NewPassword456!",
    ))
    assert reset_res["success"] is True

    active_sessions = auth_db.query(UserSession).filter(
        UserSession.user_id == login_res["user_id"],
        UserSession.revoked_at.is_(None)
    ).count()
    assert active_sessions == 0

    with pytest.raises(HTTPException):
        AuthService.login(auth_db, LoginRequest(
            username_or_email="student@example.com",
            password="CorrectPassword123",
        ))

    new_login = AuthService.login(auth_db, LoginRequest(
        username_or_email="student@example.com",
        password="NewPassword456!",
    ))
    assert new_login["access_token"]


def test_logout_revokes_session(auth_db):
    from backend.app.core.dependencies import get_current_user

    login_res = AuthService.login(auth_db, LoginRequest(
        username_or_email="student@example.com",
        password="CorrectPassword123",
    ))
    token = login_res["access_token"]

    user = get_current_user(token=token, db=auth_db)
    assert user.user_id == login_res["user_id"]

    AuthService.logout(auth_db, token)

    with pytest.raises(HTTPException) as error:
        get_current_user(token=token, db=auth_db)
    assert error.value.status_code == 401