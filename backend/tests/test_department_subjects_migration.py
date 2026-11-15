import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect, text
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATION_FILE = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "0006_department_subjects.py"
)


def test_department_subjects_migration():
    spec = importlib.util.spec_from_file_location("department_subjects_migration", MIGRATION_FILE)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    event.listen(
        engine,
        "connect",
        lambda connection, _record: connection.execute("PRAGMA foreign_keys=ON"),
    )
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE departments (department_id BIGINT PRIMARY KEY, name VARCHAR(100))"))
        connection.execute(text("CREATE TABLE subjects (subject_id BIGINT PRIMARY KEY, name VARCHAR(100))"))
        connection.execute(text("INSERT INTO departments VALUES (1, 'CNTT')"))
        connection.execute(text("INSERT INTO subjects VALUES (10, 'Python')"))

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        # Existing rows must be preserved untouched
        assert connection.execute(text("SELECT department_id, name FROM departments")).all() == [(1, 'CNTT')]
        assert connection.execute(text("SELECT subject_id, name FROM subjects")).all() == [(10, 'Python')]

        # Initially department_subjects is empty - no automatic assignments
        assert connection.execute(text("SELECT * FROM department_subjects")).all() == []

        # Inserting a valid relation works
        connection.execute(text("INSERT INTO department_subjects (department_id, subject_id) VALUES (1, 10)"))
        assert connection.execute(text("SELECT department_id, subject_id FROM department_subjects")).all() == [(1, 10)]

        inspector = inspect(connection)
        assert "department_subjects" in inspector.get_table_names()
        fks = inspector.get_foreign_keys("department_subjects")
        fk_names = {fk["name"] for fk in fks}
        assert "fk_dept_subjects_department" in fk_names
        assert "fk_dept_subjects_subject" in fk_names

        # Downgrade drops table
        with Operations.context(context):
            migration.downgrade()
        inspector = inspect(connection)
        assert "department_subjects" not in inspector.get_table_names()
