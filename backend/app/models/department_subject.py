from sqlalchemy import Table, Column, ForeignKey, Index
from sqlalchemy.dialects.mysql import BIGINT
from backend.app.core.database import Base

department_subjects = Table(
    "department_subjects",
    Base.metadata,
    Column(
        "department_id",
        BIGINT(unsigned=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "subject_id",
        BIGINT(unsigned=True),
        ForeignKey("subjects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Index("idx_dept_subjects_subject", "subject_id"),
    Index("idx_dept_subjects_dept", "department_id"),
)
