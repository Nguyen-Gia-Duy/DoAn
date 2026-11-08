from __future__ import annotations

import secrets
import sys

from fastapi.testclient import TestClient
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.core.security import get_password_hash
from backend.app.main import app
from backend.app.models.role import Role
from backend.app.models.user import AccountStatus, User
from backend.app.models.user_role import UserRole


EMAIL = "admin@gmail.com"
DISPLAY_NAME = "Quản trị viên"


def main() -> int:
    generated_password: str | None = None
    existing_account: tuple[str, list[str]] | None = None

    try:
        with SessionLocal.begin() as db:
            user = (
                db.query(User)
                .filter(func.lower(User.email) == EMAIL)
                .with_for_update()
                .first()
            )

            if user is not None:
                existing_account = (
                    user.account_status.value,
                    sorted(user_role.role.role_name for user_role in user.user_roles),
                )
            else:
                admin_role = (
                    db.query(Role)
                    .filter(Role.role_name == "ADMIN")
                    .with_for_update()
                    .first()
                )
                if admin_role is None:
                    admin_role = Role(
                        role_name="ADMIN",
                        description="Quản trị hệ thống",
                    )
                    db.add(admin_role)
                    db.flush()

                generated_password = "12345678"
                user = User(
                    email=EMAIL,
                    password_hash=get_password_hash(generated_password),
                    display_name=DISPLAY_NAME,
                    account_status=AccountStatus.ACTIVE,
                )
                db.add(user)
                db.flush()
                db.add(UserRole(user_id=user.user_id, role_id=admin_role.id))
    except SQLAlchemyError as exc:
        cause = exc.orig
        error_type = type(cause).__name__ if cause is not None else type(exc).__name__
        error_detail = (
            str(cause.args[1])
            if cause is not None
            and len(cause.args) > 1
            and isinstance(cause.args[1], str)
            else "Check the MySQL connection and schema configuration."
        )
        print(
            f"Database operation failed ({error_type}: {error_detail}); transaction rolled back. "
            "No account creation is being reported as successful.",
            file=sys.stderr,
        )
        return 1

    if existing_account is not None:
        status, roles = existing_account
        print(f"Account already exists: {EMAIL}")
        print(f"Status: {status}")
        print(f"Roles: {', '.join(roles) if roles else '(none)'}")
        print("No account, password, or role changes were made.")
        print("API login was not attempted because the existing password is unknown.")
        return 0

    if generated_password is None:
        print("Account creation did not produce a password; no success is reported.", file=sys.stderr)
        return 1

    print(f"Account created: {EMAIL}")
    print(f"Password (shown only this run): {generated_password}", flush=True)

    endpoint = f"{settings.API_V1_STR}/auth/login"
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            endpoint,
            json={"username_or_email": EMAIL, "password": generated_password},
        )

    if response.status_code != 200:
        print(
            f"API login verification failed (HTTP {response.status_code}); "
            "the database account was created, but API access was not verified.",
            file=sys.stderr,
        )
        return 1

    result = response.json()
    roles = result.get("roles") if isinstance(result, dict) else None
    if (
        not isinstance(result, dict)
        or result.get("email") != EMAIL
        or "ADMIN" not in (roles if isinstance(roles, list) else [])
        or not result.get("access_token")
    ):
        print(
            "API login returned an unexpected identity or role; "
            "the database account was created, but ADMIN access was not verified.",
            file=sys.stderr,
        )
        return 1

    print("API login verified: ACTIVE account; ADMIN role confirmed; access token not displayed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
