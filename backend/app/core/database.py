from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from backend.app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class Base(DeclarativeBase):
    pass

engine = create_engine(
    settings.SQLALCHEMY_DATABASE_URI,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_recycle=settings.DB_POOL_RECYCLE,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def check_db_connection() -> bool:
    """Kiểm tra kết nối tới MySQL trước khi thực hiện nghiệp vụ"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Lỗi kết nối MySQL: {e}")
        return False


def check_attendance_schema() -> tuple[bool, list[str]]:
    required = {
        "attendance_sessions": {"session_code"},
        "attendance_adjustments": {"round_type"},
        "attendance_round_records": {
            "attendance_session_id",
            "class_section_id",
            "student_id",
            "round_type",
            "attendance_status",
        },
    }
    try:
        inspector = inspect(engine)
        missing: list[str] = []
        tables = set(inspector.get_table_names())
        for table_name, required_columns in required.items():
            if table_name not in tables:
                missing.append(f"{table_name} (table)")
                continue
            actual_columns = {
                column["name"] for column in inspector.get_columns(table_name)
            }
            missing.extend(
                f"{table_name}.{column}"
                for column in sorted(required_columns - actual_columns)
            )
        return not missing, missing
    except Exception as error:
        logger.exception("Không thể kiểm tra schema điểm danh.")
        return False, [f"schema inspection failed: {type(error).__name__}"]


def check_attendance_review_schema() -> tuple[bool, list[str]]:
    required_columns = {
        "attendance_review_requests": {
            "attendance_review_request_id",
            "attendance_record_id",
            "student_id",
            "round_type",
            "request_status",
            "pending_key",
            "reviewed_by",
            "reviewed_at",
        }
    }
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        missing: list[str] = []
        for table_name, expected_columns in required_columns.items():
            if table_name not in tables:
                missing.append(f"{table_name} (table)")
                continue
            actual_columns = {
                column["name"] for column in inspector.get_columns(table_name)
            }
            missing.extend(
                f"{table_name}.{column}"
                for column in sorted(expected_columns - actual_columns)
            )
        return not missing, missing
    except Exception as error:
        logger.exception("Không thể kiểm tra schema đề nghị xem xét điểm danh.")
        return False, [f"review schema inspection failed: {type(error).__name__}"]


def check_face_challenge_schema() -> tuple[bool, list[str]]:
    expected_columns = {
        "challenge_id",
        "user_id",
        "purpose",
        "attendance_session_id",
        "round_type",
        "actions",
        "issued_at",
        "expires_at",
        "consumed_at",
    }
    try:
        inspector = inspect(engine)
        if "face_challenges" not in set(inspector.get_table_names()):
            return False, ["face_challenges (table)"]
        actual_columns = {
            column["name"] for column in inspector.get_columns("face_challenges")
        }
        missing = sorted(expected_columns - actual_columns)
        return not missing, [f"face_challenges.{column}" for column in missing]
    except Exception as error:
        logger.exception("Không thể kiểm tra schema face challenge.")
        return False, [f"challenge schema inspection failed: {type(error).__name__}"]
