import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATION_FILE = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "0005_face_challenges.py"
)


def test_face_challenge_migration_preserves_existing_rows_and_adds_scoped_table():
    spec = importlib.util.spec_from_file_location("face_challenge_migration", MIGRATION_FILE)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    event.listen(
        engine,
        "connect",
        lambda connection, _record: connection.execute("PRAGMA foreign_keys=ON"),
    )
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE users (user_id BIGINT PRIMARY KEY)"))
            connection.execute(text(
                "CREATE TABLE attendance_sessions "
                "(attendance_session_id BIGINT PRIMARY KEY)"
            ))
            connection.execute(text("INSERT INTO users VALUES (41)"))
            connection.execute(text("INSERT INTO attendance_sessions VALUES (123)"))
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration.upgrade()

            assert connection.execute(text("SELECT user_id FROM users")).all() == [(41,)]
            assert connection.execute(
                text("SELECT attendance_session_id FROM attendance_sessions")
            ).all() == [(123,)]
            inspector = inspect(connection)
            assert {
                "fk_face_challenges_user",
                "fk_face_challenges_session",
            } <= {
                foreign_key["name"]
                for foreign_key in inspector.get_foreign_keys("face_challenges")
            }
            assert {
                "idx_face_challenges_user_expiry",
                "idx_face_challenges_expiry",
            } <= {
                index["name"] for index in inspector.get_indexes("face_challenges")
            }
            challenge = {
                "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
                "user_id": 41,
                "purpose": "ATTENDANCE",
                "attendance_session_id": 123,
                "round_type": "CHECK_IN",
                "actions": '["LEFT","FRONTAL","RIGHT"]',
                "issued_at": "2026-11-01 08:00:00",
                "expires_at": "2026-11-01 08:01:30",
            }
            insert = text("""INSERT INTO face_challenges (
                challenge_id,user_id,purpose,attendance_session_id,round_type,actions,
                issued_at,expires_at
            ) VALUES (
                :challenge_id,:user_id,:purpose,:attendance_session_id,:round_type,
                :actions,:issued_at,:expires_at
            )""")
            connection.execute(insert, challenge)
            with pytest.raises(IntegrityError):
                connection.execute(insert, challenge)
            with pytest.raises(IntegrityError):
                connection.execute(
                    insert,
                    dict(
                        challenge,
                        challenge_id="f24bfcd1-60d6-4d3b-87aa-3b1a72fb0910",
                        attendance_session_id=None,
                    ),
                )
            with pytest.raises(IntegrityError):
                connection.execute(
                    insert,
                    dict(
                        challenge,
                        challenge_id="0c2e9331-042c-4846-9e97-f1d5790786c1",
                        user_id=999,
                    ),
                )
    finally:
        engine.dispose()
