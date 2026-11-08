from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.attendance_adjustment import AttendanceAdjustment
from backend.app.models.attendance_record import (
    AttendanceRecord,
    AttendanceSource,
    AttendanceStatus,
    RecognitionStatus,
)
from backend.app.models.attendance_round_record import (
    AttendanceRoundRecord,
    AttendanceRoundType,
)
from backend.app.models.attendance_review_request import (
    AttendanceReviewRequest,
    AttendanceReviewStatus,
)
from backend.app.models.attendance_session import AttendanceSession
from backend.app.models.audit_log import AuditLog
from backend.app.models.class_section import ClassSection
from backend.app.models.student import Student
from backend.app.models.subject import Subject
from backend.app.models.user import User
from backend.app.services.attendance_service import AttendanceService
from backend.app.schemas.attendance_review import (
    AttendanceReviewCreate,
    AttendanceReviewDecision,
)


class AttendanceReviewService:
    @staticmethod
    def _now() -> datetime:
        return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)

    @staticmethod
    def create_request(
        db: Session,
        student: Student,
        data: AttendanceReviewCreate,
    ) -> dict[str, Any]:
        record = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.id == data.attendance_record_id)
            .with_for_update()
            .first()
        )
        if not record or record.student_id != student.id:
            raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi điểm danh của bạn.")
        if data.round_type:
            round_type = AttendanceRoundType(data.round_type)
            round_record = db.query(AttendanceRoundRecord.id).filter(
                AttendanceRoundRecord.attendance_session_id == record.attendance_session_id,
                AttendanceRoundRecord.student_id == student.id,
                AttendanceRoundRecord.round_type == round_type,
            ).first()
            if not round_record:
                raise HTTPException(status_code=400, detail="Lượt điểm danh này chưa có kết quả để xem xét.")
        else:
            round_type = None

        pending_key = f"{record.id}:{round_type.value if round_type else 'SESSION'}"
        request = AttendanceReviewRequest(
            attendance_record_id=record.id,
            student_id=student.id,
            round_type=round_type,
            reason=data.reason.strip(),
            request_status=AttendanceReviewStatus.PENDING,
            pending_key=pending_key,
        )
        db.add(request)
        db.add(AuditLog(
            user_id=student.user_id,
            action="ATTENDANCE_REVIEW_REQUESTED",
            entity_type="attendance_review_requests",
            details={
                "attendance_record_id": record.id,
                "round_type": round_type.value if round_type else None,
            },
        ))
        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            duplicate = db.query(AttendanceReviewRequest.id).filter(
                AttendanceReviewRequest.pending_key == pending_key
            ).first()
            if duplicate:
                raise HTTPException(
                    status_code=409,
                    detail="Đã có đề nghị đang chờ xử lý cho bản ghi và lượt này.",
                ) from error
            raise
        db.refresh(request)
        return AttendanceReviewService._serialize(request, record)

    @staticmethod
    def get_requests(
        db: Session,
        student_id: int | None = None,
        lecturer_id: int | None = None,
    ) -> list[dict[str, Any]]:
        query = (
            db.query(
                AttendanceReviewRequest,
                AttendanceRecord,
                AttendanceSession,
                ClassSection,
                Subject,
                Student,
                User,
            )
            .join(
                AttendanceRecord,
                AttendanceReviewRequest.attendance_record_id == AttendanceRecord.id,
            )
            .join(
                AttendanceSession,
                AttendanceRecord.attendance_session_id == AttendanceSession.id,
            )
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Student, AttendanceReviewRequest.student_id == Student.id)
            .join(User, Student.user_id == User.id)
        )
        if student_id is not None:
            query = query.filter(AttendanceReviewRequest.student_id == student_id)
        if lecturer_id is not None:
            query = query.filter(ClassSection.lecturer_id == lecturer_id)

        results = []
        for request, record, session, section, subject, student, user in query.order_by(
            AttendanceReviewRequest.created_at.desc()
        ).all():
            result = AttendanceReviewService._serialize(request, record)
            result.update({
                "session_code": session.session_code,
                "section_code": section.section_code,
                "subject_name": subject.subject_name,
                "session_date": session.session_date.isoformat(),
                "student_code": student.student_code,
                "student_name": user.full_name,
            })
            results.append(result)
        return results

    @staticmethod
    def decide(
        db: Session,
        request_id: int,
        actor: User,
        data: AttendanceReviewDecision,
        lecturer_id: int | None = None,
    ) -> dict[str, Any]:
        request = (
            db.query(AttendanceReviewRequest)
            .filter(AttendanceReviewRequest.id == request_id)
            .with_for_update()
            .first()
        )
        if not request:
            raise HTTPException(status_code=404, detail="Không tìm thấy đề nghị xem xét.")
        if request.request_status != AttendanceReviewStatus.PENDING:
            raise HTTPException(status_code=409, detail="Đề nghị này đã được xử lý.")

        record = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.id == request.attendance_record_id)
            .with_for_update()
            .first()
        )
        if not record:
            raise HTTPException(status_code=409, detail="Bản ghi điểm danh không còn tồn tại.")
        session = db.query(AttendanceSession).filter(
            AttendanceSession.id == record.attendance_session_id
        ).with_for_update().first()
        if not session:
            raise HTTPException(status_code=409, detail="Phiên điểm danh không còn tồn tại.")
        if lecturer_id is not None and session.class_section.lecturer_id != lecturer_id:
            raise HTTPException(status_code=403, detail="Bạn không có quyền xử lý đề nghị của lớp này.")

        round_type = request.round_type
        round_record = None
        if round_type:
            round_record = db.query(AttendanceRoundRecord).filter(
                AttendanceRoundRecord.attendance_session_id == record.attendance_session_id,
                AttendanceRoundRecord.student_id == record.student_id,
                AttendanceRoundRecord.round_type == round_type,
            ).with_for_update().first()
            old_status = (
                round_record.attendance_status
                if round_record else AttendanceStatus.ABSENT
            )
        else:
            old_status = record.attendance_status

        new_status = old_status
        if data.request_status == "ACCEPTED":
            if data.new_status is None:
                raise HTTPException(status_code=400, detail="Cần chọn trạng thái điểm danh mới khi chấp nhận.")
            new_status = AttendanceStatus(data.new_status)
            if new_status == old_status:
                raise HTTPException(status_code=400, detail="Trạng thái mới phải khác trạng thái hiện tại.")
            if round_type:
                if round_record is None:
                    round_record = AttendanceRoundRecord(
                        attendance_session_id=record.attendance_session_id,
                        class_section_id=record.class_section_id,
                        student_id=record.student_id,
                        round_type=round_type,
                        attendance_status=new_status,
                    )
                    db.add(round_record)
                round_record.attendance_status = new_status
                round_record.recognition_status = RecognitionStatus.MANUAL
                round_record.attendance_source = AttendanceSource.MANUAL
                round_record.updated_by = actor.user_id
                round_record.marked_at = (
                    round_record.marked_at or AttendanceReviewService._now()
                    if new_status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE)
                    else None
                )
                db.add(AttendanceAdjustment(
                    attendance_record_id=record.id,
                    changed_by=actor.user_id,
                    old_status=old_status,
                    new_status=new_status,
                    reason=f"Đề nghị #{request.id}: {data.response.strip()}",
                    round_type=round_type,
                ))
                db.flush()
                AttendanceService._update_session_summary(
                    db,
                    session,
                    record.student_id,
                    record,
                    finalized=session.closed_at is not None,
                )
            else:
                record.attendance_status = new_status
                record.attendance_source = AttendanceSource.MANUAL
                record.recognition_status = RecognitionStatus.MANUAL
                record.updated_by = actor.user_id
                record.marked_at = (
                    record.marked_at or AttendanceReviewService._now()
                    if new_status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE)
                    else None
                )
                db.add(AttendanceAdjustment(
                    attendance_record_id=record.id,
                    changed_by=actor.user_id,
                    old_status=old_status,
                    new_status=new_status,
                    reason=f"Đề nghị #{request.id}: {data.response.strip()}",
                ))

        request.request_status = AttendanceReviewStatus(data.request_status)
        request.pending_key = None
        request.response = data.response.strip()
        request.reviewed_by = actor.user_id
        request.reviewed_at = AttendanceReviewService._now()
        request.before_status = old_status
        request.after_status = new_status
        db.add(AuditLog(
            user_id=actor.user_id,
            action=f"ATTENDANCE_REVIEW_{request.request_status.value}",
            entity_type="attendance_review_requests",
            entity_id=str(request.id),
            details={
                "attendance_record_id": record.id,
                "round_type": round_type.value if round_type else None,
                "before_status": old_status.value,
                "after_status": new_status.value,
            },
        ))
        db.commit()
        db.refresh(request)
        return AttendanceReviewService._serialize(request, record)

    @staticmethod
    def _serialize(
        request: AttendanceReviewRequest,
        record: AttendanceRecord,
    ) -> dict[str, Any]:
        return {
            "id": request.id,
            "attendance_record_id": record.id,
            "round_type": request.round_type.value if request.round_type else None,
            "reason": request.reason,
            "request_status": request.request_status.value,
            "response": request.response,
            "before_status": request.before_status.value if request.before_status else None,
            "after_status": request.after_status.value if request.after_status else None,
            "current_status": record.attendance_status.value,
            "created_at": request.created_at.isoformat() if request.created_at else None,
            "reviewed_at": request.reviewed_at.isoformat() if request.reviewed_at else None,
        }


attendance_review_service = AttendanceReviewService()
