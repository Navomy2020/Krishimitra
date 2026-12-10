"""SQLAlchemy 2.0 models: one class per table in docs/contracts/schema.sql.

schema.sql is the source of truth. Table, column, enum, constraint and index
names here are copied from it (constraint names are the ones PostgreSQL gives
the unnamed constraints in schema.sql), so `scripts/schema_diff.sh` can prove
the migration builds exactly the contract.

Not expressible in models, created by the migration instead:
  - extension pgcrypto (for gen_random_uuid())
  - functions set_updated_at() / forbid_update() and their triggers
  - COMMENT ON TYPE case_state and COMMENT ON INDEX uq_cases_one_open_per_field
"""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Same names PostgreSQL picks for unnamed constraints, e.g. fields_farmer_id_fkey.
NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# -----------------------------------------------------------------------------
# Enumerated types (same names and values as schema.sql)
# -----------------------------------------------------------------------------
class PlantPart(enum.StrEnum):
    leaf = "leaf"
    stem = "stem"
    panicle = "panicle"
    hill = "hill"


class LikelihoodLevel(enum.StrEnum):
    always = "always"
    often = "often"
    sometimes = "sometimes"
    rarely = "rarely"


class TreatmentType(enum.StrEnum):
    chemical = "chemical"
    biological = "biological"
    cultural = "cultural"


class ApplicationMethod(enum.StrEnum):
    spray = "spray"
    soil = "soil"
    seed = "seed"


class LanguageCode(enum.StrEnum):
    ml = "ml"
    en = "en"


class SeasonCode(enum.StrEnum):
    virippu = "virippu"
    mundakan = "mundakan"
    puncha = "puncha"


class PlanPreference(enum.StrEnum):
    organic = "organic"
    chemical = "chemical"
    any = "any"


class CaseState(enum.StrEnum):
    NEW = "NEW"
    RETAKE = "RETAKE"
    GATED = "GATED"
    PREDICTED = "PREDICTED"
    ASKING = "ASKING"
    CONFIRMED = "CONFIRMED"
    PLAN_ISSUED = "PLAN_ISSUED"
    FOLLOW_UP = "FOLLOW_UP"
    CLOSED = "CLOSED"
    ESCALATED = "ESCALATED"
    SUPERSEDED = "SUPERSEDED"


class CaseEventType(enum.StrEnum):
    photo = "photo"
    gate_result = "gate_result"
    prediction = "prediction"
    question = "question"
    answer = "answer"
    transition = "transition"
    plan = "plan"
    followup = "followup"
    escalation = "escalation"


class ImageKind(enum.StrEnum):
    diagnosis = "diagnosis"
    followup = "followup"
    retake = "retake"


class FollowupStatus(enum.StrEnum):
    improving = "improving"
    stable = "stable"
    worsening = "worsening"
    not_treated = "not_treated"


class EscalationStatus(enum.StrEnum):
    open = "open"
    seen = "seen"
    closed = "closed"


def pg_enum(py_enum: type[enum.StrEnum], name: str) -> ENUM:
    """PostgreSQL enum type that stores the Python enum's values.

    create_type=False: the migration creates the types, the models only use them.
    """
    return ENUM(
        py_enum,
        name=name,
        values_callable=lambda e: [m.value for m in e],
        create_type=False,
    )


plant_part_type = pg_enum(PlantPart, "plant_part")
likelihood_level_type = pg_enum(LikelihoodLevel, "likelihood_level")
treatment_type_type = pg_enum(TreatmentType, "treatment_type")
application_method_type = pg_enum(ApplicationMethod, "application_method")
language_code_type = pg_enum(LanguageCode, "language_code")
season_code_type = pg_enum(SeasonCode, "season_code")
plan_preference_type = pg_enum(PlanPreference, "plan_preference")
case_state_type = pg_enum(CaseState, "case_state")
case_event_type_type = pg_enum(CaseEventType, "case_event_type")
image_kind_type = pg_enum(ImageKind, "image_kind")
followup_status_type = pg_enum(FollowupStatus, "followup_status")
escalation_status_type = pg_enum(EscalationStatus, "escalation_status")

ALL_ENUM_TYPES = (
    plant_part_type,
    likelihood_level_type,
    treatment_type_type,
    application_method_type,
    language_code_type,
    season_code_type,
    plan_preference_type,
    case_state_type,
    case_event_type_type,
    image_kind_type,
    followup_status_type,
    escalation_status_type,
)

# Open states = all except these (see uq_cases_one_open_per_field).
CLOSED_CASE_STATES = (CaseState.CLOSED, CaseState.ESCALATED, CaseState.SUPERSEDED)


# Reusable column helpers -----------------------------------------------------
def created_at_col() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def updated_at_col() -> Mapped[datetime]:
    """Kept current by the set_updated_at() trigger (created in the migration)."""
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def uuid_pk_col() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))


# =============================================================================
# A) KNOWLEDGE TABLES (filled by member B's seed script; TEXT PKs)
# =============================================================================
class Disease(Base):
    __tablename__ = "diseases"
    __table_args__ = (
        CheckConstraint("id = 'normal' OR plant_part IS NOT NULL", name="diseases_check"),
        {"comment": "Rice disease catalogue. Knowledge data, seeded from spreadsheets."},
    )

    id: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
        comment="Stable human-readable id. MUST equal an entry in disease_classifier_v1/class_names.json (checked by seed script, not by DB).",
    )
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_ml: Mapped[str | None] = mapped_column(Text, comment="Malayalam name; NULL until translated.")
    pathogen: Mapped[str | None] = mapped_column(Text)
    plant_part: Mapped[PlantPart | None] = mapped_column(
        plant_part_type,
        comment="Main plant part where symptoms show; drives which photo the engine may request.",
    )
    pop_ref: Mapped[str | None] = mapped_column(
        Text,
        comment="Citation into the KAU Package of Practices. NULL when POP does not cover the class (see data/sources/GAPS.md).",
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class SymptomQuestion(Base):
    __tablename__ = "symptom_questions"
    __table_args__ = (
        Index("ix_symptom_questions_separates", "separates", postgresql_using="gin"),
        {"comment": "Clarifying questions the Bayesian engine may ask."},
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    text_key: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Message key (e.g. q.lesion_shape), never a sentence. Member D renders it."
    )
    image_hint_url: Mapped[str | None] = mapped_column(Text)
    separates: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        nullable=False,
        server_default=text("'{}'"),
        comment="diseases.id values this question helps separate. Array, so no FK; seed script validates ids.",
    )
    evidence_ref: Mapped[str | None] = mapped_column(
        Text,
        comment="Citation for the symptom difference the question separates (e.g. KAU-POP p.32-33). Internal only, never shown to farmers. NULL allowed in the DB; check_samples.py requires it in the CSV.",
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class QuestionOption(Base):
    __tablename__ = "question_options"
    __table_args__ = (
        {"comment": "Answer options per question, normalised from the diagram options[] so likelihoods can FK to them."},
    )

    question_id: Mapped[str] = mapped_column(
        Text, ForeignKey("symptom_questions.id", ondelete="CASCADE"), primary_key=True
    )
    option_id: Mapped[str] = mapped_column(Text, primary_key=True)
    label_key: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Message key for the option label, never a sentence."
    )
    image_hint_url: Mapped[str | None] = mapped_column(Text)


class Likelihood(Base):
    __tablename__ = "likelihoods"
    __table_args__ = (
        CheckConstraint("p > 0 AND p < 1", name="likelihoods_p_check"),
        ForeignKeyConstraint(
            ["question_id", "option_id"],
            ["question_options.question_id", "question_options.option_id"],
            ondelete="CASCADE",
        ),
        Index("ix_likelihoods_question_option", "question_id", "option_id"),
        Index("ix_likelihoods_disease", "disease_id"),
        {"comment": "P(option | disease) for each question; the engine's likelihood table."},
    )

    disease_id: Mapped[str] = mapped_column(Text, ForeignKey("diseases.id", ondelete="CASCADE"), primary_key=True)
    question_id: Mapped[str] = mapped_column(Text, primary_key=True)
    option_id: Mapped[str] = mapped_column(Text, primary_key=True)
    level: Mapped[LikelihoodLevel] = mapped_column(
        likelihood_level_type,
        nullable=False,
        comment="Expert wording (always/often/sometimes/rarely) before numeric normalisation.",
    )
    p: Mapped[Decimal] = mapped_column(
        Numeric(6, 5),
        nullable=False,
        comment='Normalised probability, strictly between 0 and 1. NOTE: "p sums to 1 per (disease, question)" cannot be a CHECK constraint; the B5 seed script validates it.',
    )
    pop_ref: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(Text, comment="Name of expert reviewer. NULL = not expert-reviewed.")
    created_at: Mapped[datetime] = created_at_col()


class Treatment(Base):
    __tablename__ = "treatments"
    __table_args__ = (
        CheckConstraint("rate_per_l IS NULL OR rate_per_l >= 0", name="treatments_rate_per_l_check"),
        CheckConstraint("rate_per_ha IS NULL OR rate_per_ha >= 0", name="treatments_rate_per_ha_check"),
        CheckConstraint("water_l_per_ha IS NULL OR water_l_per_ha > 0", name="treatments_water_l_per_ha_check"),
        CheckConstraint("repeat_days IS NULL OR repeat_days > 0", name="treatments_repeat_days_check"),
        CheckConstraint("phi_days IS NULL OR phi_days >= 0", name="treatments_phi_days_check"),
        CheckConstraint("stage_min IS NULL OR stage_min >= 0", name="treatments_stage_min_check"),
        CheckConstraint("stage_max IS NULL OR stage_max >= 0", name="treatments_stage_max_check"),
        CheckConstraint(
            "stage_min IS NULL OR stage_max IS NULL OR stage_min <= stage_max", name="treatments_check"
        ),
        CheckConstraint(
            "type = 'cultural' OR (application IS NOT NULL AND product IS NOT NULL)", name="treatments_check1"
        ),
        CheckConstraint(
            "rate_per_ha_max IS NULL OR (rate_per_ha IS NOT NULL AND rate_per_ha_max >= rate_per_ha)",
            name="treatments_check2",
        ),
        Index("ix_treatments_disease", "disease_id"),
        Index("ix_treatments_type_organic", "disease_id", "type", "organic"),
        {"comment": "Deterministic treatment options from KAU POP. Doses are NUMERIC, never float."},
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    disease_id: Mapped[str] = mapped_column(Text, ForeignKey("diseases.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[TreatmentType] = mapped_column(treatment_type_type, nullable=False)
    application: Mapped[ApplicationMethod | None] = mapped_column(
        application_method_type, comment="How it is applied. Required unless type = cultural."
    )
    product: Mapped[str | None] = mapped_column(Text)
    rate_per_l: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    rate_per_ha: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    rate_per_ha_max: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 3), comment="Upper value of a POP dose range; rate_per_ha is the lower value."
    )
    rate_unit: Mapped[str | None] = mapped_column(
        Text, comment="Unit of rate_per_l / rate_per_ha / rate_per_ha_max (e.g. g, ml, kg)."
    )
    water_l_per_ha: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 3), comment="Spray fluid volume in litres per hectare; NULL if POP gives none."
    )
    repeat_days: Mapped[int | None] = mapped_column(Integer, comment="Days between repeat applications.")
    phi_days: Mapped[int | None] = mapped_column(
        Integer, comment="Pre-harvest interval: days that must pass between last application and harvest."
    )
    stage_min: Mapped[int | None] = mapped_column(Integer, comment="Earliest crop stage, in days after sowing.")
    stage_max: Mapped[int | None] = mapped_column(Integer, comment="Latest crop stage, in days after sowing.")
    organic: Mapped[bool | None] = mapped_column(
        Boolean, comment="NULL = unknown. Never treat NULL as organic or as non-organic."
    )
    pop_ref: Mapped[str] = mapped_column(Text, nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(Text, comment="Expert reviewer. NULL = not expert-reviewed.")
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class PreventiveMeasure(Base):
    __tablename__ = "preventive_measures"
    __table_args__ = (
        Index("ix_preventive_measures_disease", "disease_id"),
        {"comment": "Preventive advice per disease."},
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    disease_id: Mapped[str] = mapped_column(Text, ForeignKey("diseases.id", ondelete="CASCADE"), nullable=False)
    text_key: Mapped[str] = mapped_column(Text, nullable=False, comment="Message key, never a sentence.")
    pop_ref: Mapped[str | None] = mapped_column(Text)


# =============================================================================
# B) FARMER & CASE TABLES (UUID PKs)
# =============================================================================
class Farmer(Base):
    __tablename__ = "farmers"
    __table_args__ = (
        UniqueConstraint("phone"),
        Index("ix_farmers_district", "district"),
        {"comment": "Registered farmers. Personal data (phone)."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    phone: Mapped[str] = mapped_column(
        Text, nullable=False, comment="E.164 format, e.g. +919876543210 (ASSUMPTION; see DECISIONS.md)."
    )
    district: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Kerala district name; used to route KVK escalation."
    )
    language: Mapped[LanguageCode] = mapped_column(
        language_code_type,
        nullable=False,
        server_default=text("'ml'"),
        comment="UI language for rendering message keys.",
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Field(Base):
    __tablename__ = "fields"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90 AND 90", name="fields_lat_check"),
        CheckConstraint("lon BETWEEN -180 AND 180", name="fields_lon_check"),
        CheckConstraint("area_ha > 0", name="fields_area_ha_check"),
        Index("ix_fields_farmer", "farmer_id"),
        {"comment": "A farmer's paddy field. Sowing date and season feed the engine's context prior."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False
    )
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False, comment="Latitude, degrees (no PostGIS).")
    lon: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False, comment="Longitude, degrees (no PostGIS).")
    area_ha: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), nullable=False, comment="Area in hectares; scales per-ha doses in the plan."
    )
    variety: Mapped[str | None] = mapped_column(Text, comment="Rice variety name, free text (e.g. Uma).")
    sowing_date: Mapped[date | None] = mapped_column(Date)
    season: Mapped[SeasonCode | None] = mapped_column(
        season_code_type, comment="virippu / mundakan / puncha (Kerala rice seasons)."
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint("questions_asked BETWEEN 0 AND 3", name="cases_questions_asked_check"),
        CheckConstraint(
            "severity_pct IS NULL OR severity_pct BETWEEN 0 AND 100", name="cases_severity_pct_check"
        ),
        CheckConstraint("days_to_harvest IS NULL OR days_to_harvest >= 0", name="cases_days_to_harvest_check"),
        Index("ix_cases_field", "field_id"),
        Index("ix_cases_state", "state"),
        Index("ix_cases_diagnosis", "diagnosis"),
        Index("ix_cases_superseded_by", "superseded_by"),
        Index("ix_cases_created_at", "created_at"),
        # ASSUMPTION (see DECISIONS.md): at most ONE open case per field.
        Index(
            "uq_cases_one_open_per_field",
            "field_id",
            unique=True,
            postgresql_where=text("state NOT IN ('CLOSED', 'ESCALATED', 'SUPERSEDED')"),
        ),
        {"comment": "One diagnosis episode for a field; state machine = case_state."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    state: Mapped[CaseState] = mapped_column(case_state_type, nullable=False, server_default=text("'NEW'"))
    top3: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, comment="CNN top-3 after temperature scaling: [{disease_id, prob}, ...]."
    )
    posterior: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, comment="Current Bayesian posterior: {disease_id: prob, ...}."
    )
    engine_state: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        comment="Opaque blob returned by the Q&A engine; the gateway stores and replays it, never parses it.",
    )
    questions_asked: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
        comment="Number of clarifying questions asked so far; hard cap 3.",
    )
    diagnosis: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("diseases.id", ondelete="RESTRICT"),
        comment="Confirmed disease; NULL until CONFIRMED.",
    )
    severity_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), comment="Estimated severity 0-100; NULL if not estimated."
    )
    superseded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cases.id", ondelete="SET NULL"),
        comment="Newer case that replaced this one (state SUPERSEDED).",
    )
    preference: Mapped[PlanPreference | None] = mapped_column(
        plan_preference_type,
        comment="Farmer's treatment preference, asked before the plan; NULL = not asked yet.",
    )
    days_to_harvest: Mapped[int | None] = mapped_column(
        Integer,
        comment="Days to expected harvest as answered with preference; NULL = farmer does not know (or not asked yet).",
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class CaseEvent(Base):
    """Append-only: UPDATE is blocked by the trg_case_events_no_update trigger."""

    __tablename__ = "case_events"
    __table_args__ = (
        Index("ix_case_events_case_ts", "case_id", "ts"),
        Index("ix_case_events_type", "type"),
        {"comment": "Append-only audit log of everything that happens to a case. UPDATE is blocked by trigger."},
    )

    # BigInteger + primary key -> BIGSERIAL, as in schema.sql.
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    type: Mapped[CaseEventType] = mapped_column(case_event_type_type, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
        comment="Event-specific JSON (shape per type, documented in DECISIONS.md/openapi).",
    )


class CaseImage(Base):
    __tablename__ = "case_images"
    __table_args__ = (
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="case_images_sha256_check"),
        CheckConstraint("width > 0", name="case_images_width_check"),
        CheckConstraint("height > 0", name="case_images_height_check"),
        Index("ix_case_images_case", "case_id"),
        Index("ix_case_images_sha256", "sha256"),
        {"comment": "Photo metadata. Bytes live in MinIO/S3; only the key is stored here."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[ImageKind] = mapped_column(image_kind_type, nullable=False)
    plant_part: Mapped[PlantPart | None] = mapped_column(plant_part_type, comment="Part shown in the photo, if known.")
    storage_key: Mapped[str] = mapped_column(Text, nullable=False, comment="Object-store key (S3/MinIO).")
    sha256: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Lowercase hex SHA-256 of the stored bytes; used for dedup/integrity."
    )
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at_col()


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        Index("ix_plans_case", "case_id", "created_at"),
        Index("ix_plans_next_check", "next_check_date"),
        {"comment": "Treatment plan issued for a case (deterministic, from KAU POP)."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    plan: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, comment="Validated against member B's plan.schema.json before insert (app-level)."
    )
    plan_schema_version: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Version of plan.schema.json the plan conforms to."
    )
    next_check_date: Mapped[date | None] = mapped_column(
        Date, comment="Date of the next follow-up (Day 7 / Day 14)."
    )
    created_at: Mapped[datetime] = created_at_col()


class Followup(Base):
    __tablename__ = "followups"
    __table_args__ = (
        CheckConstraint("day IN (7, 14)", name="followups_day_check"),
        UniqueConstraint("case_id", "day"),
        Index("ix_followups_case", "case_id"),
        {"comment": "Follow-up check-ins after the plan is issued."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="Days since plan issue: 7 or 14 (Day 14 pending meeting decision)."
    )
    answers: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
        comment="Check-in answers, shaped as FollowupAnswers in openapi.yaml.",
    )
    status: Mapped[FollowupStatus] = mapped_column(followup_status_type, nullable=False)
    created_at: Mapped[datetime] = created_at_col()


class Escalation(Base):
    __tablename__ = "escalations"
    __table_args__ = (
        Index("ix_escalations_case", "case_id"),
        Index("ix_escalations_status", "status"),
        {"comment": "Hand-off to KVK / agricultural expert."},
    )

    id: Mapped[uuid.UUID] = uuid_pk_col()
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    packet: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, comment="Snapshot sent to the expert: photos (keys), answers, posterior, plan."
    )
    status: Mapped[EscalationStatus] = mapped_column(
        escalation_status_type, nullable=False, server_default=text("'open'")
    )
    created_at: Mapped[datetime] = created_at_col()
