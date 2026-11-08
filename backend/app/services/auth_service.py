import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from fastapi import HTTPException, status
from backend.app.core.config import settings
from backend.app.core.security import (
    verify_password, get_password_hash, create_access_token,
    generate_otp_code, hash_otp, verify_otp_hash
)
from backend.app.models.user import User, AccountStatus
from backend.app.models.role import Role
from backend.app.models.user_role import UserRole
from backend.app.models.user_session import UserSession
from backend.app.models.student import Student
from backend.app.models.department import Department
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.lecturer import Lecturer
from backend.app.models.email_otp import EmailOTP, OTPPurpose
from backend.app.models.audit_log import AuditLog
from backend.app.services.email_service import email_service
from backend.app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterStudentRequest,
    ResetPasswordRequest,
    VerifyOTPRequest,
)

class AuthService:

    @staticmethod
    def update_profile(
        db: Session,
        user: User,
        data: ProfileUpdateRequest,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        user.phone_number = data.phone.strip() if data.phone and data.phone.strip() else None
        db.add(AuditLog(
            user_id=user.user_id,
            action="USER_CONTACT_UPDATED",
            entity_type="users",
            entity_id=str(user.user_id),
            details={"updated_fields": ["phone"]},
            ip_address=ip_address,
        ))
        db.commit()
        db.refresh(user)
        return {
            "success": True,
            "phone": user.phone_number,
            "message": "Đã cập nhật thông tin liên hệ.",
        }

    @staticmethod
    def change_password(
        db: Session,
        user: User,
        data: ChangePasswordRequest,
        current_token: str,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not verify_password(data.old_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không chính xác.")
        if verify_password(data.new_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Mật khẩu mới phải khác mật khẩu hiện tại.")

        now = datetime.now(timezone.utc)
        current_token_hash = hashlib.sha256(current_token.encode("utf-8")).hexdigest()
        user.password_hash = get_password_hash(data.new_password)
        db.query(UserSession).filter(
            UserSession.user_id == user.user_id,
            UserSession.token_hash != current_token_hash,
            UserSession.revoked_at.is_(None),
        ).update({"revoked_at": now}, synchronize_session=False)
        db.add(AuditLog(
            user_id=user.user_id,
            action="PASSWORD_CHANGED",
            entity_type="users",
            entity_id=str(user.user_id),
            details={"other_sessions_revoked": True},
            ip_address=ip_address,
        ))
        db.commit()
        return {"success": True, "message": "Đã đổi mật khẩu và thu hồi các phiên đăng nhập khác."}

    @staticmethod
    def _find_user_by_identifier(db: Session, identifier: str) -> Optional[User]:
        normalized = identifier.strip().lower()
        return (
            db.query(User)
            .outerjoin(Student, Student.user_id == User.user_id)
            .filter(or_(
                func.lower(User.email) == normalized,
                func.lower(Student.student_code) == normalized,
                func.lower(func.substr(User.email, 1, func.instr(User.email, "@") - 1)) == normalized,
            ))
            .first()
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def register_student(db: Session, req: RegisterStudentRequest, ip_address: Optional[str] = None) -> Dict[str, Any]:
        student_code = req.student_code.strip()
        email = str(req.email).strip().lower()
        if db.query(Student).filter(func.lower(Student.student_code) == student_code.lower()).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Mã sinh viên đã tồn tại.")
        if db.query(User).filter(func.lower(User.email) == email).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email đã được sử dụng.")

        department = db.query(Department).filter(Department.id == req.department_id).first()
        if not department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Khoa không tồn tại.")
        if not department.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Khoa đã ngừng hoạt động.")
        admin_class = db.query(AdministrativeClass).filter(
            AdministrativeClass.id == req.administrative_class_id
        ).first()
        if not admin_class:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lớp hành chính không tồn tại.")
        if not admin_class.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lớp hành chính đã ngừng hoạt động.")
        if admin_class.department_id != req.department_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lớp không thuộc khoa đã chọn.")

        student_role = db.query(Role).filter(Role.role_name == "STUDENT").first()
        if not student_role:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Chưa cấu hình vai trò STUDENT.")

        user = User(
            email=email,
            full_name=req.full_name.strip(),
            password_hash=get_password_hash(req.password),
            account_status=AccountStatus.PENDING,
            phone=req.phone,
        )
        db.add(user)
        db.flush()
        student = Student(
            user_id=user.id,
            student_code=student_code,
            administrative_class_id=admin_class.id,
            date_of_birth=req.date_of_birth,
        )
        db.add(student)
        db.add(UserRole(user_id=user.id, role_id=student_role.id))

        otp_plain = generate_otp_code(6)
        otp_hash_val = hash_otp(otp_plain)
        otp_record = EmailOTP(
            user_id=user.id,
            otp_hash=otp_hash_val,
            purpose=OTPPurpose.REGISTRATION,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
            attempts=0
        )
        db.add(otp_record)
        db.add(AuditLog(
            user_id=user.id,
            action="STUDENT_REGISTRATION_REQUESTED",
            entity_type="users",
            entity_id=str(user.id),
            details={"student_code": student_code, "email": email},
            ip_address=ip_address
        ))
        db.commit()

        email_sent = email_service.send_otp_email(
            to_email=email,
            recipient_name=req.full_name,
            otp_code=otp_plain,
            purpose_text="kích hoạt tài khoản sinh viên"
        )
        return {
            "success": True,
            "otp_sent": email_sent,
            "account_status": AccountStatus.PENDING.value,
            "message": (
                f"OTP đã được gửi tới {email}; hiệu lực {settings.OTP_EXPIRE_MINUTES} phút."
                if email_sent else "Tài khoản đang chờ xác minh nhưng chưa gửi được email. Hãy kiểm tra cấu hình Gmail SMTP và gửi lại OTP."
            ),
            "email": email,
            "student_code": student_code,
            "user_id": user.id,
            "student_id": student.id,
        }

    @staticmethod
    def verify_registration_otp(db: Session, req: VerifyOTPRequest, ip_address: Optional[str] = None) -> Dict[str, Any]:
        user = AuthService._find_user_by_identifier(db, req.account_identifier)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản với Gmail hoặc mã sinh viên này.")
        if user.account_status != AccountStatus.PENDING:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tài khoản không ở trạng thái chờ xác minh.")

        # Lấy OTP đăng ký mới nhất chưa tiêu thụ
        otp_record = (
            db.query(EmailOTP)
            .filter(
                EmailOTP.user_id == user.id,
                EmailOTP.purpose == OTPPurpose.REGISTRATION,
                EmailOTP.consumed_at.is_(None)
            )
            .order_by(EmailOTP.id.desc())
            .first()
        )

        if not otp_record:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Không có mã OTP hợp lệ hoặc mã đã được sử dụng.")

        # Kiểm tra số lần thử tối đa
        if otp_record.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã OTP đã vượt quá số lần nhập sai cho phép. Vui lòng gửi lại OTP.")

        # Kiểm tra hết hạn
        now_utc = datetime.now(timezone.utc)
        if AuthService._as_utc(otp_record.expires_at) <= now_utc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã OTP đã hết hạn. Vui lòng yêu cầu mã mới.")

        # Kiểm tra tính khớp mã OTP
        if not verify_otp_hash(req.otp_code.strip(), otp_record.otp_hash):
            otp_record.attempts += 1
            db.commit()
            remaining = settings.OTP_MAX_ATTEMPTS - otp_record.attempts
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Mã OTP không chính xác. Bạn còn {remaining} lần thử."
            )

        # Kích hoạt tài khoản
        otp_record.consumed_at = datetime.now(timezone.utc)
        user.account_status = AccountStatus.ACTIVE
        db.add(AuditLog(
            user_id=user.id,
            action="ACCOUNT_ACTIVATED_VIA_OTP",
            entity_type="users",
            entity_id=str(user.id),
            details={"email": user.email},
            ip_address=ip_address
        ))
        db.commit()

        # Gửi email thông báo kích hoạt thành công
        email_service.send_activation_success_email(user.email, user.full_name)

        return {
            "success": True,
            "message": "Kích hoạt tài khoản thành công! Bạn có thể đăng nhập ngay bây giờ."
        }

    @staticmethod
    def resend_otp(db: Session, identifier: str) -> Dict[str, Any]:
        user = AuthService._find_user_by_identifier(db, identifier)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản với Gmail hoặc mã sinh viên này.")
        if user.account_status != AccountStatus.PENDING:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Chỉ tài khoản đang chờ xác minh mới được gửi lại OTP.")

        otp_query = db.query(EmailOTP).filter(
            EmailOTP.user_id == user.id,
            EmailOTP.purpose == OTPPurpose.REGISTRATION,
        )
        recent_records = otp_query.order_by(EmailOTP.id.desc()).all()
        if not recent_records:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tài khoản chưa có OTP đăng ký.")

        now = datetime.now(timezone.utc)
        cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
        latest_created = recent_records[0].created_at
        if latest_created and cooldown > 0:
            elapsed = (now - AuthService._as_utc(latest_created)).total_seconds()
            if elapsed < cooldown:
                retry_after = max(1, int(cooldown - elapsed))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Vui lòng chờ {retry_after} giây trước khi gửi lại OTP.",
                )

        hour_ago = (now - timedelta(hours=1)).replace(tzinfo=None)
        sent_last_hour = otp_query.filter(EmailOTP.created_at >= hour_ago).count()
        if sent_last_hour >= settings.OTP_MAX_SENDS_PER_HOUR:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Đã vượt quá giới hạn gửi OTP trong giờ. Vui lòng thử lại sau.")

        for old_record in recent_records:
            if old_record.consumed_at is None:
                old_record.consumed_at = now

        otp_plain = generate_otp_code(6)
        otp_hash_val = hash_otp(otp_plain)
        otp_record = EmailOTP(
            user_id=user.id,
            otp_hash=otp_hash_val,
            purpose=OTPPurpose.REGISTRATION,
            expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
            attempts=0
        )
        db.add(otp_record)
        db.commit()

        email_sent = email_service.send_otp_email(
            to_email=user.email,
            recipient_name=user.full_name,
            otp_code=otp_plain,
            purpose_text="xác thực tài khoản"
        )
        return {
            "success": True,
            "otp_sent": email_sent,
            "message": f"Mã OTP mới đã được gửi tới {user.email}." if email_sent else "Chưa gửi được OTP. Hãy kiểm tra cấu hình Gmail SMTP.",
        }

    @staticmethod
    def login(db: Session, req: LoginRequest, ip_address: Optional[str] = None, user_agent: Optional[str] = None) -> Dict[str, Any]:
        identifier = req.username_or_email.strip()
        user = AuthService._find_user_by_identifier(db, identifier)

        if not user or not verify_password(req.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Tài khoản hoặc mật khẩu không chính xác."
            )

        if user.account_status == AccountStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tài khoản của bạn chưa được xác thực email. Vui lòng nhập mã OTP để kích hoạt."
            )
        elif user.account_status != AccountStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Tài khoản không được phép truy cập (Trạng thái: {user.account_status.value})."
            )

        # Lấy danh sách Roles
        roles = [
            r[0] for r in (
                db.query(Role.role_name)
                .join(UserRole, UserRole.role_id == Role.id)
                .filter(UserRole.user_id == user.id)
                .all()
            )
        ]

        # Kiểm tra thông tin Student / Lecturer
        student = (
            db.query(Student.id.label("id"), Student.student_code.label("student_code"))
            .filter(Student.user_id == user.id)
            .first()
        )
        lecturer = (
            db.query(Lecturer.id.label("id"), Lecturer.lecturer_code.label("lecturer_code"))
            .filter(Lecturer.user_id == user.id)
            .first()
        )

        token_data = {
            "sub": str(user.id),
            "username": user.username,
            "roles": roles,
            "student_id": student.id if student else None,
            "lecturer_id": lecturer.id if lecturer else None,
        }
        access_token = create_access_token(token_data)

        # Bind the revocable database session to the issued bearer token by hash only.
        user_session = UserSession(
            user_id=user.id,
            token_hash=hashlib.sha256(access_token.encode("utf-8")).hexdigest(),
            ip_address=ip_address,
            user_agent=user_agent,
            revoked_at=None,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        db.add(user_session)
        user.last_login_at = datetime.now(timezone.utc)

        # Ghi log
        db.add(AuditLog(
            user_id=user.id,
            action="USER_LOGIN_SUCCESS",
            entity_type="users",
            entity_id=str(user.id),
            details={"roles": roles},
            ip_address=ip_address
        ))
        db.commit()

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "email": user.email,
            "roles": roles,
            "student_id": student.id if student else None,
            "student_code": student.student_code if student else None,
            "lecturer_id": lecturer.id if lecturer else None,
            "lecturer_code": lecturer.lecturer_code if lecturer else None,
        }

    @staticmethod
    def forgot_password(db: Session, email: str, ip_address: Optional[str] = None) -> Dict[str, Any]:
        normalized_email = email.strip().lower()
        user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản với email này.")

        if user.account_status in [AccountStatus.DISABLED, AccountStatus.LOCKED]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Tài khoản đang bị khóa hoặc vô hiệu hóa ({user.account_status.value}). Không thể đặt lại mật khẩu qua OTP."
            )
        if user.account_status == AccountStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tài khoản đang ở trạng thái chờ kích hoạt ban đầu. Vui lòng kích hoạt tài khoản qua OTP đăng ký trước."
            )

        now = datetime.now(timezone.utc)
        recent_otps = (
            db.query(EmailOTP)
            .filter(
                EmailOTP.user_id == user.user_id,
                EmailOTP.purpose == OTPPurpose.RESET_PASSWORD,
            )
            .order_by(EmailOTP.id.desc())
            .all()
        )

        cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
        if recent_otps and recent_otps[0].created_at and cooldown > 0:
            elapsed = (now - AuthService._as_utc(recent_otps[0].created_at)).total_seconds()
            if elapsed < cooldown:
                retry_after = max(1, int(cooldown - elapsed))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Vui lòng chờ {retry_after} giây trước khi gửi lại OTP.",
                )

        hour_ago = (now - timedelta(hours=1)).replace(tzinfo=None)
        sent_last_hour = (
            db.query(EmailOTP)
            .filter(
                EmailOTP.user_id == user.user_id,
                EmailOTP.purpose == OTPPurpose.RESET_PASSWORD,
                EmailOTP.created_at >= hour_ago,
            )
            .count()
        )
        if sent_last_hour >= settings.OTP_MAX_SENDS_PER_HOUR:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Đã vượt quá giới hạn gửi OTP trong giờ. Vui lòng thử lại sau.",
            )

        # Invalidate previous unconsumed RESET_PASSWORD OTPs
        for old_otp in recent_otps:
            if old_otp.consumed_at is None:
                old_otp.consumed_at = now

        otp_plain = generate_otp_code(6)
        otp_record = EmailOTP(
            user_id=user.user_id,
            otp_hash=hash_otp(otp_plain),
            purpose=OTPPurpose.RESET_PASSWORD,
            expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
            attempts=0
        )
        db.add(otp_record)
        db.commit()

        email_sent = email_service.send_otp_email(
            to_email=user.email,
            recipient_name=user.display_name,
            otp_code=otp_plain,
            purpose_text="đặt lại mật khẩu"
        )
        if not email_sent:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Hệ thống gửi thư SMTP gặp sự cố. Không thể gửi mã OTP đặt lại mật khẩu. Vui lòng kiểm tra lại cấu hình SMTP."
            )

        return {"success": True, "otp_sent": True, "message": f"Mã OTP đặt lại mật khẩu đã được gửi tới {user.email}."}

    @staticmethod
    def reset_password(db: Session, req: ResetPasswordRequest, ip_address: Optional[str] = None) -> Dict[str, Any]:
        normalized_email = req.email.strip().lower()
        user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản với email này.")

        if user.account_status in [AccountStatus.DISABLED, AccountStatus.LOCKED]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Tài khoản đang bị khóa hoặc vô hiệu hóa ({user.account_status.value}). Không thể đặt lại mật khẩu qua OTP."
            )

        otp_record = (
            db.query(EmailOTP)
            .filter(
                EmailOTP.user_id == user.user_id,
                EmailOTP.purpose == OTPPurpose.RESET_PASSWORD,
                EmailOTP.consumed_at.is_(None)
            )
            .order_by(EmailOTP.id.desc())
            .first()
        )

        if not otp_record:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Không có mã OTP hợp lệ hoặc mã đã được sử dụng.")

        if otp_record.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã OTP đã vượt quá số lần nhập sai cho phép. Vui lòng yêu cầu mã mới.")

        now_utc = datetime.now(timezone.utc)
        if AuthService._as_utc(otp_record.expires_at) <= now_utc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mã OTP đã hết hạn. Vui lòng yêu cầu mã mới.")

        if not verify_otp_hash(req.otp_code.strip(), otp_record.otp_hash):
            otp_record.attempts += 1
            db.commit()
            remaining = max(0, settings.OTP_MAX_ATTEMPTS - otp_record.attempts)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Mã OTP không chính xác. Bạn còn {remaining} lần thử."
            )

        # Mark OTP as consumed
        otp_record.consumed_at = now_utc

        # Invalidate remaining reset OTPs
        other_otps = (
            db.query(EmailOTP)
            .filter(
                EmailOTP.user_id == user.user_id,
                EmailOTP.purpose == OTPPurpose.RESET_PASSWORD,
                EmailOTP.consumed_at.is_(None)
            )
            .all()
        )
        for other in other_otps:
            other.consumed_at = now_utc

        # Update password
        user.password_hash = get_password_hash(req.new_password)

        # Revoke all existing sessions for this user
        db.query(UserSession).filter(
            UserSession.user_id == user.user_id,
            UserSession.revoked_at.is_(None)
        ).update({"revoked_at": now_utc}, synchronize_session=False)

        db.add(AuditLog(
            user_id=user.user_id,
            action="PASSWORD_RESET_SUCCESS",
            entity_type="users",
            entity_id=str(user.user_id),
            details={"email": user.email},
            ip_address=ip_address
        ))
        db.commit()

        return {
            "success": True,
            "message": "Đặt lại mật khẩu thành công! Các phiên đăng nhập cũ đã được thu hồi an toàn. Vui lòng đăng nhập với mật khẩu mới."
        }

    @staticmethod
    def logout(db: Session, token: str, ip_address: Optional[str] = None) -> Dict[str, Any]:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now_utc = datetime.now(timezone.utc)
        session = (
            db.query(UserSession)
            .filter(
                UserSession.token_hash == token_hash,
                UserSession.revoked_at.is_(None)
            )
            .first()
        )
        if session:
            session.revoked_at = now_utc
            db.add(AuditLog(
                user_id=session.user_id,
                action="USER_LOGOUT",
                entity_type="user_sessions",
                entity_id=str(session.id),
                details={"ip": ip_address},
                ip_address=ip_address
            ))
            db.commit()
        return {"success": True, "message": "Đăng xuất thành công, phiên làm việc đã được thu hồi."}

auth_service = AuthService()
