from types import SimpleNamespace

import numpy as np
import pytest
from fastapi import HTTPException

from backend.app.models.face_profile import FaceProfileStatus
from backend.app.models.student import Student
from backend.app.models.user import User
from backend.app.services.face_service import FaceService


class Query:
    def __init__(self, value):
        self.value = value

    def filter(self, *_conditions):
        return self

    def first(self):
        return self.value


def test_registration_cannot_overwrite_an_existing_face_profile(monkeypatch):
    profile = SimpleNamespace(encrypted_template=b"existing-template")
    student = SimpleNamespace(id=12)

    class Database:
        def query(self, model):
            return Query(student if model is Student else profile)

    monkeypatch.setattr(
        "backend.app.services.face_service.face_challenge_service.consume",
        lambda *_args, **_kwargs: pytest.fail("Existing profile must be rejected before challenge use"),
    )

    with pytest.raises(HTTPException) as error:
        FaceService.register_face_profile(
            Database(),
            student_id=student.id,
            challenge_id="2a17b73e-809c-4c0c-85cf-69a53c97b807",
            challenge_frames=["front", "left", "right"],
            consent_biometric=True,
            user_id=41,
        )

    assert error.value.status_code == 409
    assert profile.encrypted_template == b"existing-template"


def test_failed_update_pad_check_preserves_existing_embedding(monkeypatch):
    profile = SimpleNamespace(
        encrypted_template=b"existing-template",
        profile_status=FaceProfileStatus.ACTIVE,
    )
    student = SimpleNamespace(id=12)
    user = SimpleNamespace(password_hash="password-hash")

    class Database:
        def query(self, model):
            value = user if model is User else student if model is Student else profile
            return Query(value)

    monkeypatch.setattr(
        "backend.app.services.face_service.verify_password",
        lambda _password, _password_hash: True,
    )
    monkeypatch.setattr(
        "backend.app.services.face_service.face_challenge_service.consume",
        lambda *_args, **_kwargs: ["FRONTAL", "LEFT", "RIGHT"],
    )
    monkeypatch.setattr(FaceService, "decode_base64_image", staticmethod(lambda frame: frame))
    monkeypatch.setattr(
        "backend.app.services.face_service.detector.detect_faces",
        lambda _image: [{"bbox": [0, 0, 100, 100], "kps": None, "raw_face": object()}],
    )
    monkeypatch.setattr(
        "backend.app.services.face_service.quality_analyzer.evaluate",
        lambda image, _bbox, _kps: {
            "passed": True,
            "pose": {"pose_type": image},
            "overall_score": 0.9,
        },
    )
    monkeypatch.setattr(
        "backend.app.services.face_service.security_guard.check_presentation_attack",
        lambda image, _bbox: {
            "available": True,
            "is_live": image != "RIGHT",
            "reason": "spoof detected",
        },
    )
    monkeypatch.setattr(
        "backend.app.services.face_service.embedding_extractor.extract_from_raw_face",
        lambda _face: np.array([1.0, 0.0]),
    )

    with pytest.raises(HTTPException) as error:
        FaceService.update_face_profile(
            Database(),
            student_id=student.id,
            challenge_id="2a17b73e-809c-4c0c-85cf-69a53c97b807",
            challenge_frames=["FRONTAL", "LEFT", "RIGHT"],
            consent_biometric=True,
            current_password="correct",
            user_id=41,
        )

    assert error.value.status_code == 400
    assert profile.encrypted_template == b"existing-template"
    assert profile.profile_status == FaceProfileStatus.ACTIVE


def test_update_rejects_wrong_password_before_using_challenge(monkeypatch):
    profile = SimpleNamespace(encrypted_template=b"existing-template")
    user = SimpleNamespace(password_hash="password-hash")

    class Database:
        def query(self, model):
            return Query(user if model is User else profile)

    monkeypatch.setattr(
        "backend.app.services.face_service.verify_password",
        lambda _password, _password_hash: False,
    )
    monkeypatch.setattr(
        "backend.app.services.face_service.face_challenge_service.consume",
        lambda *_args, **_kwargs: pytest.fail("A wrong password must be rejected before challenge use"),
    )

    with pytest.raises(HTTPException) as error:
        FaceService.update_face_profile(
            Database(),
            student_id=12,
            challenge_id="2a17b73e-809c-4c0c-85cf-69a53c97b807",
            challenge_frames=["front", "left", "right"],
            consent_biometric=True,
            current_password="wrong",
            user_id=41,
        )

    assert error.value.status_code == 400
    assert profile.encrypted_template == b"existing-template"
