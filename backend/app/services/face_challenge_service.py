import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.app.ai.face_security import security_guard
from backend.app.core.config import settings
from backend.app.models.attendance_session import AttendanceSession
from backend.app.models.face_challenge import FaceChallenge


CHALLENGE_ACTIONS = ("FRONTAL", "LEFT", "RIGHT")


class FaceChallengeService:
    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @classmethod
    def issue(
        cls,
        db: Session,
        user_id: int,
        purpose: str,
        attendance_session: AttendanceSession | None = None,
        round_type: str | None = None,
    ) -> dict[str, Any]:
        pad_status = security_guard.pad_status()
        if not pad_status["available"]:
            raise HTTPException(
                status_code=503,
                detail=f"PAD chưa sẵn sàng: {pad_status['reason']}",
            )
        if purpose not in ("REGISTRATION", "ATTENDANCE"):
            raise ValueError(f"Unsupported face challenge purpose: {purpose}")
        if purpose == "ATTENDANCE" and (
            attendance_session is None or round_type not in ("CHECK_IN", "CHECK_OUT")
        ):
            raise ValueError("Attendance challenges require a session and round.")

        now = cls._now()
        ttl_seconds = min(max(settings.PAD_CHALLENGE_TTL_SECONDS, 15), 180)
        actions = list(CHALLENGE_ACTIONS)
        secrets.SystemRandom().shuffle(actions)
        challenge = FaceChallenge(
            challenge_id=str(uuid.uuid4()),
            user_id=user_id,
            purpose=purpose,
            attendance_session_id=attendance_session.id if attendance_session else None,
            round_type=round_type,
            actions=actions,
            issued_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
        db.add(challenge)
        db.commit()
        return {
            "challenge_id": challenge.challenge_id,
            "purpose": purpose,
            "actions": actions,
            "expires_at": challenge.expires_at.isoformat(),
            "ttl_seconds": ttl_seconds,
            "model": pad_status["model"],
            "evaluation_status": pad_status["evaluation_status"],
        }

    @classmethod
    def consume(
        cls,
        db: Session,
        challenge_id: str,
        user_id: int,
        purpose: str,
        attendance_session_id: int | None = None,
        round_type: str | None = None,
    ) -> list[str]:
        challenge = (
            db.query(FaceChallenge)
            .filter(FaceChallenge.challenge_id == challenge_id)
            .with_for_update()
            .first()
        )
        if not challenge:
            raise HTTPException(status_code=400, detail="Challenge không tồn tại hoặc đã hết hạn.")
        if challenge.consumed_at is not None:
            raise HTTPException(status_code=409, detail="Challenge đã được sử dụng; hãy yêu cầu challenge mới.")
        if challenge.expires_at <= cls._now():
            challenge.consumed_at = cls._now()
            db.commit()
            raise HTTPException(status_code=400, detail="Challenge đã hết hạn; hãy yêu cầu challenge mới.")
        if (
            challenge.user_id != user_id
            or challenge.purpose != purpose
            or challenge.attendance_session_id != attendance_session_id
            or challenge.round_type != round_type
        ):
            raise HTTPException(
                status_code=403,
                detail="Challenge không thuộc tài khoản, mục đích, phiên hoặc lượt điểm danh này.",
            )
        challenge.consumed_at = cls._now()
        actions = list(challenge.actions)
        db.commit()
        return actions


face_challenge_service = FaceChallengeService()
