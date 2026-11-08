from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from backend.app.services.face_challenge_service import FaceChallengeService


class ChallengeQuery:
    def __init__(self, challenge):
        self.challenge = challenge

    def filter(self, *_conditions):
        return self

    def with_for_update(self):
        return self

    def first(self):
        return self.challenge


def make_challenge(**overrides):
    values = {
        "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
        "user_id": 41,
        "purpose": "ATTENDANCE",
        "attendance_session_id": 123,
        "round_type": "CHECK_IN",
        "actions": ["LEFT", "FRONTAL", "RIGHT"],
        "expires_at": datetime(2026, 11, 1, 9, 0),
        "consumed_at": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_challenge_is_bound_to_user_purpose_session_and_round(monkeypatch):
    challenge = make_challenge()
    db = Mock()
    db.query.return_value = ChallengeQuery(challenge)
    monkeypatch.setattr(
        FaceChallengeService,
        "_now",
        staticmethod(lambda: datetime(2026, 11, 1, 8, 30)),
    )

    with pytest.raises(HTTPException) as error:
        FaceChallengeService.consume(
            db, challenge.challenge_id, 42, "ATTENDANCE", 123, "CHECK_IN"
        )

    assert error.value.status_code == 403
    assert challenge.consumed_at is None
    db.commit.assert_not_called()


def test_challenge_is_consumed_once(monkeypatch):
    challenge = make_challenge()
    db = Mock()
    db.query.return_value = ChallengeQuery(challenge)
    monkeypatch.setattr(
        FaceChallengeService,
        "_now",
        staticmethod(lambda: datetime(2026, 11, 1, 8, 30)),
    )

    actions = FaceChallengeService.consume(
        db, challenge.challenge_id, 41, "ATTENDANCE", 123, "CHECK_IN"
    )

    assert actions == ["LEFT", "FRONTAL", "RIGHT"]
    assert challenge.consumed_at == datetime(2026, 11, 1, 8, 30)
    db.commit.assert_called_once()

    with pytest.raises(HTTPException) as error:
        FaceChallengeService.consume(
            db, challenge.challenge_id, 41, "ATTENDANCE", 123, "CHECK_IN"
        )
    assert error.value.status_code == 409


def test_expired_challenge_is_invalidated(monkeypatch):
    challenge = make_challenge(expires_at=datetime(2026, 11, 1, 8, 29))
    db = Mock()
    db.query.return_value = ChallengeQuery(challenge)
    monkeypatch.setattr(
        FaceChallengeService,
        "_now",
        staticmethod(lambda: datetime(2026, 11, 1, 8, 30)),
    )

    with pytest.raises(HTTPException) as error:
        FaceChallengeService.consume(
            db, challenge.challenge_id, 41, "ATTENDANCE", 123, "CHECK_IN"
        )

    assert error.value.status_code == 400
    assert challenge.consumed_at == datetime(2026, 11, 1, 8, 30)
    db.commit.assert_called_once()


def test_challenge_issue_fails_closed_when_pad_is_unavailable(monkeypatch):
    import backend.app.services.face_challenge_service as challenge_module

    monkeypatch.setattr(
        challenge_module.security_guard,
        "pad_status",
        lambda: {
            "available": False,
            "reason": "missing model",
            "model": "MiniFASNet",
            "evaluation_status": "not_evaluated",
        },
    )
    db = Mock()

    with pytest.raises(HTTPException) as error:
        FaceChallengeService.issue(db, 41, "REGISTRATION")

    assert error.value.status_code == 503
    db.add.assert_not_called()
    db.commit.assert_not_called()
