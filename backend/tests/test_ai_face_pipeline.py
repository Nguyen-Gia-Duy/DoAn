import numpy as np
import pytest
from fastapi import HTTPException
from backend.app.core.security import encrypt_face_embedding, decrypt_face_embedding
from backend.app.ai.face_recognition import face_recognizer
from backend.app.ai.face_embedding import embedding_extractor
from backend.app.ai.image_quality import quality_analyzer
from backend.app.ai.face_security import security_guard
from backend.app.schemas.attendance import FaceRegisterRequest
from backend.app.services.face_service import FaceService
from backend.app.models.face_profile import FaceProfileStatus
from types import SimpleNamespace
from unittest.mock import Mock
from pydantic import ValidationError

def test_embedding_aes_encryption_and_decryption():
    """Kiểm tra mã hóa AES-256 GCM và giải mã toàn vẹn vector 512 chiều"""
    original_vector = np.random.randn(512).astype(np.float32)
    original_vector = original_vector / np.linalg.norm(original_vector)

    encrypted = encrypt_face_embedding(original_vector)
    assert isinstance(encrypted, bytes)
    assert len(encrypted) > 512 * 4 # IV + Tag + Ciphertext

    decrypted = decrypt_face_embedding(encrypted)
    assert decrypted.shape == (512,)
    assert np.allclose(original_vector, decrypted, atol=1e-5)

def test_cosine_similarity_calculation():
    """Kiểm tra độ chính xác của hàm Cosine Similarity"""
    v1 = np.random.randn(512).astype(np.float32)
    v1 = v1 / np.linalg.norm(v1)

    # Cùng 1 vector -> similarity phải bằng 1.0
    res_self = face_recognizer.compare_templates(v1, v1)
    assert pytest.approx(res_self["similarity_score"], 0.001) == 1.0
    assert res_self["is_match"] is True

    # Vector trực giao -> similarity xấp xỉ 0.0
    v2 = np.random.randn(512).astype(np.float32)
    v2 = v2 - np.dot(v2, v1) * v1
    v2 = v2 / np.linalg.norm(v2)
    res_ortho = face_recognizer.compare_templates(v1, v2)
    assert res_ortho["similarity_score"] < 0.1
    assert res_ortho["is_match"] is False

def test_image_quality_blur_and_brightness():
    """Kiểm tra phát hiện ảnh mờ và điều kiện sáng"""
    # Ảnh đen hoàn toàn (quá tối)
    black_img = np.zeros((200, 200, 3), dtype=np.uint8)
    eval_black = quality_analyzer.evaluate(black_img)
    assert eval_black["passed"] is False

    # Ảnh mờ đơn sắc
    blur_img = np.full((200, 200, 3), 128, dtype=np.uint8)
    eval_blur = quality_analyzer.evaluate(blur_img)
    assert eval_blur["passed"] is False

def test_face_security_single_face_rule():
    """Kiểm tra quy tắc nghiêm ngặt: chỉ duy nhất 1 khuôn mặt"""
    assert security_guard.check_single_face(0)["valid"] is False
    assert security_guard.check_single_face(2)["valid"] is False
    assert security_guard.check_single_face(1)["valid"] is True

def test_missing_insightface_embedding_fails_closed():
    with pytest.raises(HTTPException) as error:
        embedding_extractor.extract_from_raw_face(None)

    assert error.value.status_code == 503

def test_liveness_analysis_error_fails_closed():
    invalid_image = np.array([[object()]], dtype=object)

    result = security_guard.check_frequency_liveness(invalid_image)

    assert result["is_live"] is False
    assert result["score"] == 0.0
    assert result["reason"]


def test_pad_model_missing_never_accepts_a_face(monkeypatch, tmp_path):
    from backend.app.ai.face_security import FaceSecurityGuard
    from backend.app.core.config import settings

    monkeypatch.setattr(settings, "PAD_MODEL_DIR", str(tmp_path))
    guard = FaceSecurityGuard()
    result = guard.check_presentation_attack(np.ones((128, 128, 3), dtype=np.uint8))
    assert result["available"] is False
    assert result["is_live"] is False
    assert result["reason"]


def test_real_pad_onnx_weights_run_inference():
    status = security_guard.pad_status()
    if not status["available"]:
        pytest.skip(f"Optional PAD weights are not installed: {status['reason']}")

    image = np.random.default_rng(42).integers(
        0, 256, size=(240, 240, 3), dtype=np.uint8
    )
    result = security_guard.check_presentation_attack(image, [40, 35, 200, 205])

    assert result["available"] is True
    assert result["evaluation_status"] == "not_evaluated"
    assert set(result["probabilities"]) == {
        "spoof_class_0", "live_class_1", "spoof_class_2"
    }
    assert sum(result["probabilities"].values()) == pytest.approx(1.0, abs=1e-5)
    assert result["is_live"] == (
        result["probabilities"]["live_class_1"]
        == max(result["probabilities"].values())
    )


def test_face_registration_requires_all_three_pose_images():
    with pytest.raises(ValidationError):
        FaceRegisterRequest(
            image_base64="front",
            consent_biometric=True,
        )


def test_revoking_face_profile_invalidates_stored_template():
    profile = SimpleNamespace(
        profile_status=FaceProfileStatus.ACTIVE,
        encrypted_template=b"encrypted face template",
        revoked_at=None,
    )
    query = Mock()
    query.filter.return_value = query
    query.first.return_value = profile
    db = Mock()
    db.query.return_value = query

    result = FaceService.revoke_face_profile(db, student_id=10, user_id=20)

    assert result["success"] is True
    assert profile.profile_status == FaceProfileStatus.REVOKED
    assert profile.encrypted_template == b""
    db.commit.assert_called_once()


def test_revoked_face_profile_cannot_be_approved_again():
    profile = SimpleNamespace(
        id=1,
        profile_status=FaceProfileStatus.REVOKED,
    )
    query = Mock()
    query.filter.return_value = query
    query.first.return_value = profile
    db = Mock()
    db.query.return_value = query

    with pytest.raises(HTTPException) as error:
        FaceService.approve_face_profile(db, profile_id=1)

    assert error.value.status_code == 409
