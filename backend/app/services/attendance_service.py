from datetime import datetime, timezone, timedelta, date, time
import secrets
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from backend.app.core.config import settings
from backend.app.core.security import decrypt_face_embedding
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.attendance_record import (
    AttendanceRecord, AttendanceStatus, RecognitionStatus, AttendanceSource
)
from backend.app.models.attendance_round_record import (
    AttendanceRoundRecord,
    AttendanceRoundType,
)
from backend.app.models.recognition_attempt import RecognitionAttempt, RecognitionOutcome
from backend.app.models.attendance_adjustment import AttendanceAdjustment
from backend.app.models.class_section import ClassSection, SectionStatus
from backend.app.models.schedule import Schedule, ScheduleStatus
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.student import Student
from backend.app.models.lecturer import Lecturer
from backend.app.models.face_profile import FaceProfile, FaceProfileStatus
from backend.app.models.subject import Subject
from backend.app.models.user import User
from backend.app.models.audit_log import AuditLog
from backend.app.ai.face_detector import detector
from backend.app.ai.face_embedding import embedding_extractor
from backend.app.ai.face_recognition import face_recognizer
from backend.app.ai.image_quality import quality_analyzer
from backend.app.ai.face_security import security_guard
from backend.app.services.face_service import face_service
from backend.app.services.face_challenge_service import face_challenge_service
from backend.app.schemas.attendance import AttendanceSessionCreate, AttendanceAdjustmentCreate

class AttendanceService:
    SESSION_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    SESSION_CODE_ATTEMPTS = 5

    @staticmethod
    def _server_now() -> datetime:
        return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)

    @staticmethod
    def _local_naive(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value
        return value.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)

    @classmethod
    def create_face_challenge(
        cls, db: Session, user_id: int, student_id: int, session_code: str
    ) -> Dict[str, Any]:
        session = db.query(AttendanceSession).filter(
            AttendanceSession.session_code == session_code
        ).first()
        if not session:
            raise HTTPException(status_code=404, detail="Không tìm thấy phiên điểm danh.")
        now = cls._server_now()
        if session.session_status not in (SessionStatus.OPEN, SessionStatus.CLOSED):
            raise HTTPException(status_code=409, detail="Phiên điểm danh không mở.")
        enrollment = db.query(Enrollment.id).filter(
            Enrollment.class_section_id == session.class_section_id,
            Enrollment.student_id == student_id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
        ).first()
        if not enrollment:
            raise HTTPException(status_code=403, detail="Bạn không ghi danh lớp học phần này.")
        active_profile = db.query(FaceProfile.id).filter(
            FaceProfile.student_id == student_id,
            FaceProfile.profile_status == FaceProfileStatus.ACTIVE,
        ).first()
        if not active_profile:
            raise HTTPException(
                status_code=400,
                detail="Bạn chưa có hồ sơ khuôn mặt đang hoạt động. Hãy đăng ký hoặc cập nhật trong Hồ sơ tài khoản.",
            )
        section = db.query(ClassSection).filter(
            ClassSection.id == session.class_section_id
        ).first()
        if not section:
            raise HTTPException(status_code=404, detail="Không tìm thấy lớp học phần của phiên.")
        subject = db.query(Subject).filter(Subject.id == section.subject_id).first()
        if not subject:
            raise HTTPException(status_code=404, detail="Không tìm thấy học phần của phiên.")
        round_records = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session.id,
            AttendanceRoundRecord.student_id == student_id,
        ).all()
        by_round = {record.round_type: record for record in round_records}
        if session.session_status == SessionStatus.CLOSED:
            check_in_complete = cls._round_record_is_complete(
                by_round.get(AttendanceRoundType.CHECK_IN)
            )
            check_out_complete = cls._round_record_is_complete(
                by_round.get(AttendanceRoundType.CHECK_OUT)
            )
            if check_in_complete and check_out_complete:
                attendance_state = "ALL_ROUNDS_COMPLETED"
            elif check_in_complete:
                attendance_state = "CHECK_OUT_WINDOW_CLOSED"
            else:
                attendance_state = "CHECK_IN_WINDOW_CLOSED"
            round_type = None
        else:
            attendance_state, round_type = cls._attendance_progress_state(
                session, by_round, now
            )
        session_info = {
            "session_code": session.session_code,
            "session_status": session.session_status.value,
            "round_type": round_type.value if round_type else None,
            "section_code": section.section_code,
            "subject_name": subject.subject_name,
            "session_date": session.session_date.isoformat(),
            "scheduled_start_at": session.scheduled_start_at.isoformat(),
            "scheduled_end_at": session.scheduled_end_at.isoformat(),
        }
        progress = {
            "attendance_state": attendance_state,
            "rounds": cls._round_results_payload(by_round),
            "session": session_info,
        }
        if round_type is None:
            return progress

        challenge = face_challenge_service.issue(
            db,
            user_id,
            "ATTENDANCE",
            attendance_session=session,
            round_type=round_type.value,
        )
        return {
            **challenge,
            "session_status": session.session_status.value,
            "round_type": round_type.value,
            **progress,
        }

    @staticmethod
    def _is_schedule_date_duplicate(error: IntegrityError) -> bool:
        error_code = error.orig.args[0] if getattr(error.orig, "args", None) else None
        return (
            error_code == 1062
            and "uq_attendance_sessions_schedule_date" in str(error.orig)
        )

    @staticmethod
    def _is_session_code_duplicate(error: IntegrityError) -> bool:
        error_code = error.orig.args[0] if getattr(error.orig, "args", None) else None
        return (
            error_code == 1062
            and "uq_attendance_sessions_session_code" in str(error.orig)
        )

    @classmethod
    def _generate_session_code(cls, db: Session) -> str:
        for _ in range(cls.SESSION_CODE_ATTEMPTS):
            suffix = "".join(secrets.choice(cls.SESSION_CODE_ALPHABET) for _ in range(6))
            code = f"DD-{suffix}"
            if not db.query(AttendanceSession.id).filter(
                AttendanceSession.session_code == code
            ).first():
                return code
        raise HTTPException(
            status_code=503,
            detail="Không thể tạo mã phiên duy nhất lúc này. Vui lòng thử lại.",
        )

    @staticmethod
    def _ensure_absent_records(db: Session, session: AttendanceSession) -> None:
        enrollments = db.query(Enrollment).filter(
            Enrollment.class_section_id == session.class_section_id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED
        ).all()
        existing_student_ids = {
            student_id
            for (student_id,) in db.query(AttendanceRecord.student_id).filter(
                AttendanceRecord.attendance_session_id == session.id
            ).all()
        }
        for enrollment in enrollments:
            if enrollment.student_id in existing_student_ids:
                continue
            db.add(AttendanceRecord(
                attendance_session_id=session.id,
                class_section_id=session.class_section_id,
                student_id=enrollment.student_id,
                attendance_status=AttendanceStatus.ABSENT,
                attendance_source=AttendanceSource.SYSTEM,
            ))

    @staticmethod
    def _round_windows(
        session: AttendanceSession,
    ) -> Dict[AttendanceRoundType, tuple[datetime, datetime]]:
        duration = session.scheduled_end_at - session.scheduled_start_at
        configured_minutes = settings.ATTENDANCE_ROUND_WINDOW_MINUTES
        if configured_minutes <= 0 or duration.total_seconds() <= 0:
            raise HTTPException(
                status_code=500,
                detail="Cấu hình cửa sổ điểm danh không hợp lệ.",
            )
        check_in_minutes = max(
            configured_minutes,
            session.late_after_minutes + configured_minutes,
        )
        check_in_window = min(timedelta(minutes=check_in_minutes), duration / 2)
        check_out_window = min(timedelta(minutes=configured_minutes), duration / 2)
        return {
            AttendanceRoundType.CHECK_IN: (
                session.scheduled_start_at,
                session.scheduled_start_at + check_in_window,
            ),
            AttendanceRoundType.CHECK_OUT: (
                session.scheduled_end_at - check_out_window,
                session.scheduled_end_at,
            ),
        }

    @classmethod
    def _round_for_time(
        cls, session: AttendanceSession, now: datetime
    ) -> AttendanceRoundType | None:
        windows = cls._round_windows(session)
        check_in_start, check_in_end = windows[AttendanceRoundType.CHECK_IN]
        check_out_start, check_out_end = windows[AttendanceRoundType.CHECK_OUT]
        if check_in_start <= now <= check_in_end:
            return AttendanceRoundType.CHECK_IN
        if check_out_start <= now <= check_out_end:
            return AttendanceRoundType.CHECK_OUT
        return None

    @staticmethod
    def _round_record_is_complete(record: AttendanceRoundRecord | None) -> bool:
        return bool(
            record
            and record.marked_at
            and record.attendance_status in (
                AttendanceStatus.PRESENT,
                AttendanceStatus.LATE,
            )
        )

    @classmethod
    def _require_valid_check_in_for_checkout(
        cls,
        round_type: AttendanceRoundType,
        check_in_record: AttendanceRoundRecord | None,
    ) -> None:
        if (
            round_type == AttendanceRoundType.CHECK_OUT
            and not cls._round_record_is_complete(check_in_record)
        ):
            raise HTTPException(
                status_code=409,
                detail="Chưa có lượt CHECK_IN hợp lệ cho phiên này; không thể CHECK_OUT.",
            )

    @classmethod
    def _attendance_progress_state(
        cls,
        session: AttendanceSession,
        by_round: Dict[AttendanceRoundType, AttendanceRoundRecord],
        now: datetime,
    ) -> tuple[str, AttendanceRoundType | None]:
        check_in = by_round.get(AttendanceRoundType.CHECK_IN)
        check_out = by_round.get(AttendanceRoundType.CHECK_OUT)
        check_in_complete = cls._round_record_is_complete(check_in)
        check_out_complete = cls._round_record_is_complete(check_out)
        if check_in_complete and check_out_complete:
            return "ALL_ROUNDS_COMPLETED", None
        if check_in and not check_in_complete:
            return "CHECK_IN_WINDOW_CLOSED", None
        if check_out and not check_out_complete:
            return "CHECK_OUT_WINDOW_CLOSED", None

        check_in_start, check_in_end = cls._round_windows(session)[
            AttendanceRoundType.CHECK_IN
        ]
        check_out_start, check_out_end = cls._round_windows(session)[
            AttendanceRoundType.CHECK_OUT
        ]
        if not check_in_complete:
            if now < check_in_start:
                return "WAITING_FOR_CHECK_IN", None
            if now <= check_in_end:
                return "READY_FOR_CHECK_IN", AttendanceRoundType.CHECK_IN
            return "CHECK_IN_WINDOW_CLOSED", None
        if now < check_out_start:
            return "WAITING_FOR_CHECK_OUT", None
        if now <= check_out_end:
            return "READY_FOR_CHECK_OUT", AttendanceRoundType.CHECK_OUT
        return "CHECK_OUT_WINDOW_CLOSED", None

    @classmethod
    def _round_results_payload(
        cls, by_round: Dict[AttendanceRoundType, AttendanceRoundRecord]
    ) -> Dict[str, Dict[str, Any]]:
        return {
            round_type.value: {
                "completed": cls._round_record_is_complete(by_round.get(round_type)),
                "attendance_status": (
                    by_round[round_type].attendance_status.value
                    if round_type in by_round
                    else None
                ),
                "marked_at": (
                    by_round[round_type].marked_at.isoformat()
                    if round_type in by_round and by_round[round_type].marked_at
                    else None
                ),
            }
            for round_type in AttendanceRoundType
        }

    @staticmethod
    def _attendance_status_for_round(
        session: AttendanceSession,
        round_type: AttendanceRoundType,
        now: datetime,
    ) -> AttendanceStatus:
        late_at = session.scheduled_start_at + timedelta(minutes=session.late_after_minutes)
        if round_type == AttendanceRoundType.CHECK_OUT or now <= late_at:
            return AttendanceStatus.PRESENT
        return AttendanceStatus.LATE

    @staticmethod
    def _update_session_summary(
        db: Session,
        session: AttendanceSession,
        student_id: int,
        aggregate: AttendanceRecord,
        finalized: bool,
    ) -> None:
        if aggregate.attendance_source == AttendanceSource.MANUAL:
            return
        round_records = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session.id,
            AttendanceRoundRecord.student_id == student_id,
        ).all()
        by_round = {record.round_type: record for record in round_records}
        check_in = by_round.get(AttendanceRoundType.CHECK_IN)
        check_out = by_round.get(AttendanceRoundType.CHECK_OUT)
        if check_in is None or check_out is None:
            aggregate.attendance_status = (
                AttendanceStatus.ABSENT
                if finalized and check_in is None and check_out is None
                else AttendanceStatus.NEEDS_REVIEW
            )
        elif (
            check_in.attendance_status == AttendanceStatus.ABSENT
            and check_out.attendance_status == AttendanceStatus.ABSENT
        ):
            aggregate.attendance_status = AttendanceStatus.ABSENT
        elif AttendanceStatus.ABSENT in (
            check_in.attendance_status,
            check_out.attendance_status,
        ):
            aggregate.attendance_status = AttendanceStatus.NEEDS_REVIEW
        elif (
            check_in.attendance_status == AttendanceStatus.EXCUSED
            and check_out.attendance_status == AttendanceStatus.EXCUSED
        ):
            aggregate.attendance_status = AttendanceStatus.EXCUSED
        elif AttendanceStatus.EXCUSED in (
            check_in.attendance_status,
            check_out.attendance_status,
        ):
            aggregate.attendance_status = AttendanceStatus.NEEDS_REVIEW
        elif AttendanceStatus.NEEDS_REVIEW in (
            check_in.attendance_status,
            check_out.attendance_status,
        ):
            aggregate.attendance_status = AttendanceStatus.NEEDS_REVIEW
        elif AttendanceStatus.LATE in (
            check_in.attendance_status,
            check_out.attendance_status,
        ):
            aggregate.attendance_status = AttendanceStatus.LATE
        else:
            aggregate.attendance_status = AttendanceStatus.PRESENT

        marked_times = [
            record.marked_at
            for record in (check_in, check_out)
            if record and record.marked_at
        ]
        aggregate.marked_at = max(marked_times) if marked_times else None
        aggregate.recognition_status = (
            RecognitionStatus.MATCHED
            if any(record.recognition_status == RecognitionStatus.MATCHED for record in round_records)
            else RecognitionStatus.NOT_ATTEMPTED
        )
        aggregate.attendance_source = (
            AttendanceSource.FACE
            if any(record.attendance_source == AttendanceSource.FACE for record in round_records)
            else AttendanceSource.SYSTEM
        )
        aggregate.updated_by = next(
            (record.updated_by for record in reversed(round_records) if record.updated_by),
            None,
        )
        aggregate.similarity_score = next(
            (
                record.similarity_score
                for record in round_records
                if record.round_type == AttendanceRoundType.CHECK_IN
            ),
            None,
        )

    @classmethod
    def _finalize_session(
        cls,
        db: Session,
        session: AttendanceSession,
        closed_at: datetime,
        reconciled_at: datetime | None = None,
    ) -> None:
        if session.session_status != SessionStatus.OPEN:
            return
        processing_time = reconciled_at or closed_at
        reconciliation_grace = timedelta(
            seconds=max(60, settings.ATTENDANCE_RECONCILE_INTERVAL_SECONDS * 2)
        )
        missing_round_status = (
            AttendanceStatus.NEEDS_REVIEW
            if processing_time - session.scheduled_end_at > reconciliation_grace
            else AttendanceStatus.ABSENT
        )
        cls._ensure_absent_records(db, session)
        enrollments = db.query(Enrollment).filter(
            Enrollment.class_section_id == session.class_section_id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
        ).all()
        for enrollment in enrollments:
            existing_types = {
                round_type
                for (round_type,) in db.query(AttendanceRoundRecord.round_type).filter(
                    AttendanceRoundRecord.attendance_session_id == session.id,
                    AttendanceRoundRecord.student_id == enrollment.student_id,
                ).all()
            }
            for round_type in AttendanceRoundType:
                if round_type in existing_types:
                    continue
                db.add(AttendanceRoundRecord(
                    attendance_session_id=session.id,
                    class_section_id=session.class_section_id,
                    student_id=enrollment.student_id,
                    round_type=round_type,
                    attendance_status=missing_round_status,
                    recognition_status=RecognitionStatus.NOT_ATTEMPTED,
                    attendance_source=AttendanceSource.SYSTEM,
                ))
            aggregate = db.query(AttendanceRecord).filter(
                AttendanceRecord.attendance_session_id == session.id,
                AttendanceRecord.student_id == enrollment.student_id,
            ).with_for_update().first()
            if aggregate:
                cls._update_session_summary(db, session, enrollment.student_id, aggregate, True)
        session.session_status = SessionStatus.CLOSED
        session.closed_at = closed_at

    @classmethod
    def reconcile_expired_sessions(
        cls, db: Session, now: datetime | None = None
    ) -> int:
        reconciliation_time = now or cls._server_now()
        sessions = db.query(AttendanceSession).filter(
            AttendanceSession.session_status == SessionStatus.OPEN,
            AttendanceSession.scheduled_end_at <= reconciliation_time,
        ).order_by(AttendanceSession.id).with_for_update(skip_locked=True).all()
        count = 0
        for session in sessions:
            cls._finalize_session(
                db,
                session,
                session.scheduled_end_at,
                reconciled_at=reconciliation_time,
            )
            count += 1
        if count:
            db.add(AuditLog(
                user_id=None,
                action="ATTENDANCE_SESSIONS_AUTO_CLOSED",
                entity_type="attendance_sessions",
                details={
                    "session_ids": [session.id for session in sessions],
                    "review_required_session_ids": [
                        session.id for session in sessions
                        if reconciliation_time - session.scheduled_end_at
                        > timedelta(
                            seconds=max(
                                60,
                                settings.ATTENDANCE_RECONCILE_INTERVAL_SECONDS * 2,
                            )
                        )
                    ],
                },
            ))
            db.commit()
        return count

    @classmethod
    def _reuse_existing_session(
        cls, db: Session, session: AttendanceSession
    ) -> AttendanceSession:
        if session.session_status == SessionStatus.OPEN:
            return session
        if session.session_status != SessionStatus.SCHEDULED:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Buổi học đã kết thúc hoặc bị hủy; không thể mở lại "
                    f"(trạng thái: {session.session_status.value})."
                ),
            )

        session.session_status = SessionStatus.OPEN
        session.opened_at = session.opened_at or cls._server_now()
        cls._ensure_absent_records(db, session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def _add_recognition_attempt(
        db: Session,
        session: AttendanceSession,
        student_id: int,
        outcome: RecognitionOutcome,
        similarity_score: float | None = None,
    ) -> None:
        db.add(RecognitionAttempt(
            attendance_session_id=session.id,
            class_section_id=session.class_section_id,
            student_id=student_id,
            outcome=outcome,
            similarity_score=similarity_score,
            model_name=f"insightface/{settings.FACE_DETECTION_MODEL}",
            model_version="1.0",
        ))

    @staticmethod
    def open_session(
        db: Session, lecturer_id: int, created_by: int, data: AttendanceSessionCreate
    ) -> AttendanceSession:
        section = db.query(ClassSection).filter(ClassSection.id == data.class_section_id).with_for_update().first()
        if not section:
            raise HTTPException(status_code=404, detail="Lớp học phần không tồn tại.")

        if section.status in [SectionStatus.CANCELLED, SectionStatus.COMPLETED]:
            raise HTTPException(
                status_code=400,
                detail=f"Không thể mở phiên điểm danh cho lớp học phần đã ở trạng thái {section.status.value}."
            )

        if section.lecturer_id != lecturer_id:
            raise HTTPException(
                status_code=403,
                detail="Bạn không có quyền mở phiên điểm danh cho lớp học phần không được phân công."
            )

        if data.schedule_id is not None:
            schedule = db.query(Schedule).filter(
                Schedule.id == data.schedule_id,
                Schedule.class_section_id == section.id,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
            ).first()
            if not schedule:
                raise HTTPException(status_code=400, detail="Lịch học không hợp lệ, không hoạt động hoặc không thuộc lớp học phần.")
            if schedule.weekday != data.session_date.isoweekday():
                raise HTTPException(status_code=400, detail="Ngày phiên không khớp thứ trong lịch học.")
            if data.session_date < schedule.effective_from or (
                schedule.effective_until and data.session_date > schedule.effective_until
            ):
                raise HTTPException(status_code=400, detail="Ngày phiên nằm ngoài thời hạn lịch học.")
            scheduled_start = datetime.combine(data.session_date, schedule.starts_at)
            scheduled_end = datetime.combine(data.session_date, schedule.ends_at)
        else:
            scheduled_start = (
                AttendanceService._local_naive(data.scheduled_start_at)
                if data.scheduled_start_at
                else None
            )
            scheduled_end = (
                AttendanceService._local_naive(data.scheduled_end_at)
                if data.scheduled_end_at
                else None
            )
        if scheduled_start is None or scheduled_end is None or scheduled_end <= scheduled_start:
            raise HTTPException(status_code=400, detail="Thời gian phiên điểm danh không hợp lệ.")

        existing_session = None
        if data.schedule_id is not None:
            existing_session = db.query(AttendanceSession).filter(
                AttendanceSession.schedule_id == data.schedule_id,
                AttendanceSession.session_date == data.session_date,
            ).with_for_update().first()
            if existing_session and existing_session.session_status == SessionStatus.OPEN:
                return existing_session
            if existing_session and existing_session.session_status in (
                SessionStatus.CLOSED,
                SessionStatus.CANCELLED,
            ):
                return AttendanceService._reuse_existing_session(db, existing_session)

        active_session = db.query(AttendanceSession).filter(
            AttendanceSession.class_section_id == data.class_section_id,
            AttendanceSession.session_status == SessionStatus.OPEN
        ).with_for_update().first()
        if active_session and (
            existing_session is None or active_session.id != existing_session.id
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Lớp học phần này đang có một phiên điểm danh mở "
                    f"(mã nội bộ {active_session.id}); hãy xử lý phiên đó trước."
                )
            )

        if existing_session:
            return AttendanceService._reuse_existing_session(db, existing_session)

        for attempt in range(AttendanceService.SESSION_CODE_ATTEMPTS):
            session = AttendanceSession(
                class_section_id=data.class_section_id,
                session_code=AttendanceService._generate_session_code(db),
                schedule_id=data.schedule_id,
                session_date=data.session_date,
                scheduled_start_at=scheduled_start,
                scheduled_end_at=scheduled_end,
                opened_at=AttendanceService._server_now(),
                late_after_minutes=data.late_after_minutes,
                session_status=SessionStatus.OPEN,
                created_by=created_by,
            )
            try:
                db.add(session)
                db.flush()
                AttendanceService._ensure_absent_records(db, session)
                db.commit()
                db.refresh(session)
                return session
            except IntegrityError as error:
                db.rollback()
                if AttendanceService._is_schedule_date_duplicate(error) and data.schedule_id is not None:
                    existing_session = db.query(AttendanceSession).filter(
                        AttendanceSession.schedule_id == data.schedule_id,
                        AttendanceSession.session_date == data.session_date,
                    ).with_for_update().first()
                    if existing_session is None:
                        raise
                    if existing_session.session_status in (
                        SessionStatus.SCHEDULED,
                        SessionStatus.OPEN,
                    ):
                        return AttendanceService._reuse_existing_session(db, existing_session)
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            "Buổi học đã kết thúc hoặc bị hủy; không thể mở lại "
                            f"(trạng thái: {existing_session.session_status.value})."
                        ),
                    ) from error
                if AttendanceService._is_session_code_duplicate(error):
                    if attempt + 1 < AttendanceService.SESSION_CODE_ATTEMPTS:
                        continue
                    raise HTTPException(
                        status_code=503,
                        detail="Không thể tạo mã phiên duy nhất lúc này. Vui lòng thử lại.",
                    ) from error
                raise

        raise HTTPException(
            status_code=503,
            detail="Không thể tạo mã phiên duy nhất lúc này. Vui lòng thử lại.",
        )

    @staticmethod
    def close_session(
        db: Session,
        lecturer_id: int,
        session_id: int,
        actor_user_id: int | None = None,
    ) -> AttendanceSession:
        session = db.query(AttendanceSession).filter(
            AttendanceSession.id == session_id
        ).with_for_update().first()
        if not session:
            raise HTTPException(status_code=404, detail="Phiên điểm danh không tồn tại.")

        if session.class_section.lecturer_id != lecturer_id:
            raise HTTPException(status_code=403, detail="Bạn không có quyền đóng phiên điểm danh của giảng viên khác.")

        if session.session_status != SessionStatus.OPEN:
            return session
        AttendanceService._finalize_session(
            db, session, AttendanceService._server_now()
        )
        db.add(AuditLog(
            user_id=actor_user_id,
            action="ATTENDANCE_SESSION_CLOSED",
            entity_type="attendance_sessions",
            entity_id=str(session.id),
            details={"closed_by_lecturer_id": lecturer_id},
        ))
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_sessions(db: Session, lecturer_id: Optional[int] = None) -> List[Dict[str, Any]]:
        query = (
            db.query(AttendanceSession, ClassSection.section_code, Subject.subject_name, User.full_name)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Lecturer, ClassSection.lecturer_id == Lecturer.id)
            .join(User, Lecturer.user_id == User.id)
        )
        if lecturer_id is not None:
            query = query.filter(ClassSection.lecturer_id == lecturer_id)
        rows = query.order_by(AttendanceSession.id.desc()).all()
        results = []
        for session, section_code, subject_name, lecturer_name in rows:
            counts = dict(
                db.query(AttendanceRecord.attendance_status, func.count(AttendanceRecord.id))
                .filter(AttendanceRecord.attendance_session_id == session.id)
                .group_by(AttendanceRecord.attendance_status)
                .all()
            )
            results.append({
                "id": session.id,
                "session_code": session.session_code,
                "class_section_id": session.class_section_id,
                "section_code": section_code,
                "subject_name": subject_name,
                "lecturer_name": lecturer_name,
                "session_date": session.session_date.isoformat(),
                "scheduled_start_at": session.scheduled_start_at.isoformat(),
                "scheduled_end_at": session.scheduled_end_at.isoformat(),
                "opened_at": session.opened_at.isoformat() if session.opened_at else None,
                "closed_at": session.closed_at.isoformat() if session.closed_at else None,
                "session_status": session.session_status.value,
                "late_after_minutes": session.late_after_minutes,
                "round_windows": {
                    round_type.value: {
                        "opens_at": opens_at.isoformat(),
                        "closes_at": closes_at.isoformat(),
                    }
                    for round_type, (opens_at, closes_at) in AttendanceService._round_windows(session).items()
                },
                "present_count": counts.get(AttendanceStatus.PRESENT, 0),
                "late_count": counts.get(AttendanceStatus.LATE, 0),
                "absent_count": counts.get(AttendanceStatus.ABSENT, 0),
            })
        return results

    @classmethod
    def check_in_by_face(
        cls, db: Session, student_id: int, image_base64: str | None = None,
        session_id: int | None = None, session_code: str | None = None,
        device_info: str = "Web Camera", ip_address: Optional[str] = None,
        challenge_id: str | None = None,
        challenge_frames: list[str] | None = None,
    ) -> Dict[str, Any]:
        now = cls._server_now()

        # 1. Tìm phiên điểm danh và khóa phiên để kiểm tra trạng thái
        session_query = db.query(AttendanceSession)
        if session_code is not None:
            session_query = session_query.filter(AttendanceSession.session_code == session_code)
        elif session_id is not None:
            session_query = session_query.filter(AttendanceSession.id == session_id)
        else:
            raise HTTPException(status_code=400, detail="Cần cung cấp mã phiên điểm danh.")
        session = session_query.with_for_update().first()
        if not session:
            raise HTTPException(status_code=404, detail="Không tìm thấy phiên điểm danh.")

        # Chốt phiên ngay cả khi scheduler chưa chạy tới phiên đã hết hạn.
        if (
            session.session_status == SessionStatus.OPEN
            and now >= session.scheduled_end_at
        ):
            cls._finalize_session(db, session, session.scheduled_end_at, reconciled_at=now)
            db.add(AuditLog(
                user_id=None,
                action="ATTENDANCE_SESSION_AUTO_CLOSED",
                entity_type="attendance_sessions",
                entity_id=str(session.id),
                details={"trigger": "check_in_expiry"},
            ))
            db.commit()
        if session.session_status != SessionStatus.OPEN:
            raise HTTPException(
                status_code=400,
                detail=f"Phiên điểm danh đã kết thúc hoặc bị hủy (Trạng thái: {session.session_status.value}).",
            )

        round_type = cls._round_for_time(session, now)
        if round_type is None:
            windows = cls._round_windows(session)
            check_in_window = windows[AttendanceRoundType.CHECK_IN]
            check_out_window = windows[AttendanceRoundType.CHECK_OUT]
            raise HTTPException(
                status_code=400,
                detail=(
                    "Ngoài cửa sổ điểm danh. Lượt vào: "
                    f"{check_in_window[0]:%H:%M}–{check_in_window[1]:%H:%M}; "
                    "lượt ra: "
                    f"{check_out_window[0]:%H:%M}–{check_out_window[1]:%H:%M}."
                ),
            )

        # 2. Kiểm tra sinh viên có trong lớp học phần không
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ sinh viên.")

        enrollment = db.query(Enrollment).filter(
            Enrollment.class_section_id == session.class_section_id,
            Enrollment.student_id == student_id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED
        ).first()
        if not enrollment:
            raise HTTPException(status_code=403, detail="Bạn không đăng ký lớp học phần này, không thể điểm danh.")

        # 3. Kiểm tra bản ghi tổng hợp và lượt hiện tại
        record = db.query(AttendanceRecord).filter(
            AttendanceRecord.attendance_session_id == session.id,
            AttendanceRecord.student_id == student.id
        ).with_for_update().first()

        # Không cho phép AI ghi đè bản ghi đã được giảng viên can thiệp thủ công
        if record and record.attendance_source == AttendanceSource.MANUAL:
            raise HTTPException(
                status_code=400,
                detail="Bản ghi điểm danh của bạn đã được giảng viên điều chỉnh thủ công, không thể ghi đè bằng nhận diện khuôn mặt."
            )

        round_record = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session.id,
            AttendanceRoundRecord.student_id == student.id,
            AttendanceRoundRecord.round_type == round_type,
        ).with_for_update().first()
        check_in_record = None
        if round_type == AttendanceRoundType.CHECK_OUT:
            check_in_record = db.query(AttendanceRoundRecord).filter(
                AttendanceRoundRecord.attendance_session_id == session.id,
                AttendanceRoundRecord.student_id == student.id,
                AttendanceRoundRecord.round_type == AttendanceRoundType.CHECK_IN,
            ).with_for_update().first()
            cls._require_valid_check_in_for_checkout(round_type, check_in_record)
        if round_record:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Bạn đã hoàn tất lượt {round_type.value} lúc "
                    f"{(round_record.marked_at or round_record.created_at).strftime('%H:%M:%S')}."
                ),
            )

        if not challenge_id or challenge_frames is None or len(challenge_frames) != 3:
            raise HTTPException(
                status_code=400,
                detail="Cần challenge PAD hợp lệ với đủ ba khung hình.",
            )
        challenge_actions = face_challenge_service.consume(
            db,
            challenge_id,
            student.user_id,
            "ATTENDANCE",
            attendance_session_id=session.id,
            round_type=round_type.value,
        )
        if len(challenge_actions) != 3 or set(challenge_actions) != {
            "FRONTAL", "LEFT", "RIGHT"
        }:
            raise HTTPException(status_code=409, detail="Challenge điểm danh không hợp lệ.")

        round_record = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session.id,
            AttendanceRoundRecord.student_id == student.id,
            AttendanceRoundRecord.round_type == round_type,
        ).with_for_update().first()
        if round_record:
            raise HTTPException(
                status_code=409,
                detail=f"Bạn đã hoàn tất lượt {round_type.value}; không thể ghi nhận trùng.",
            )

        # 4. Kiểm tra hồ sơ khuôn mặt của sinh viên
        face_profile = db.query(FaceProfile).filter(
            FaceProfile.student_id == student.id,
            FaceProfile.profile_status == FaceProfileStatus.ACTIVE,
        ).first()
        if not face_profile:
            raise HTTPException(
                status_code=400,
                detail="Bạn chưa đăng ký dữ liệu khuôn mặt hoặc hồ sơ chưa được kích hoạt. Vui lòng vào mục 'Đăng ký khuôn mặt' để cập nhật."
            )

        # 5. Verify the complete server-issued action sequence and run PAD on every frame.
        pose_labels = {"FRONTAL": "trực diện", "LEFT": "trái", "RIGHT": "phải"}
        frontal_face = None
        frontal_image = None
        for expected_pose, frame_base64 in zip(
            challenge_actions, challenge_frames, strict=True
        ):
            image = face_service.decode_base64_image(frame_base64)
            detected_faces = detector.detect_faces(image)
            face_check = security_guard.check_single_face(len(detected_faces))
            if not face_check["valid"]:
                cls._add_recognition_attempt(
                    db, session, student.id, RecognitionOutcome.QUALITY_REJECTED
                )
                db.commit()
                raise HTTPException(status_code=400, detail=face_check["reason"])

            target_face = detected_faces[0]
            quality = quality_analyzer.evaluate(
                image, target_face["bbox"], target_face.get("kps")
            )
            if not quality["passed"]:
                cls._add_recognition_attempt(
                    db, session, student.id, RecognitionOutcome.QUALITY_REJECTED
                )
                db.commit()
                raise HTTPException(
                    status_code=400,
                    detail=f"Chất lượng ảnh không đạt: {quality['error_message']}",
                )
            if quality["pose"]["pose_type"] != expected_pose:
                cls._add_recognition_attempt(
                    db, session, student.id, RecognitionOutcome.QUALITY_REJECTED
                )
                db.commit()
                raise HTTPException(
                    status_code=400,
                    detail=f"Challenge yêu cầu nhìn {pose_labels[expected_pose]}.",
                )
            pad_result = security_guard.check_presentation_attack(
                image, target_face["bbox"]
            )
            if not pad_result["available"] or not pad_result["is_live"]:
                cls._add_recognition_attempt(
                    db, session, student.id, RecognitionOutcome.ERROR
                )
                db.commit()
                raise HTTPException(
                    status_code=503 if not pad_result["available"] else 400,
                    detail=f"Điểm danh bị từ chối: {pad_result['reason']}",
                )
            if expected_pose == "FRONTAL":
                frontal_face = target_face
                frontal_image = image

        if frontal_face is None or frontal_image is None:
            raise HTTPException(status_code=400, detail="Challenge thiếu khung hình trực diện.")

        # 6. Trích xuất query embedding from the front-facing challenge frame.
        query_embedding = embedding_extractor.extract_from_raw_face(
            frontal_face.get("raw_face")
        )

        # 7. Giải mã template sinh trắc học đã lưu an toàn
        stored_embedding = decrypt_face_embedding(face_profile.encrypted_template)

        # 8. Tính Cosine similarity
        match_result = face_recognizer.compare_templates(query_embedding, stored_embedding)
        similarity = match_result["similarity_score"]

        # 9. Đánh giá kết quả nhận diện
        if not match_result["is_match"]:
            cls._add_recognition_attempt(
                db, session, student.id, RecognitionOutcome.NO_MATCH, similarity
            )
            db.commit()
            raise HTTPException(
                status_code=400,
                detail=f"Nhận diện không khớp! Điểm tương đồng {similarity:.2f} chưa đạt ngưỡng yêu cầu ({match_result['threshold']:.2f})."
            )

        session = db.query(AttendanceSession).filter(
            AttendanceSession.id == session.id
        ).with_for_update().first()
        if not session or session.session_status != SessionStatus.OPEN:
            raise HTTPException(
                status_code=409,
                detail="Phiên điểm danh đã đóng trong khi khuôn mặt đang được xác thực.",
            )
        marked_at = cls._server_now()
        if cls._round_for_time(session, marked_at) != round_type:
            raise HTTPException(
                status_code=400,
                detail=f"Cửa sổ {round_type.value} đã đóng trong khi khuôn mặt đang được xác thực.",
            )

        round_record = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session.id,
            AttendanceRoundRecord.student_id == student.id,
            AttendanceRoundRecord.round_type == round_type,
        ).with_for_update().first()
        if round_record:
            raise HTTPException(
                status_code=409,
                detail=f"Lượt {round_type.value} đã được ghi nhận trong một yêu cầu khác.",
            )
        if round_type == AttendanceRoundType.CHECK_OUT:
            check_in_record = db.query(AttendanceRoundRecord).filter(
                AttendanceRoundRecord.attendance_session_id == session.id,
                AttendanceRoundRecord.student_id == student.id,
                AttendanceRoundRecord.round_type == AttendanceRoundType.CHECK_IN,
            ).with_for_update().first()
            cls._require_valid_check_in_for_checkout(round_type, check_in_record)

        record = db.query(AttendanceRecord).filter(
            AttendanceRecord.attendance_session_id == session.id,
            AttendanceRecord.student_id == student.id,
        ).with_for_update().first()
        if record and record.attendance_source == AttendanceSource.MANUAL:
            raise HTTPException(
                status_code=400,
                detail="Bản ghi điểm danh của bạn đã được giảng viên điều chỉnh thủ công, không thể ghi đè bằng nhận diện khuôn mặt.",
            )

        # 10. Xác định trạng thái PRESENT hoặc LATE theo thời gian ân hạn (Grace Period)
        new_status = cls._attendance_status_for_round(
            session,
            round_type,
            marked_at,
        )
        if record is None:
            record = AttendanceRecord(
                attendance_session_id=session.id,
                class_section_id=session.class_section_id,
                student_id=student.id,
                attendance_status=AttendanceStatus.NEEDS_REVIEW,
                attendance_source=AttendanceSource.SYSTEM,
            )
            db.add(record)
            db.flush()
        db.add(AttendanceRoundRecord(
            attendance_session_id=session.id,
            class_section_id=session.class_section_id,
            student_id=student.id,
            round_type=round_type,
            attendance_status=new_status,
            marked_at=marked_at,
            updated_by=student.user_id,
            recognition_status=RecognitionStatus.MATCHED,
            similarity_score=similarity,
            attendance_source=AttendanceSource.FACE,
        ))
        try:
            db.flush()
        except IntegrityError as error:
            db.rollback()
            error_text = str(error.orig).lower()
            if (
                "uq_attendance_round_session_student_type" in error_text
                or (
                    "attendance_round_records.attendance_session_id" in error_text
                    and "attendance_round_records.student_id" in error_text
                    and "attendance_round_records.round_type" in error_text
                )
            ):
                raise HTTPException(
                    status_code=409,
                    detail=f"Lượt {round_type.value} đã được ghi nhận trong một yêu cầu khác.",
                ) from error
            raise
        cls._update_session_summary(
            db, session, student.id, record, finalized=False
        )

        # Ghi nhận nỗ lực nhận diện thành công
        cls._add_recognition_attempt(db, session, student.id, RecognitionOutcome.MATCHED, similarity)

        db.commit()

        status_vi = "Có mặt đúng giờ" if new_status == AttendanceStatus.PRESENT else "Đi muộn"
        round_records = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session.id,
            AttendanceRoundRecord.student_id == student.id,
        ).all()
        by_round = {item.round_type: item for item in round_records}
        attendance_state, _ = cls._attendance_progress_state(
            session, by_round, cls._server_now()
        )
        return {
            "success": True,
            "attendance_status": new_status.value,
            "round_type": round_type.value,
            "attendance_state": attendance_state,
            "rounds": cls._round_results_payload(by_round),
            "session_attendance_status": record.attendance_status.value,
            "student_id": student.id,
            "student_code": student.student_code,
            "similarity_score": similarity,
            "message": f"Điểm danh thành công: {status_vi}! (Điểm tương đồng: {similarity:.2f})",
            "marked_at": marked_at
        }

    @staticmethod
    def adjust_attendance(
        db: Session,
        lecturer_user_id: int,
        data: AttendanceAdjustmentCreate,
        lecturer_id: Optional[int] = None,
    ) -> AttendanceRecord:
        record = db.query(AttendanceRecord).filter(AttendanceRecord.id == data.attendance_record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="Bản ghi điểm danh không tồn tại.")
        if lecturer_id is not None and record.attendance_session.class_section.lecturer_id != lecturer_id:
            raise HTTPException(status_code=403, detail="Bạn không có quyền điều chỉnh phiên điểm danh của giảng viên khác.")

        new_status_enum = AttendanceStatus(data.new_status)
        round_record = None
        if data.round_type is not None:
            round_type = AttendanceRoundType(data.round_type)
            round_record = db.query(AttendanceRoundRecord).filter(
                AttendanceRoundRecord.attendance_session_id == record.attendance_session_id,
                AttendanceRoundRecord.student_id == record.student_id,
                AttendanceRoundRecord.round_type == round_type,
            ).with_for_update().first()
            prev_status = (
                round_record.attendance_status
                if round_record
                else AttendanceStatus.ABSENT
            )
            if prev_status == new_status_enum:
                raise HTTPException(status_code=400, detail="Trạng thái lượt mới phải khác trạng thái hiện tại.")
        else:
            prev_status = record.attendance_status
            if prev_status == new_status_enum:
                raise HTTPException(status_code=400, detail="Trạng thái mới phải khác trạng thái hiện tại.")

        adjustment = AttendanceAdjustment(
            attendance_record_id=record.id,
            changed_by=lecturer_user_id,
            old_status=prev_status,
            new_status=new_status_enum,
            reason=data.reason,
            round_type=round_type if data.round_type is not None else None,
        )
        db.add(adjustment)

        if data.round_type is not None:
            if round_record is None:
                round_record = AttendanceRoundRecord(
                    attendance_session_id=record.attendance_session_id,
                    class_section_id=record.class_section_id,
                    student_id=record.student_id,
                    round_type=round_type,
                    attendance_status=new_status_enum,
                    recognition_status=RecognitionStatus.MANUAL,
                    attendance_source=AttendanceSource.MANUAL,
                    updated_by=lecturer_user_id,
                    marked_at=(
                        AttendanceService._server_now()
                        if new_status_enum in (AttendanceStatus.PRESENT, AttendanceStatus.LATE)
                        else None
                    ),
                )
                db.add(round_record)
            else:
                round_record.attendance_status = new_status_enum
                round_record.recognition_status = RecognitionStatus.MANUAL
                round_record.attendance_source = AttendanceSource.MANUAL
                round_record.updated_by = lecturer_user_id
                if new_status_enum in (AttendanceStatus.PRESENT, AttendanceStatus.LATE):
                    round_record.marked_at = round_record.marked_at or AttendanceService._server_now()
            db.flush()
            record.attendance_source = AttendanceSource.SYSTEM
            AttendanceService._update_session_summary(
                db,
                record.attendance_session,
                record.student_id,
                record,
                finalized=record.attendance_session.session_status == SessionStatus.CLOSED,
            )
        else:
            record.attendance_status = new_status_enum
            record.attendance_source = AttendanceSource.MANUAL
            record.recognition_status = RecognitionStatus.MANUAL
            record.updated_by = lecturer_user_id
            if new_status_enum in [AttendanceStatus.PRESENT, AttendanceStatus.LATE] and record.marked_at is None:
                record.marked_at = AttendanceService._server_now()

        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_session_records(db: Session, session_id: int, lecturer_id: Optional[int] = None) -> List[Dict[str, Any]]:
        session = db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Phiên điểm danh không tồn tại.")
        if lecturer_id is not None and session.class_section.lecturer_id != lecturer_id:
            raise HTTPException(status_code=403, detail="Bạn không có quyền xem phiên điểm danh của giảng viên khác.")
        records = (
            db.query(AttendanceRecord, Student, User)
            .join(Student, AttendanceRecord.student_id == Student.id)
            .join(User, Student.user_id == User.id)
            .filter(AttendanceRecord.attendance_session_id == session_id)
            .all()
        )
        round_records = db.query(AttendanceRoundRecord).filter(
            AttendanceRoundRecord.attendance_session_id == session_id
        ).order_by(AttendanceRoundRecord.student_id, AttendanceRoundRecord.round_type).all()
        rounds_by_student: Dict[int, List[Dict[str, Any]]] = {}
        for round_record in round_records:
            rounds_by_student.setdefault(round_record.student_id, []).append({
                "round_type": round_record.round_type.value,
                "attendance_status": round_record.attendance_status.value,
                "marked_at": round_record.marked_at,
                "recognition_status": round_record.recognition_status.value,
                "attendance_source": round_record.attendance_source.value,
                "similarity_score": (
                    float(round_record.similarity_score)
                    if round_record.similarity_score is not None
                    else None
                ),
            })
        results = []
        for rec, st, u in records:
            results.append({
                "id": rec.id,
                "attendance_session_id": rec.attendance_session_id,
                "session_code": session.session_code,
                "student_id": st.id,
                "student_code": st.student_code,
                "student_name": u.full_name,
                "attendance_status": rec.attendance_status.value,
                "marked_at": rec.marked_at,
                "recognition_status": rec.recognition_status.value,
                "similarity_score": float(rec.similarity_score) if rec.similarity_score is not None else None,
                "attendance_source": rec.attendance_source.value,
                "rounds": rounds_by_student.get(st.id, []),
                "created_at": rec.created_at,
                "updated_at": rec.updated_at
            })
        return results

    @staticmethod
    def get_student_history(db: Session, student_id: int) -> List[Dict[str, Any]]:
        rows = (
            db.query(AttendanceRecord, AttendanceSession, ClassSection.section_code, Subject.subject_name)
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .filter(AttendanceRecord.student_id == student_id)
            .filter(AttendanceSession.session_status == SessionStatus.CLOSED)
            .order_by(AttendanceSession.session_date.desc(), AttendanceSession.scheduled_start_at.desc())
            .all()
        )
        history = []
        for record, session, section_code, subject_name in rows:
            round_records = db.query(AttendanceRoundRecord).filter(
                AttendanceRoundRecord.attendance_session_id == session.id,
                AttendanceRoundRecord.student_id == student_id,
            ).order_by(AttendanceRoundRecord.round_type).all()
            history.append({
                "id": record.id,
                "attendance_session_id": record.attendance_session_id,
                "session_code": session.session_code,
                "student_id": record.student_id,
                "section_code": section_code,
                "subject_name": subject_name,
                "session_date": session.session_date.isoformat(),
                "attendance_status": record.attendance_status.value,
                "marked_at": record.marked_at.isoformat() if record.marked_at else None,
                "recognition_status": record.recognition_status.value,
                "similarity_score": float(record.similarity_score) if record.similarity_score is not None else None,
                "attendance_source": record.attendance_source.value,
                "rounds": [
                    {
                        "round_type": round_record.round_type.value,
                        "attendance_status": round_record.attendance_status.value,
                        "marked_at": (
                            round_record.marked_at.isoformat()
                            if round_record.marked_at
                            else None
                        ),
                        "attendance_source": round_record.attendance_source.value,
                    }
                    for round_record in round_records
                ],
                "created_at": record.created_at.isoformat(),
                "updated_at": record.updated_at.isoformat(),
            })
        return history

attendance_service = AttendanceService()
