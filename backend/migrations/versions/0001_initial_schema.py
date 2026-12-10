"""Initial schema: exactly docs/contracts/schema.sql (Day 0 contract).

Revision ID: 0001
Revises:
Create Date: 2026-12-10

Self-contained on purpose (does not import app.db.models): a migration is a
frozen record and must not change when the models change later.
scripts/schema_diff.sh proves this builds the same schema as schema.sql.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# -----------------------------------------------------------------------------
# Enumerated types (create_type=False: created explicitly in upgrade())
# -----------------------------------------------------------------------------
ENUMS = {
    "plant_part": ("leaf", "stem", "panicle", "hill"),
    "likelihood_level": ("always", "often", "sometimes", "rarely"),
    "treatment_type": ("chemical", "biological", "cultural"),
    "application_method": ("spray", "soil", "seed"),
    "language_code": ("ml", "en"),
    "season_code": ("virippu", "mundakan", "puncha"),
    "plan_preference": ("organic", "chemical", "any"),
    "case_state": (
        "NEW", "RETAKE", "GATED", "PREDICTED", "ASKING",
        "CONFIRMED", "PLAN_ISSUED", "FOLLOW_UP",
        "CLOSED", "ESCALATED", "SUPERSEDED",
    ),
    "case_event_type": (
        "photo", "gate_result", "prediction", "question",
        "answer", "transition", "plan", "followup", "escalation",
    ),
    "image_kind": ("diagnosis", "followup", "retake"),
    "followup_status": ("improving", "stable", "worsening", "not_treated"),
    "escalation_status": ("open", "seen", "closed"),
}  # fmt: skip


def enum(name: str) -> postgresql.ENUM:
    return postgresql.ENUM(*ENUMS[name], name=name, create_type=False)


def created_at() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def updated_at() -> sa.Column:
    return sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def uuid_pk() -> sa.Column:
    return sa.Column(
        "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def case_fk() -> sa.Column:
    return sa.Column(
        "case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )


# Function bodies copied byte-for-byte from schema.sql: PostgreSQL stores the
# body text as written, so different indentation would show up as drift.
SET_UPDATED_AT_FN = """CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END $$"""

FORBID_UPDATE_FN = """CREATE FUNCTION forbid_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
END $$"""

# Tables whose updated_at is kept current by the set_updated_at() trigger.
UPDATED_AT_TABLES = ("diseases", "symptom_questions", "treatments", "farmers", "fields", "cases")


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")  # gen_random_uuid()

    bind = op.get_bind()
    for name, values in ENUMS.items():
        postgresql.ENUM(*values, name=name).create(bind)
    op.execute(
        "COMMENT ON TYPE case_state IS 'Case lifecycle. Open states = all except CLOSED, ESCALATED, "
        "SUPERSEDED (see uq_cases_one_open_per_field).'"
    )

    op.execute(SET_UPDATED_AT_FN)

    # =========================================================================
    # A) KNOWLEDGE TABLES (TEXT PKs)
    # =========================================================================
    op.create_table(
        "diseases",
        sa.Column(
            "id",
            sa.Text,
            nullable=False,
            comment="Stable human-readable id. MUST equal an entry in disease_classifier_v1/class_names.json "
            "(checked by seed script, not by DB).",
        ),
        sa.Column("name_en", sa.Text, nullable=False),
        sa.Column("name_ml", sa.Text, comment="Malayalam name; NULL until translated."),
        sa.Column("pathogen", sa.Text),
        sa.Column(
            "plant_part",
            enum("plant_part"),
            comment="Main plant part where symptoms show; drives which photo the engine may request.",
        ),
        sa.Column(
            "pop_ref",
            sa.Text,
            comment="Citation into the KAU Package of Practices. NULL when POP does not cover the class "
            "(see data/sources/GAPS.md).",
        ),
        created_at(),
        updated_at(),
        sa.PrimaryKeyConstraint("id", name="diseases_pkey"),
        sa.CheckConstraint("id = 'normal' OR plant_part IS NOT NULL", name="diseases_check"),
        comment="Rice disease catalogue. Knowledge data, seeded from spreadsheets.",
    )

    op.create_table(
        "symptom_questions",
        sa.Column("id", sa.Text),
        sa.Column(
            "text_key",
            sa.Text,
            nullable=False,
            comment="Message key (e.g. q.lesion_shape), never a sentence. Member D renders it.",
        ),
        sa.Column("image_hint_url", sa.Text),
        sa.Column(
            "separates",
            postgresql.ARRAY(sa.Text),
            nullable=False,
            server_default=sa.text("'{}'"),
            comment="diseases.id values this question helps separate. Array, so no FK; seed script validates ids.",
        ),
        sa.Column(
            "evidence_ref",
            sa.Text,
            comment="Citation for the symptom difference the question separates (e.g. KAU-POP p.32-33). "
            "Internal only, never shown to farmers. NULL allowed in the DB; check_samples.py requires it in the CSV.",
        ),
        created_at(),
        updated_at(),
        sa.PrimaryKeyConstraint("id", name="symptom_questions_pkey"),
        comment="Clarifying questions the Bayesian engine may ask.",
    )
    op.create_index("ix_symptom_questions_separates", "symptom_questions", ["separates"], postgresql_using="gin")

    op.create_table(
        "question_options",
        sa.Column("question_id", sa.Text, nullable=False),
        sa.Column("option_id", sa.Text, nullable=False),
        sa.Column("label_key", sa.Text, nullable=False, comment="Message key for the option label, never a sentence."),
        sa.Column("image_hint_url", sa.Text),
        sa.PrimaryKeyConstraint("question_id", "option_id", name="question_options_pkey"),
        sa.ForeignKeyConstraint(
            ["question_id"], ["symptom_questions.id"], name="question_options_question_id_fkey", ondelete="CASCADE"
        ),
        comment="Answer options per question, normalised from the diagram options[] so likelihoods can FK to them.",
    )

    op.create_table(
        "likelihoods",
        sa.Column("disease_id", sa.Text, nullable=False),
        sa.Column("question_id", sa.Text, nullable=False),
        sa.Column("option_id", sa.Text, nullable=False),
        sa.Column(
            "level",
            enum("likelihood_level"),
            nullable=False,
            comment="Expert wording (always/often/sometimes/rarely) before numeric normalisation.",
        ),
        sa.Column(
            "p",
            sa.Numeric(6, 5),
            nullable=False,
            comment='Normalised probability, strictly between 0 and 1. NOTE: "p sums to 1 per (disease, question)" '
            "cannot be a CHECK constraint; the B5 seed script validates it.",
        ),
        sa.Column("pop_ref", sa.Text),
        sa.Column("reviewed_by", sa.Text, comment="Name of expert reviewer. NULL = not expert-reviewed."),
        created_at(),
        sa.PrimaryKeyConstraint("disease_id", "question_id", "option_id", name="likelihoods_pkey"),
        sa.ForeignKeyConstraint(
            ["disease_id"], ["diseases.id"], name="likelihoods_disease_id_fkey", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["question_id", "option_id"],
            ["question_options.question_id", "question_options.option_id"],
            name="likelihoods_question_id_option_id_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("p > 0 AND p < 1", name="likelihoods_p_check"),
        comment="P(option | disease) for each question; the engine's likelihood table.",
    )
    op.create_index("ix_likelihoods_question_option", "likelihoods", ["question_id", "option_id"])
    op.create_index("ix_likelihoods_disease", "likelihoods", ["disease_id"])

    op.create_table(
        "treatments",
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("disease_id", sa.Text, nullable=False),
        sa.Column("type", enum("treatment_type"), nullable=False),
        sa.Column(
            "application", enum("application_method"), comment="How it is applied. Required unless type = cultural."
        ),
        sa.Column("product", sa.Text),
        sa.Column("rate_per_l", sa.Numeric(10, 3)),
        sa.Column("rate_per_ha", sa.Numeric(10, 3)),
        sa.Column(
            "rate_per_ha_max",
            sa.Numeric(10, 3),
            comment="Upper value of a POP dose range; rate_per_ha is the lower value.",
        ),
        sa.Column("rate_unit", sa.Text, comment="Unit of rate_per_l / rate_per_ha / rate_per_ha_max (e.g. g, ml, kg)."),
        sa.Column(
            "water_l_per_ha",
            sa.Numeric(10, 3),
            comment="Spray fluid volume in litres per hectare; NULL if POP gives none.",
        ),
        sa.Column("repeat_days", sa.Integer, comment="Days between repeat applications."),
        sa.Column(
            "phi_days",
            sa.Integer,
            comment="Pre-harvest interval: days that must pass between last application and harvest.",
        ),
        sa.Column("stage_min", sa.Integer, comment="Earliest crop stage, in days after sowing."),
        sa.Column("stage_max", sa.Integer, comment="Latest crop stage, in days after sowing."),
        sa.Column("organic", sa.Boolean, comment="NULL = unknown. Never treat NULL as organic or as non-organic."),
        sa.Column("pop_ref", sa.Text, nullable=False),
        sa.Column("reviewed_by", sa.Text, comment="Expert reviewer. NULL = not expert-reviewed."),
        created_at(),
        updated_at(),
        sa.PrimaryKeyConstraint("id", name="treatments_pkey"),
        sa.ForeignKeyConstraint(["disease_id"], ["diseases.id"], name="treatments_disease_id_fkey", ondelete="CASCADE"),
        sa.CheckConstraint("rate_per_l IS NULL OR rate_per_l >= 0", name="treatments_rate_per_l_check"),
        sa.CheckConstraint("rate_per_ha IS NULL OR rate_per_ha >= 0", name="treatments_rate_per_ha_check"),
        sa.CheckConstraint("water_l_per_ha IS NULL OR water_l_per_ha > 0", name="treatments_water_l_per_ha_check"),
        sa.CheckConstraint("repeat_days IS NULL OR repeat_days > 0", name="treatments_repeat_days_check"),
        sa.CheckConstraint("phi_days IS NULL OR phi_days >= 0", name="treatments_phi_days_check"),
        sa.CheckConstraint("stage_min IS NULL OR stage_min >= 0", name="treatments_stage_min_check"),
        sa.CheckConstraint("stage_max IS NULL OR stage_max >= 0", name="treatments_stage_max_check"),
        sa.CheckConstraint("stage_min IS NULL OR stage_max IS NULL OR stage_min <= stage_max", name="treatments_check"),
        sa.CheckConstraint(
            "type = 'cultural' OR (application IS NOT NULL AND product IS NOT NULL)", name="treatments_check1"
        ),
        sa.CheckConstraint(
            "rate_per_ha_max IS NULL OR (rate_per_ha IS NOT NULL AND rate_per_ha_max >= rate_per_ha)",
            name="treatments_check2",
        ),
        comment="Deterministic treatment options from KAU POP. Doses are NUMERIC, never float.",
    )
    op.create_index("ix_treatments_disease", "treatments", ["disease_id"])
    op.create_index("ix_treatments_type_organic", "treatments", ["disease_id", "type", "organic"])

    op.create_table(
        "preventive_measures",
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("disease_id", sa.Text, nullable=False),
        sa.Column("text_key", sa.Text, nullable=False, comment="Message key, never a sentence."),
        sa.Column("pop_ref", sa.Text),
        sa.PrimaryKeyConstraint("id", name="preventive_measures_pkey"),
        sa.ForeignKeyConstraint(
            ["disease_id"], ["diseases.id"], name="preventive_measures_disease_id_fkey", ondelete="CASCADE"
        ),
        comment="Preventive advice per disease.",
    )
    op.create_index("ix_preventive_measures_disease", "preventive_measures", ["disease_id"])

    # =========================================================================
    # B) FARMER & CASE TABLES (UUID PKs)
    # =========================================================================
    op.create_table(
        "farmers",
        uuid_pk(),
        sa.Column(
            "phone", sa.Text, nullable=False, comment="E.164 format, e.g. +919876543210 (ASSUMPTION; see DECISIONS.md)."
        ),
        sa.Column("district", sa.Text, nullable=False, comment="Kerala district name; used to route KVK escalation."),
        sa.Column(
            "language",
            enum("language_code"),
            nullable=False,
            server_default=sa.text("'ml'"),
            comment="UI language for rendering message keys.",
        ),
        created_at(),
        updated_at(),
        sa.UniqueConstraint("phone", name="farmers_phone_key"),
        comment="Registered farmers. Personal data (phone).",
    )
    op.create_index("ix_farmers_district", "farmers", ["district"])

    op.create_table(
        "fields",
        uuid_pk(),
        sa.Column("farmer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False, comment="Latitude, degrees (no PostGIS)."),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False, comment="Longitude, degrees (no PostGIS)."),
        sa.Column("area_ha", sa.Numeric(10, 4), nullable=False, comment="Area in hectares; scales per-ha doses in the plan."),
        sa.Column("variety", sa.Text, comment="Rice variety name, free text (e.g. Uma)."),
        sa.Column("sowing_date", sa.Date),
        sa.Column("season", enum("season_code"), comment="virippu / mundakan / puncha (Kerala rice seasons)."),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["farmer_id"], ["farmers.id"], name="fields_farmer_id_fkey", ondelete="CASCADE"),
        sa.CheckConstraint("lat BETWEEN -90 AND 90", name="fields_lat_check"),
        sa.CheckConstraint("lon BETWEEN -180 AND 180", name="fields_lon_check"),
        sa.CheckConstraint("area_ha > 0", name="fields_area_ha_check"),
        comment="A farmer's paddy field. Sowing date and season feed the engine's context prior.",
    )
    op.create_index("ix_fields_farmer", "fields", ["farmer_id"])

    op.create_table(
        "cases",
        uuid_pk(),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("state", enum("case_state"), nullable=False, server_default=sa.text("'NEW'")),
        sa.Column("top3", postgresql.JSONB, comment="CNN top-3 after temperature scaling: [{disease_id, prob}, ...]."),
        sa.Column("posterior", postgresql.JSONB, comment="Current Bayesian posterior: {disease_id: prob, ...}."),
        sa.Column(
            "engine_state",
            postgresql.JSONB,
            comment="Opaque blob returned by the Q&A engine; the gateway stores and replays it, never parses it.",
        ),
        sa.Column(
            "questions_asked",
            sa.Integer,
            nullable=False,
            server_default=sa.text("0"),
            comment="Number of clarifying questions asked so far; hard cap 3.",
        ),
        sa.Column("diagnosis", sa.Text, comment="Confirmed disease; NULL until CONFIRMED."),
        sa.Column("severity_pct", sa.Numeric(5, 2), comment="Estimated severity 0-100; NULL if not estimated."),
        sa.Column(
            "superseded_by",
            postgresql.UUID(as_uuid=True),
            comment="Newer case that replaced this one (state SUPERSEDED).",
        ),
        sa.Column(
            "preference",
            enum("plan_preference"),
            comment="Farmer's treatment preference, asked before the plan; NULL = not asked yet.",
        ),
        sa.Column(
            "days_to_harvest",
            sa.Integer,
            comment="Days to expected harvest as answered with preference; "
            "NULL = farmer does not know (or not asked yet).",
        ),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["field_id"], ["fields.id"], name="cases_field_id_fkey", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["diagnosis"], ["diseases.id"], name="cases_diagnosis_fkey", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["superseded_by"], ["cases.id"], name="cases_superseded_by_fkey", ondelete="SET NULL"),
        sa.CheckConstraint("questions_asked BETWEEN 0 AND 3", name="cases_questions_asked_check"),
        sa.CheckConstraint("severity_pct IS NULL OR severity_pct BETWEEN 0 AND 100", name="cases_severity_pct_check"),
        sa.CheckConstraint("days_to_harvest IS NULL OR days_to_harvest >= 0", name="cases_days_to_harvest_check"),
        comment="One diagnosis episode for a field; state machine = case_state.",
    )
    op.create_index("ix_cases_field", "cases", ["field_id"])
    op.create_index("ix_cases_state", "cases", ["state"])
    op.create_index("ix_cases_diagnosis", "cases", ["diagnosis"])
    op.create_index("ix_cases_superseded_by", "cases", ["superseded_by"])
    op.create_index("ix_cases_created_at", "cases", ["created_at"])
    # ASSUMPTION (see DECISIONS.md): at most ONE open case per field (not per field + disease).
    op.create_index(
        "uq_cases_one_open_per_field",
        "cases",
        ["field_id"],
        unique=True,
        postgresql_where=sa.text("state NOT IN ('CLOSED', 'ESCALATED', 'SUPERSEDED')"),
    )
    op.execute("COMMENT ON INDEX uq_cases_one_open_per_field IS 'ASSUMPTION: one open case per field.'")

    op.create_table(
        "case_events",
        # BigInteger primary key -> BIGSERIAL, as in schema.sql.
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        case_fk(),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("type", enum("case_event_type"), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment="Event-specific JSON (shape per type, documented in DECISIONS.md/openapi).",
        ),
        comment="Append-only audit log of everything that happens to a case. UPDATE is blocked by trigger.",
    )
    op.create_index("ix_case_events_case_ts", "case_events", ["case_id", "ts"])
    op.create_index("ix_case_events_type", "case_events", ["type"])
    op.execute(FORBID_UPDATE_FN)
    op.execute(
        "CREATE TRIGGER trg_case_events_no_update BEFORE UPDATE ON case_events "
        "FOR EACH ROW EXECUTE FUNCTION forbid_update()"
    )

    op.create_table(
        "case_images",
        uuid_pk(),
        case_fk(),
        sa.Column("kind", enum("image_kind"), nullable=False),
        sa.Column("plant_part", enum("plant_part"), comment="Part shown in the photo, if known."),
        sa.Column("storage_key", sa.Text, nullable=False, comment="Object-store key (S3/MinIO)."),
        sa.Column(
            "sha256",
            sa.Text,
            nullable=False,
            comment="Lowercase hex SHA-256 of the stored bytes; used for dedup/integrity.",
        ),
        sa.Column("width", sa.Integer),
        sa.Column("height", sa.Integer),
        created_at(),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="case_images_sha256_check"),
        sa.CheckConstraint("width > 0", name="case_images_width_check"),
        sa.CheckConstraint("height > 0", name="case_images_height_check"),
        comment="Photo metadata. Bytes live in MinIO/S3; only the key is stored here.",
    )
    op.create_index("ix_case_images_case", "case_images", ["case_id"])
    op.create_index("ix_case_images_sha256", "case_images", ["sha256"])

    op.create_table(
        "plans",
        uuid_pk(),
        case_fk(),
        sa.Column(
            "plan",
            postgresql.JSONB,
            nullable=False,
            comment="Validated against member B's plan.schema.json before insert (app-level).",
        ),
        sa.Column(
            "plan_schema_version", sa.Text, nullable=False, comment="Version of plan.schema.json the plan conforms to."
        ),
        sa.Column("next_check_date", sa.Date, comment="Date of the next follow-up (Day 7 / Day 14)."),
        created_at(),
        comment="Treatment plan issued for a case (deterministic, from KAU POP).",
    )
    op.create_index("ix_plans_case", "plans", ["case_id", "created_at"])
    op.create_index("ix_plans_next_check", "plans", ["next_check_date"])

    op.create_table(
        "followups",
        uuid_pk(),
        case_fk(),
        sa.Column(
            "day",
            sa.Integer,
            nullable=False,
            comment="Days since plan issue: 7 or 14 (Day 14 pending meeting decision).",
        ),
        sa.Column(
            "answers",
            postgresql.JSONB,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment="Check-in answers, shaped as FollowupAnswers in openapi.yaml.",
        ),
        sa.Column("status", enum("followup_status"), nullable=False),
        created_at(),
        sa.CheckConstraint("day IN (7, 14)", name="followups_day_check"),
        sa.UniqueConstraint("case_id", "day", name="followups_case_id_day_key"),
        comment="Follow-up check-ins after the plan is issued.",
    )
    op.create_index("ix_followups_case", "followups", ["case_id"])

    op.create_table(
        "escalations",
        uuid_pk(),
        case_fk(),
        sa.Column(
            "packet",
            postgresql.JSONB,
            nullable=False,
            comment="Snapshot sent to the expert: photos (keys), answers, posterior, plan.",
        ),
        sa.Column("status", enum("escalation_status"), nullable=False, server_default=sa.text("'open'")),
        created_at(),
        comment="Hand-off to KVK / agricultural expert.",
    )
    op.create_index("ix_escalations_case", "escalations", ["case_id"])
    op.create_index("ix_escalations_status", "escalations", ["status"])

    # updated_at triggers
    for table in UPDATED_AT_TABLES:
        op.execute(
            f"CREATE TRIGGER trg_{table}_upd BEFORE UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )


def downgrade() -> None:
    # Children before parents; DROP TABLE also drops their indexes and triggers.
    for table in (
        "escalations",
        "followups",
        "plans",
        "case_images",
        "case_events",
        "cases",
        "fields",
        "farmers",
        "preventive_measures",
        "treatments",
        "likelihoods",
        "question_options",
        "symptom_questions",
        "diseases",
    ):
        op.drop_table(table)
    op.execute("DROP FUNCTION forbid_update()")
    op.execute("DROP FUNCTION set_updated_at()")
    bind = op.get_bind()
    for name in reversed(ENUMS):
        postgresql.ENUM(name=name).drop(bind)
    # pgcrypto is left installed: schema.sql uses IF NOT EXISTS, so it may predate us.
