"""Database layer against a real PostgreSQL (no mocks).

Uses its own databases on the DATABASE_URL server: "krishimitra_test" (dropped,
recreated and migrated with "alembic upgrade head" once per test run) and
"krishimitra_test_models" (built from the models alone). The dev database
itself is never touched. Start the server first: docker compose up -d

Each data test runs inside a transaction that is rolled back at the end, so
tests do not see each other's rows.
"""

import re
import uuid
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, create_engine, delete, inspect, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import models
from app.db.models import (
    Case,
    CaseEvent,
    CaseImage,
    CaseState,
    Disease,
    Escalation,
    Farmer,
    Field,
    Followup,
    FollowupStatus,
    Likelihood,
    LikelihoodLevel,
    Plan,
    PreventiveMeasure,
    QuestionOption,
    SymptomQuestion,
    Treatment,
)
from app.db.session import sqlalchemy_url

BACKEND = Path(__file__).resolve().parents[1]
SCHEMA_SQL = BACKEND.parent / "docs" / "contracts" / "schema.sql"
TEST_DB = "krishimitra_test"
MODELS_DB = "krishimitra_test_models"  # built from the models alone
ALL_TABLES = {t.name for t in models.Base.metadata.sorted_tables}


# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------
def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["database_url"] = url  # read by migrations/env.py
    return cfg


@pytest.fixture(scope="module")
def test_db_url() -> str:
    """Fresh database "krishimitra_test", migrated to head."""
    admin_url = get_settings().database_url
    server, _, dbname = admin_url.rpartition("/")
    assert dbname not in (TEST_DB, MODELS_DB), "DATABASE_URL must not point at a test database"
    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {TEST_DB}")
    url = sqlalchemy_url(f"{server}/{TEST_DB}")
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture(scope="module")
def engine(test_db_url: str) -> Iterator[Engine]:
    eng = create_engine(test_db_url)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Session inside an outer transaction that is always rolled back.

    "create_savepoint": session.commit()/rollback() only touch a savepoint, so a
    failed INSERT can be rolled back and the test can go on.
    """
    with engine.connect() as conn:
        outer = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
            yield s
        outer.rollback()


# -----------------------------------------------------------------------------
# Helpers to build rows
# -----------------------------------------------------------------------------
def add_disease(s: Session, disease_id: str = "blast") -> Disease:
    d = Disease(id=disease_id, name_en=disease_id.title(), plant_part="leaf")
    s.add(d)
    s.flush()
    return d


def add_question(s: Session, qid: str = "q_shape", options: tuple[str, ...] = ("a", "b")) -> SymptomQuestion:
    q = SymptomQuestion(id=qid, text_key=f"q.{qid}")
    s.add(q)
    s.flush()
    for opt in options:
        s.add(QuestionOption(question_id=qid, option_id=opt, label_key=f"opt.{qid}.{opt}"))
    s.flush()
    return q


def add_field(s: Session) -> Field:
    farmer = Farmer(phone=f"+91{uuid.uuid4().int % 10**10:010d}", district="Palakkad")
    s.add(farmer)
    s.flush()
    field = Field(farmer_id=farmer.id, lat=Decimal("10.786"), lon=Decimal("76.654"), area_ha=Decimal("0.5"))
    s.add(field)
    s.flush()
    return field


def add_case(s: Session, field: Field, state: CaseState = CaseState.NEW) -> Case:
    c = Case(field_id=field.id, state=state)
    s.add(c)
    s.flush()
    return c


def count(s: Session, model: type[models.Base]) -> int:
    return len(s.scalars(select(model)).all())


# -----------------------------------------------------------------------------
# Migrations
# -----------------------------------------------------------------------------
def test_upgrade_downgrade_upgrade(test_db_url: str) -> None:
    cfg = alembic_config(test_db_url)
    eng = create_engine(test_db_url)
    try:
        command.downgrade(cfg, "base")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert set(insp.get_table_names()) == {"alembic_version"}
            assert insp.get_enums() == []

        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            insp = inspect(conn)
            assert set(insp.get_table_names()) == ALL_TABLES | {"alembic_version"}
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0001"
    finally:
        eng.dispose()


def test_models_match_migrated_database(engine: Engine) -> None:
    """Models and migration agree on tables, columns, types, NULLs, FKs, indexes, comments.

    (scripts/schema_diff.sh checks migration vs schema.sql; this checks models vs migration.)
    Alembic's compare does not look at CHECK constraints or server defaults: see the next test.
    """
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), models.Base.metadata)
    assert diff == []


CATALOG_QUERIES = {
    "constraints": """
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
        FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND conrelid <> 0
          AND conrelid::regclass::text <> 'alembic_version'
    """,
    "defaults": """
        SELECT table_name, column_name, column_default FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name <> 'alembic_version'
    """,
}


def catalog(eng: Engine) -> dict[str, set[tuple[str, ...]]]:
    with eng.connect() as conn:
        return {k: {tuple(r) for r in conn.execute(text(q))} for k, q in CATALOG_QUERIES.items()}


def test_models_build_same_constraints_and_defaults_as_migration(engine: Engine) -> None:
    """Build a database from the models alone and compare PostgreSQL's own view of both."""
    admin_url = get_settings().database_url
    server = admin_url.rpartition("/")[0]
    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {MODELS_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {MODELS_DB}")
    models_engine = create_engine(sqlalchemy_url(f"{server}/{MODELS_DB}"))
    try:
        with models_engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
            for enum_type in models.ALL_ENUM_TYPES:
                postgresql.ENUM(*enum_type.enums, name=enum_type.name).create(conn)
            models.Base.metadata.create_all(conn)
        from_models, from_migration = catalog(models_engine), catalog(engine)
    finally:
        models_engine.dispose()
    for kind in CATALOG_QUERIES:
        assert from_models[kind] == from_migration[kind], kind


# -----------------------------------------------------------------------------
# CHECK constraints
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("p", [Decimal(0), Decimal(1)])
def test_likelihood_p_must_be_strictly_between_0_and_1(session: Session, p: Decimal) -> None:
    add_disease(session)
    add_question(session)
    session.add(Likelihood(disease_id="blast", question_id="q_shape", option_id="a", level=LikelihoodLevel.often, p=p))
    with pytest.raises(IntegrityError, match="likelihoods_p_check"):
        session.flush()


def test_likelihood_p_inside_range_is_accepted(session: Session) -> None:
    add_disease(session)
    add_question(session)
    session.add(
        Likelihood(disease_id="blast", question_id="q_shape", option_id="a", level=LikelihoodLevel.often, p=Decimal("0.5"))
    )
    session.flush()


# -----------------------------------------------------------------------------
# One open case per field (partial unique index)
# -----------------------------------------------------------------------------
def test_second_open_case_on_same_field_is_rejected(session: Session) -> None:
    field = add_field(session)
    add_case(session, field, CaseState.ASKING)
    with pytest.raises(IntegrityError, match="uq_cases_one_open_per_field"):
        add_case(session, field, CaseState.NEW)


@pytest.mark.parametrize("closed_state", [CaseState.CLOSED, CaseState.ESCALATED, CaseState.SUPERSEDED])
def test_new_case_allowed_once_previous_is_closed(session: Session, closed_state: CaseState) -> None:
    field = add_field(session)
    add_case(session, field, closed_state)
    add_case(session, field, CaseState.NEW)  # no error


def test_open_cases_on_different_fields_are_allowed(session: Session) -> None:
    add_case(session, add_field(session))
    add_case(session, add_field(session))  # no error


# -----------------------------------------------------------------------------
# ON DELETE behaviour (deletes are plain SQL DELETEs: the database does the work)
# -----------------------------------------------------------------------------
def test_deleting_farmer_cascades_to_fields_cases_and_case_children(session: Session) -> None:
    field = add_field(session)
    case = add_case(session, field)
    session.add_all(
        [
            CaseEvent(case_id=case.id, type="photo"),
            CaseImage(case_id=case.id, kind="diagnosis", storage_key="k", sha256="0" * 64),
            Plan(case_id=case.id, plan={}, plan_schema_version="1"),
            Followup(case_id=case.id, day=7, status=FollowupStatus.stable),
            Escalation(case_id=case.id, packet={}),
        ]
    )
    session.flush()

    session.execute(delete(Farmer).where(Farmer.id == field.farmer_id))
    session.expunge_all()

    for model in (Field, Case, CaseEvent, CaseImage, Plan, Followup, Escalation):
        assert count(session, model) == 0, model.__tablename__


def test_deleting_disease_cascades_to_knowledge_rows(session: Session) -> None:
    add_disease(session)
    add_question(session)
    session.add_all(
        [
            Likelihood(disease_id="blast", question_id="q_shape", option_id="a", level="often", p=Decimal("0.6")),
            Treatment(id="t1", disease_id="blast", type="cultural", pop_ref="KAU-POP p.1"),
            PreventiveMeasure(id="pm1", disease_id="blast", text_key="prev.x"),
        ]
    )
    session.flush()

    session.execute(delete(Disease).where(Disease.id == "blast"))
    session.expunge_all()

    for model in (Likelihood, Treatment, PreventiveMeasure):
        assert count(session, model) == 0, model.__tablename__
    assert count(session, QuestionOption) == 2  # questions do not belong to a disease


def test_deleting_question_cascades_to_options_and_likelihoods(session: Session) -> None:
    add_disease(session)
    add_question(session)
    session.add(Likelihood(disease_id="blast", question_id="q_shape", option_id="a", level="often", p=Decimal("0.6")))
    session.flush()

    session.execute(delete(SymptomQuestion).where(SymptomQuestion.id == "q_shape"))
    session.expunge_all()

    assert count(session, QuestionOption) == 0
    assert count(session, Likelihood) == 0
    assert count(session, Disease) == 1


def test_deleting_disease_used_as_case_diagnosis_is_restricted(session: Session) -> None:
    add_disease(session)
    case = add_case(session, add_field(session))
    case.diagnosis = "blast"
    session.flush()

    with pytest.raises(IntegrityError, match="cases_diagnosis_fkey"):
        session.execute(delete(Disease).where(Disease.id == "blast"))


def test_deleting_newer_case_sets_superseded_by_to_null(session: Session) -> None:
    old = add_case(session, add_field(session), CaseState.SUPERSEDED)
    new = add_case(session, add_field(session))
    old.superseded_by = new.id
    session.flush()

    session.execute(delete(Case).where(Case.id == new.id))
    session.expunge_all()

    assert session.get(Case, old.id).superseded_by is None


# -----------------------------------------------------------------------------
# Enums: Python enums == database enums == schema.sql
# -----------------------------------------------------------------------------
def enums_in_schema_sql() -> dict[str, list[str]]:
    sql = SCHEMA_SQL.read_text(encoding="utf-8")
    found = re.findall(r"CREATE TYPE\s+(\w+)\s+AS ENUM\s*\(([^)]*)\)", sql)
    return {name: re.findall(r"'([^']*)'", body) for name, body in found}


def test_enum_values_match_schema_sql(engine: Engine) -> None:
    expected = enums_in_schema_sql()
    assert len(expected) == 12

    in_models = {t.name: list(t.enums) for t in models.ALL_ENUM_TYPES}
    assert in_models == expected

    with engine.connect() as conn:
        in_db = {e["name"]: e["labels"] for e in inspect(conn).get_enums()}
    assert in_db == expected
