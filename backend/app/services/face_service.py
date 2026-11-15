import base64
import time as time_module
import cv2
import numpy as np
from datetime import datetime
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from backend.app.core.config import settings
from backend.app.core.security import encrypt_face_embedding, verify_password
from backend.app.models.student import Student
from backend.app.models.user import User
from backend.app.models.face_profile import FaceProfile, FaceProfileStatus
from backend.app.models.audit_log import AuditLog
from backend.app.models.class_section import ClassSection
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.ai.face_detector import detector
from backend.app.ai.face_embedding import embedding_extractor
from backend.app.ai.image_quality import quality_analyzer
from backend.app.ai.face_security import security_guard
from backend.app.services.face_challenge_service import face_challenge_service


class FaceService:
    _rate_limits: Dict[str, List[float]] = {}

    @staticmethod
    def decode_base64_image(image_base64: str) -> np.ndarray:
        try:
            if len(image_base64) > 7_500_000:
                raise ValueError("Kích thước dữ liệu ảnh vượt quá giới hạn cho phép (tối đa ~5MB).")
            if "," in image_base64:
                image_base64 = image_base64.split(",")[1]
            image_data = base64.b64decode(image_base64)
            np_arr = np.frombuffer(image_data, np.uint8)
            img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            if img is None:
                raise ValueError("Không thể giải mã dữ liệu ảnh thành pixel hợp lệ.")
            # Giới hạn kích thước khung hình tối đa 1920x1080 để tối ưu tài nguyên
            h, w = img.shape[:2]
            if max(h, w) > 1920:
                scale = 1920.0 / max(h, w)
                new_w, new_h = int(w * scale), int(h * scale)
                img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
            return img
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Dữ liệu ảnh base64 không hợp lệ: {e}")

    @classmethod
    def analyze_live_pose(cls, image_base64: str, client_id: str = "default") -> Dict[str, Any]:
        """Phân tích thời gian thực góc quay và chất lượng ảnh với kiểm soát tần suất gửi (throttle)"""
        now = time_module.time()
        timestamps = cls._rate_limits.setdefault(client_id, [])
        # Lọc các timestamp trong 1 giây vừa qua
        cls._rate_limits[client_id] = [t for t in timestamps if now - t < 1.0]
        if len(cls._rate_limits[client_id]) >= 2:
            raise HTTPException(
                status_code=429,
                detail="Tần suất gửi ảnh phân tích góc quay quá nhanh (tối đa 2 yêu cầu/giây). Vui lòng thử lại sau giây lát."
            )
        cls._rate_limits[client_id].append(now)

        image = cls.decode_base64_image(image_base64)
        detected_faces = detector.detect_faces(image)

        if len(detected_faces) == 0:
            return {
                "face_detected": False,
                "pose_type": "UNKNOWN",
                "yaw_angle": 0.0,
                "roll_angle": 0.0,
                "is_clear": False,
                "is_bright": False,
                "pad_available": False,
                "is_live": False,
                "quality_score": 0.0,
                "feedback": "Không tìm thấy khuôn mặt trong khung hình."
            }

        if len(detected_faces) > 1:
            return {
                "face_detected": True,
                "pose_type": "MULTIPLE",
                "yaw_angle": 0.0,
                "roll_angle": 0.0,
                "is_clear": False,
                "is_bright": False,
                "pad_available": False,
                "is_live": False,
                "quality_score": 0.0,
                "feedback": f"Phát hiện {len(detected_faces)} khuôn mặt. Vui lòng chỉ một người đứng trước camera."
            }

        target_face = detected_faces[0]
        bbox = target_face["bbox"]
        kps = target_face.get("kps")
        quality = quality_analyzer.evaluate(image, bbox, kps)
        pose = quality["pose"]

        feedback = "Khuôn mặt chuẩn góc."
        if not quality["passed"]:
            feedback = quality["error_message"]
        elif pose["pose_type"] == "FRONTAL":
            feedback = "Khuôn mặt trực diện chuẩn."
        elif pose["pose_type"] == "LEFT":
            feedback = "Khuôn mặt nghiêng sang trái."
        elif pose["pose_type"] == "RIGHT":
            feedback = "Khuôn mặt nghiêng sang phải."
        pad_result = (
            security_guard.check_presentation_attack(image, bbox)
            if quality["passed"]
            else {"available": False, "is_live": False, "reason": None}
        )
        if quality["passed"] and not pad_result["available"]:
            feedback = f"Không thể kiểm tra PAD: {pad_result['reason']}"
        elif quality["passed"] and not pad_result["is_live"]:
            feedback = pad_result["reason"] or "PAD không xác nhận khuôn mặt thật."

        return {
            "face_detected": True,
            "pose_type": pose["pose_type"],
            "yaw_angle": pose["yaw_angle"],
            "roll_angle": pose["roll_angle"],
            "is_clear": quality["blur_score"] >= quality_analyzer.blur_threshold,
            "is_bright": bool(40.0 <= quality["brightness_score"] <= 225.0),
            "pad_available": pad_result["available"],
            "is_live": pad_result["is_live"],
            "quality_score": quality["overall_score"],
            "feedback": feedback
        }

    @staticmethod
    def create_registration_challenge(
        db: Session, user_id: int, student_id: int
    ) -> Dict[str, Any]:
        existing_profile = db.query(FaceProfile.id).filter(
            FaceProfile.student_id == student_id
        ).first()
        if existing_profile:
            raise HTTPException(
                status_code=409,
                detail="Hồ sơ khuôn mặt đã tồn tại. Hãy dùng chức năng cập nhật trong Hồ sơ tài khoản.",
            )
        return face_challenge_service.issue(db, user_id, "REGISTRATION")

    @staticmethod
    def create_update_challenge(
        db: Session, user_id: int, student_id: int
    ) -> Dict[str, Any]:
        existing_profile = db.query(FaceProfile.id).filter(
            FaceProfile.student_id == student_id
        ).first()
        if not existing_profile:
            raise HTTPException(
                status_code=404,
                detail="Chưa có hồ sơ khuôn mặt để cập nhật. Hãy đăng ký khuôn mặt trước.",
            )
        return face_challenge_service.issue(db, user_id, "REGISTRATION")

    @classmethod
    def register_face_profile(
        cls,
        db: Session,
        student_id: int,
        challenge_id: str,
        challenge_frames: list[str],
        consent_biometric: bool,
        user_id: int,
        ip_address: Optional[str] = None,
        is_update: bool = False,
    ) -> Dict[str, Any]:
        # 1. Kiểm tra sự đồng ý xử lý dữ liệu sinh trắc học
        if not consent_biometric:
            raise HTTPException(
                status_code=400,
                detail="Bạn cần đồng ý với điều khoản thu thập và xử lý dữ liệu sinh trắc học để tiếp tục."
            )
        if len(challenge_frames) != 3:
            raise HTTPException(
                status_code=400,
                detail="Challenge cần đủ ba khung hình cho các tư thế được yêu cầu.",
            )

        # 2. Kiểm tra sinh viên có tồn tại
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ sinh viên.")

        existing_profile = db.query(FaceProfile).filter(
            FaceProfile.student_id == student.id
        ).first()
        if not is_update and existing_profile:
            raise HTTPException(
                status_code=409,
                detail="Hồ sơ khuôn mặt đã tồn tại. Hãy dùng chức năng cập nhật trong Hồ sơ tài khoản.",
            )
        if is_update and not existing_profile:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ khuôn mặt để cập nhật.")

        actions = face_challenge_service.consume(
            db, challenge_id, user_id, "REGISTRATION"
        )
        if len(actions) != 3 or set(actions) != {"FRONTAL", "LEFT", "RIGHT"}:
            raise HTTPException(status_code=409, detail="Challenge đăng ký không hợp lệ.")

        embeddings_by_pose: dict[str, np.ndarray] = {}
        quality_by_pose: dict[str, Dict[str, Any]] = {}
        pose_labels = {
            "FRONTAL": "trực diện",
            "LEFT": "góc trái",
            "RIGHT": "góc phải",
        }
        # The challenge order is stored server-side; client-supplied action labels are not accepted.
        for expected_pose, image_data in zip(actions, challenge_frames, strict=True):
            label = pose_labels[expected_pose]
            side_image = cls.decode_base64_image(image_data)
            side_faces = detector.detect_faces(side_image)
            face_check = security_guard.check_single_face(len(side_faces))
            if not face_check["valid"]:
                raise HTTPException(status_code=400, detail=f"Ảnh {label}: {face_check['reason']}")

            side_face = side_faces[0]
            side_quality = quality_analyzer.evaluate(
                side_image,
                side_face["bbox"],
                side_face.get("kps"),
            )
            if not side_quality["passed"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Ảnh {label}: {side_quality['error_message']}",
                )
            if side_quality["pose"]["pose_type"] != expected_pose:
                raise HTTPException(
                    status_code=400,
                    detail=f"Challenge yêu cầu chụp tư thế {label}.",
                )

            side_pad = security_guard.check_presentation_attack(
                side_image,
                side_face["bbox"],
            )
            if not side_pad["available"] or not side_pad["is_live"]:
                raise HTTPException(
                    status_code=503 if not side_pad["available"] else 400,
                    detail=f"Không thể xác minh PAD ở ảnh {label}: {side_pad['reason']}",
                )

            side_raw_face = side_face.get("raw_face")
            if side_raw_face is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"Không thể trích xuất khuôn mặt từ ảnh {label}.",
                )
            embeddings_by_pose[expected_pose] = embedding_extractor.extract_from_raw_face(
                side_raw_face
            )
            quality_by_pose[expected_pose] = side_quality

        emb_front = embeddings_by_pose["FRONTAL"]
        for pose in ("LEFT", "RIGHT"):
            side_embedding = embeddings_by_pose[pose]
            similarity = float(
                np.dot(emb_front, side_embedding)
                / (np.linalg.norm(emb_front) * np.linalg.norm(side_embedding) + 1e-8)
            )
            if similarity < 0.35:
                raise HTTPException(
                    status_code=400,
                    detail=f"Ảnh {pose_labels[pose]} không khớp với ảnh trực diện.",
                )

        # 6. Tổng hợp vector đặc trưng đa góc (Fused L2 Normalized Embedding)
        fused_embedding = np.mean(list(embeddings_by_pose.values()), axis=0)
        fused_embedding = embedding_extractor.normalize_embedding(fused_embedding)

        # 7. Mã hóa vector embedding bằng AES-256 GCM trước khi lưu trữ
        encrypted_bytes = encrypt_face_embedding(fused_embedding)

        # 8. Lưu vào bảng face_profiles
        existing_profile = db.query(FaceProfile).filter(
            FaceProfile.student_id == student.id
        ).with_for_update().first()
        if not is_update and existing_profile:
            raise HTTPException(
                status_code=409,
                detail="Hồ sơ khuôn mặt đã được tạo trong một yêu cầu khác. Hãy dùng chức năng cập nhật.",
            )
        if is_update and not existing_profile:
            raise HTTPException(status_code=409, detail="Hồ sơ khuôn mặt không còn tồn tại để cập nhật.")
        now = datetime.now()
        if existing_profile:
            existing_profile.encrypted_template = encrypted_bytes
            existing_profile.registered_by = user_id
            existing_profile.model_name = f"insightface/{settings.FACE_DETECTION_MODEL}"
            existing_profile.model_version = "1.0"
            existing_profile.encryption_key_version = settings.ENCRYPTION_KEY_VERSION
            existing_profile.consent_version = "gdpr_biometric_v1"
            existing_profile.consented_at = now
            existing_profile.profile_status = FaceProfileStatus.ACTIVE
            existing_profile.revoked_at = None
            profile = existing_profile
        else:
            profile = FaceProfile(
                student_id=student.id,
                registered_by=user_id,
                encrypted_template=encrypted_bytes,
                model_name=f"insightface/{settings.FACE_DETECTION_MODEL}",
                model_version="1.0",
                encryption_key_version=settings.ENCRYPTION_KEY_VERSION,
                consent_version="gdpr_biometric_v1",
                consented_at=now,
                profile_status=FaceProfileStatus.ACTIVE,
            )
            db.add(profile)

        # Ghi log kiểm toán
        db.add(AuditLog(
            user_id=user_id,
            action=(
                "FACE_PROFILE_UPDATED_MULTI_POSE"
                if is_update
                else "FACE_PROFILE_REGISTERED_MULTI_POSE"
            ),
            entity_type="face_profiles",
            entity_id=str(student.id),
            details={
                "student_code": student.student_code,
                "poses_captured": len(embeddings_by_pose),
                "quality_score": quality_by_pose["FRONTAL"]["overall_score"],
                "model": profile.model_name
            },
            ip_address=ip_address
        ))

        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            if not is_update:
                raise HTTPException(
                    status_code=409,
                    detail="Hồ sơ khuôn mặt đã được tạo trong một yêu cầu khác.",
                ) from error
            raise

        return {
            "success": True,
            "message": (
                "Đã cập nhật hồ sơ khuôn mặt sau khi xác thực lại danh tính và PAD."
                if is_update
                else "Đã đăng ký hồ sơ sau challenge PAD ba tư thế."
            ),
            "quality_score": quality_by_pose["FRONTAL"]["overall_score"],
            "model_name": profile.model_name,
            "poses_count": len(embeddings_by_pose),
            "student_code": student.student_code
        }

    @classmethod
    def update_face_profile(
        cls,
        db: Session,
        student_id: int,
        challenge_id: str,
        challenge_frames: list[str],
        consent_biometric: bool,
        current_password: str,
        user_id: int,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not verify_password(current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không chính xác.")
        return cls.register_face_profile(
            db=db,
            student_id=student_id,
            challenge_id=challenge_id,
            challenge_frames=challenge_frames,
            consent_biometric=consent_biometric,
            user_id=user_id,
            ip_address=ip_address,
            is_update=True,
        )

    @staticmethod
    def revoke_face_profile(db: Session, student_id: int, user_id: int, ip_address: Optional[str] = None) -> Dict[str, Any]:
        """Thu hồi sự đồng ý và hủy kích hoạt hồ sơ khuôn mặt theo chính sách sinh trắc học"""
        profile = db.query(FaceProfile).filter(FaceProfile.student_id == student_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ khuôn mặt để thu hồi.")

        if profile.profile_status == FaceProfileStatus.REVOKED:
            return {"success": True, "message": "Hồ sơ sinh trắc học đã được thu hồi trước đó."}
        profile.encrypted_template = b""
        profile.profile_status = FaceProfileStatus.REVOKED
        profile.revoked_at = datetime.now()
        db.add(AuditLog(
            user_id=user_id,
            action="FACE_PROFILE_REVOKED",
            entity_type="face_profiles",
            entity_id=str(student_id),
            details={"message": "Sinh viên yêu cầu thu hồi sự đồng ý sử dụng dữ liệu sinh trắc học"},
            ip_address=ip_address
        ))
        db.commit()
        return {"success": True, "message": "Hồ sơ sinh trắc học đã được thu hồi và hủy kích hoạt thành công."}

    @staticmethod
    def get_face_profile_status(db: Session, student_id: int) -> Dict[str, Any]:
        profile = db.query(FaceProfile).filter(
            FaceProfile.student_id == student_id,
        ).first()
        if not profile:
            return {"registered": False, "profile": None}
        return {
            "registered": profile.profile_status == FaceProfileStatus.ACTIVE,
            "profile": {
                "id": profile.id,
                "status": profile.profile_status.value,
                "created_at": profile.created_at,
                "consent_version": profile.consent_version
            }
        }

    @staticmethod
    def get_face_profiles(
        db: Session,
        status: Optional[str] = None,
        lecturer_id: int | None = None,
    ) -> List[Dict[str, Any]]:
        query = (
            db.query(FaceProfile, Student, User)
            .join(Student, FaceProfile.student_id == Student.id)
            .join(User, Student.user_id == User.id)
        )
        if status:
            try:
                profile_status = FaceProfileStatus(status)
            except ValueError as error:
                raise HTTPException(status_code=400, detail="Trạng thái hồ sơ khuôn mặt không hợp lệ.") from error
            query = query.filter(FaceProfile.profile_status == profile_status)
        if lecturer_id is not None:
            query = (
                query.join(Enrollment, Enrollment.student_id == Student.id)
                .join(ClassSection, Enrollment.class_section_id == ClassSection.id)
                .filter(
                    ClassSection.lecturer_id == lecturer_id,
                    Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
                )
                .distinct()
            )
        results = []
        for fp, st, u in query.order_by(FaceProfile.id.desc()).all():
            results.append({
                "id": fp.id,
                "student_id": fp.student_id,
                "student_code": st.student_code,
                "student_name": u.full_name,
                "profile_status": fp.profile_status.value,
                "model_name": fp.model_name,
                "consent_version": fp.consent_version,
                "consented_at": fp.consented_at.isoformat() if fp.consented_at else None,
                "revoked_at": fp.revoked_at.isoformat() if fp.revoked_at else None,
                "created_at": fp.created_at.isoformat(),
            })
        return results

    @staticmethod
    def approve_face_profile(db: Session, profile_id: int) -> Dict[str, Any]:
        profile = db.query(FaceProfile).filter(FaceProfile.id == profile_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Hồ sơ khuôn mặt không tồn tại.")
        raise HTTPException(
            status_code=409,
            detail="Hệ thống không có bước duyệt hồ sơ. Hồ sơ bị thu hồi hoặc yêu cầu đăng ký lại phải được sinh viên đăng ký mới.",
        )

    @staticmethod
    def reject_face_profile(
        db: Session,
        profile_id: int,
        user_id: int,
        reason: str,
        lecturer_id: int | None = None,
    ) -> Dict[str, Any]:
        profile = db.query(FaceProfile).filter(FaceProfile.id == profile_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Hồ sơ khuôn mặt không tồn tại.")
        if lecturer_id is not None:
            assigned_student = db.query(Enrollment.id).join(
                ClassSection, Enrollment.class_section_id == ClassSection.id
            ).filter(
                Enrollment.student_id == profile.student_id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
                ClassSection.lecturer_id == lecturer_id,
            ).first()
            if not assigned_student:
                raise HTTPException(status_code=403, detail="Bạn không có quyền xử lý hồ sơ của sinh viên này.")
        if profile.profile_status == FaceProfileStatus.REVOKED:
            raise HTTPException(status_code=409, detail="Hồ sơ đã bị thu hồi bởi sinh viên.")
        profile.encrypted_template = b""
        profile.profile_status = FaceProfileStatus.RE_ENROLLMENT_REQUIRED
        db.add(AuditLog(
            user_id=user_id,
            action="FACE_PROFILE_REJECTED",
            entity_type="face_profiles",
            entity_id=str(profile.id),
            details={"reason": reason}
        ))
        db.commit()
        return {"success": True, "message": "Hồ sơ đã chuyển sang trạng thái yêu cầu sinh viên đăng ký lại."}


face_service = FaceService()
