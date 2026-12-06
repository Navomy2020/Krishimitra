-- =============================================================================
-- Krishimitra Crop Health Agent - PostgreSQL 16 schema (Day 0 contract)
-- Run with:  psql -v ON_ERROR_STOP=1 -f schema.sql
-- Conventions: snake_case; UUID PKs for farmer/case data; TEXT PKs for knowledge
-- data; TIMESTAMPTZ; JSONB for flexible payloads; NUMERIC for doses/areas.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- -----------------------------------------------------------------------------
-- Enumerated types
-- -----------------------------------------------------------------------------
CREATE TYPE plant_part       AS ENUM ('leaf', 'stem', 'panicle', 'hill');
CREATE TYPE likelihood_level AS ENUM ('always', 'often', 'sometimes', 'rarely');
CREATE TYPE treatment_type   AS ENUM ('chemical', 'biological', 'cultural');
CREATE TYPE application_method AS ENUM ('spray', 'soil', 'seed');
CREATE TYPE language_code    AS ENUM ('ml', 'en');
CREATE TYPE season_code      AS ENUM ('virippu', 'mundakan', 'puncha');
CREATE TYPE plan_preference  AS ENUM ('organic', 'chemical', 'any');
CREATE TYPE case_state       AS ENUM ('NEW', 'RETAKE', 'GATED', 'PREDICTED', 'ASKING',
                                      'CONFIRMED', 'PLAN_ISSUED', 'FOLLOW_UP',
                                      'CLOSED', 'ESCALATED', 'SUPERSEDED');
CREATE TYPE case_event_type  AS ENUM ('photo', 'gate_result', 'prediction', 'question',
                                      'answer', 'transition', 'plan', 'followup',
                                      'escalation');
CREATE TYPE image_kind       AS ENUM ('diagnosis', 'followup', 'retake');
CREATE TYPE followup_status  AS ENUM ('improving', 'stable', 'worsening', 'not_treated');
CREATE TYPE escalation_status AS ENUM ('open', 'seen', 'closed');

COMMENT ON TYPE case_state IS
  'Case lifecycle. Open states = all except CLOSED, ESCALATED, SUPERSEDED (see uq_cases_one_open_per_field).';

-- -----------------------------------------------------------------------------
-- Shared helper: keep updated_at current
-- -----------------------------------------------------------------------------
CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END $$;

-- =============================================================================
-- A) KNOWLEDGE TABLES (filled by member B's seed script; TEXT PKs)
-- =============================================================================

CREATE TABLE diseases (
  id         TEXT PRIMARY KEY,
  name_en    TEXT NOT NULL,
  name_ml    TEXT,
  pathogen   TEXT,
  plant_part plant_part,
  pop_ref    TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (id = 'normal' OR plant_part IS NOT NULL)
);
COMMENT ON TABLE  diseases IS 'Rice disease catalogue. Knowledge data, seeded from spreadsheets.';
COMMENT ON COLUMN diseases.id IS 'Stable human-readable id. MUST equal an entry in disease_classifier_v1/class_names.json (checked by seed script, not by DB).';
COMMENT ON COLUMN diseases.plant_part IS 'Main plant part where symptoms show; drives which photo the engine may request.';
COMMENT ON COLUMN diseases.pop_ref IS 'Citation into the KAU Package of Practices. NULL when POP does not cover the class (see data/sources/GAPS.md).';
COMMENT ON COLUMN diseases.name_ml IS 'Malayalam name; NULL until translated.';

CREATE TABLE symptom_questions (
  id             TEXT PRIMARY KEY,
  text_key       TEXT NOT NULL,
  image_hint_url TEXT,
  separates      TEXT[] NOT NULL DEFAULT '{}',
  evidence_ref   TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  symptom_questions IS 'Clarifying questions the Bayesian engine may ask.';
COMMENT ON COLUMN symptom_questions.evidence_ref IS 'Citation for the symptom difference the question separates (e.g. KAU-POP p.32-33). Internal only, never shown to farmers. NULL allowed in the DB; check_samples.py requires it in the CSV.';
COMMENT ON COLUMN symptom_questions.text_key IS 'Message key (e.g. q.lesion_shape), never a sentence. Member D renders it.';
COMMENT ON COLUMN symptom_questions.separates IS 'diseases.id values this question helps separate. Array, so no FK; seed script validates ids.';
CREATE INDEX ix_symptom_questions_separates ON symptom_questions USING GIN (separates);

CREATE TABLE question_options (
  question_id    TEXT NOT NULL REFERENCES symptom_questions(id) ON DELETE CASCADE,
  option_id      TEXT NOT NULL,
  label_key      TEXT NOT NULL,
  image_hint_url TEXT,
  PRIMARY KEY (question_id, option_id)
);
COMMENT ON TABLE  question_options IS 'Answer options per question, normalised from the diagram options[] so likelihoods can FK to them.';
COMMENT ON COLUMN question_options.label_key IS 'Message key for the option label, never a sentence.';

CREATE TABLE likelihoods (
  disease_id  TEXT NOT NULL REFERENCES diseases(id) ON DELETE CASCADE,
  question_id TEXT NOT NULL,
  option_id   TEXT NOT NULL,
  level       likelihood_level NOT NULL,
  p           NUMERIC(6,5) NOT NULL CHECK (p > 0 AND p < 1),
  pop_ref     TEXT,
  reviewed_by TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (disease_id, question_id, option_id),
  FOREIGN KEY (question_id, option_id)
    REFERENCES question_options(question_id, option_id) ON DELETE CASCADE
);
COMMENT ON TABLE  likelihoods IS 'P(option | disease) for each question; the engine''s likelihood table.';
COMMENT ON COLUMN likelihoods.level IS 'Expert wording (always/often/sometimes/rarely) before numeric normalisation.';
COMMENT ON COLUMN likelihoods.p IS 'Normalised probability, strictly between 0 and 1. NOTE: "p sums to 1 per (disease, question)" cannot be a CHECK constraint; the B5 seed script validates it.';
COMMENT ON COLUMN likelihoods.reviewed_by IS 'Name of expert reviewer. NULL = not expert-reviewed.';
CREATE INDEX ix_likelihoods_question_option ON likelihoods (question_id, option_id);
CREATE INDEX ix_likelihoods_disease ON likelihoods (disease_id);

CREATE TABLE treatments (
  id          TEXT PRIMARY KEY,
  disease_id  TEXT NOT NULL REFERENCES diseases(id) ON DELETE CASCADE,
  type        treatment_type NOT NULL,
  application application_method,
  product     TEXT,
  rate_per_l  NUMERIC(10,3) CHECK (rate_per_l  IS NULL OR rate_per_l  >= 0),
  rate_per_ha NUMERIC(10,3) CHECK (rate_per_ha IS NULL OR rate_per_ha >= 0),
  rate_per_ha_max NUMERIC(10,3),
  rate_unit   TEXT,
  water_l_per_ha  NUMERIC(10,3) CHECK (water_l_per_ha IS NULL OR water_l_per_ha > 0),
  repeat_days INT CHECK (repeat_days IS NULL OR repeat_days > 0),
  phi_days    INT CHECK (phi_days    IS NULL OR phi_days    >= 0),
  stage_min   INT CHECK (stage_min   IS NULL OR stage_min   >= 0),
  stage_max   INT CHECK (stage_max   IS NULL OR stage_max   >= 0),
  organic     BOOLEAN,
  pop_ref     TEXT NOT NULL,
  reviewed_by TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (stage_min IS NULL OR stage_max IS NULL OR stage_min <= stage_max),
  CHECK (type = 'cultural' OR (application IS NOT NULL AND product IS NOT NULL)),
  CHECK (rate_per_ha_max IS NULL OR (rate_per_ha IS NOT NULL AND rate_per_ha_max >= rate_per_ha))
);
COMMENT ON TABLE  treatments IS 'Deterministic treatment options from KAU POP. Doses are NUMERIC, never float.';
COMMENT ON COLUMN treatments.rate_unit IS 'Unit of rate_per_l / rate_per_ha / rate_per_ha_max (e.g. g, ml, kg).';
COMMENT ON COLUMN treatments.application IS 'How it is applied. Required unless type = cultural.';
COMMENT ON COLUMN treatments.rate_per_ha_max IS 'Upper value of a POP dose range; rate_per_ha is the lower value.';
COMMENT ON COLUMN treatments.water_l_per_ha IS 'Spray fluid volume in litres per hectare; NULL if POP gives none.';
COMMENT ON COLUMN treatments.organic IS 'NULL = unknown. Never treat NULL as organic or as non-organic.';
COMMENT ON COLUMN treatments.repeat_days IS 'Days between repeat applications.';
COMMENT ON COLUMN treatments.phi_days IS 'Pre-harvest interval: days that must pass between last application and harvest.';
COMMENT ON COLUMN treatments.stage_min IS 'Earliest crop stage, in days after sowing.';
COMMENT ON COLUMN treatments.stage_max IS 'Latest crop stage, in days after sowing.';
COMMENT ON COLUMN treatments.reviewed_by IS 'Expert reviewer. NULL = not expert-reviewed.';
CREATE INDEX ix_treatments_disease ON treatments (disease_id);
CREATE INDEX ix_treatments_type_organic ON treatments (disease_id, type, organic);

CREATE TABLE preventive_measures (
  id         TEXT PRIMARY KEY,
  disease_id TEXT NOT NULL REFERENCES diseases(id) ON DELETE CASCADE,
  text_key   TEXT NOT NULL,
  pop_ref    TEXT
);
COMMENT ON TABLE  preventive_measures IS 'Preventive advice per disease.';
COMMENT ON COLUMN preventive_measures.text_key IS 'Message key, never a sentence.';
CREATE INDEX ix_preventive_measures_disease ON preventive_measures (disease_id);

-- =============================================================================
-- B) FARMER & CASE TABLES (UUID PKs)
-- =============================================================================

CREATE TABLE farmers (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  phone      TEXT NOT NULL UNIQUE,
  district   TEXT NOT NULL,
  language   language_code NOT NULL DEFAULT 'ml',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  farmers IS 'Registered farmers. Personal data (phone).';
COMMENT ON COLUMN farmers.phone IS 'E.164 format, e.g. +919876543210 (ASSUMPTION; see DECISIONS.md).';
COMMENT ON COLUMN farmers.district IS 'Kerala district name; used to route KVK escalation.';
COMMENT ON COLUMN farmers.language IS 'UI language for rendering message keys.';
CREATE INDEX ix_farmers_district ON farmers (district);

CREATE TABLE fields (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  farmer_id   UUID NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
  lat         NUMERIC(9,6) NOT NULL CHECK (lat BETWEEN -90  AND 90),
  lon         NUMERIC(9,6) NOT NULL CHECK (lon BETWEEN -180 AND 180),
  area_ha     NUMERIC(10,4) NOT NULL CHECK (area_ha > 0),
  variety     TEXT,
  sowing_date DATE,
  season      season_code,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  fields IS 'A farmer''s paddy field. Sowing date and season feed the engine''s context prior.';
COMMENT ON COLUMN fields.lat IS 'Latitude, degrees (no PostGIS).';
COMMENT ON COLUMN fields.lon IS 'Longitude, degrees (no PostGIS).';
COMMENT ON COLUMN fields.area_ha IS 'Area in hectares; scales per-ha doses in the plan.';
COMMENT ON COLUMN fields.variety IS 'Rice variety name, free text (e.g. Uma).';
COMMENT ON COLUMN fields.season IS 'virippu / mundakan / puncha (Kerala rice seasons).';
CREATE INDEX ix_fields_farmer ON fields (farmer_id);

CREATE TABLE cases (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  field_id       UUID NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
  state          case_state NOT NULL DEFAULT 'NEW',
  top3           JSONB,
  posterior      JSONB,
  engine_state   JSONB,
  questions_asked INT NOT NULL DEFAULT 0 CHECK (questions_asked BETWEEN 0 AND 3),
  diagnosis      TEXT REFERENCES diseases(id) ON DELETE RESTRICT,
  severity_pct   NUMERIC(5,2) CHECK (severity_pct IS NULL OR severity_pct BETWEEN 0 AND 100),
  superseded_by  UUID REFERENCES cases(id) ON DELETE SET NULL,
  preference     plan_preference,
  days_to_harvest INT CHECK (days_to_harvest IS NULL OR days_to_harvest >= 0),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  cases IS 'One diagnosis episode for a field; state machine = case_state.';
COMMENT ON COLUMN cases.preference IS 'Farmer''s treatment preference, asked before the plan; NULL = not asked yet.';
COMMENT ON COLUMN cases.days_to_harvest IS 'Days to expected harvest as answered with preference; NULL = farmer does not know (or not asked yet).';
COMMENT ON COLUMN cases.top3 IS 'CNN top-3 after temperature scaling: [{disease_id, prob}, ...].';
COMMENT ON COLUMN cases.posterior IS 'Current Bayesian posterior: {disease_id: prob, ...}.';
COMMENT ON COLUMN cases.engine_state IS 'Opaque blob returned by the Q&A engine; the gateway stores and replays it, never parses it.';
COMMENT ON COLUMN cases.questions_asked IS 'Number of clarifying questions asked so far; hard cap 3.';
COMMENT ON COLUMN cases.diagnosis IS 'Confirmed disease; NULL until CONFIRMED.';
COMMENT ON COLUMN cases.severity_pct IS 'Estimated severity 0-100; NULL if not estimated.';
COMMENT ON COLUMN cases.superseded_by IS 'Newer case that replaced this one (state SUPERSEDED).';
CREATE INDEX ix_cases_field ON cases (field_id);
CREATE INDEX ix_cases_state ON cases (state);
CREATE INDEX ix_cases_diagnosis ON cases (diagnosis);
CREATE INDEX ix_cases_superseded_by ON cases (superseded_by);
CREATE INDEX ix_cases_created_at ON cases (created_at);
-- ASSUMPTION (see DECISIONS.md): at most ONE open case per field (not per field + disease).
CREATE UNIQUE INDEX uq_cases_one_open_per_field ON cases (field_id)
  WHERE state NOT IN ('CLOSED', 'ESCALATED', 'SUPERSEDED');
COMMENT ON INDEX uq_cases_one_open_per_field IS 'ASSUMPTION: one open case per field.';

CREATE TABLE case_events (
  id      BIGSERIAL PRIMARY KEY,
  case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  ts      TIMESTAMPTZ NOT NULL DEFAULT now(),
  type    case_event_type NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb
);
COMMENT ON TABLE  case_events IS 'Append-only audit log of everything that happens to a case. UPDATE is blocked by trigger.';
COMMENT ON COLUMN case_events.payload IS 'Event-specific JSON (shape per type, documented in DECISIONS.md/openapi).';
CREATE INDEX ix_case_events_case_ts ON case_events (case_id, ts);
CREATE INDEX ix_case_events_type ON case_events (type);

CREATE FUNCTION forbid_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
END $$;
CREATE TRIGGER trg_case_events_no_update BEFORE UPDATE ON case_events
  FOR EACH ROW EXECUTE FUNCTION forbid_update();

CREATE TABLE case_images (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id     UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  kind        image_kind NOT NULL,
  plant_part  plant_part,
  storage_key TEXT NOT NULL,
  sha256      TEXT NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  width       INT CHECK (width  > 0),
  height      INT CHECK (height > 0),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  case_images IS 'Photo metadata. Bytes live in MinIO/S3; only the key is stored here.';
COMMENT ON COLUMN case_images.storage_key IS 'Object-store key (S3/MinIO).';
COMMENT ON COLUMN case_images.sha256 IS 'Lowercase hex SHA-256 of the stored bytes; used for dedup/integrity.';
COMMENT ON COLUMN case_images.plant_part IS 'Part shown in the photo, if known.';
CREATE INDEX ix_case_images_case ON case_images (case_id);
CREATE INDEX ix_case_images_sha256 ON case_images (sha256);

CREATE TABLE plans (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id             UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  plan                JSONB NOT NULL,
  plan_schema_version TEXT NOT NULL,
  next_check_date     DATE,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  plans IS 'Treatment plan issued for a case (deterministic, from KAU POP).';
COMMENT ON COLUMN plans.plan IS 'Validated against member B''s plan.schema.json before insert (app-level).';
COMMENT ON COLUMN plans.plan_schema_version IS 'Version of plan.schema.json the plan conforms to.';
COMMENT ON COLUMN plans.next_check_date IS 'Date of the next follow-up (Day 7 / Day 14).';
CREATE INDEX ix_plans_case ON plans (case_id, created_at);
CREATE INDEX ix_plans_next_check ON plans (next_check_date);

CREATE TABLE followups (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id    UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  day        INT NOT NULL CHECK (day IN (7, 14)),
  answers    JSONB NOT NULL DEFAULT '{}'::jsonb,
  status     followup_status NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (case_id, day)
);
COMMENT ON TABLE  followups IS 'Follow-up check-ins after the plan is issued.';
COMMENT ON COLUMN followups.day IS 'Days since plan issue: 7 or 14 (Day 14 pending meeting decision).';
COMMENT ON COLUMN followups.answers IS 'Check-in answers, shaped as FollowupAnswers in openapi.yaml.';
CREATE INDEX ix_followups_case ON followups (case_id);

CREATE TABLE escalations (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id    UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  packet     JSONB NOT NULL,
  status     escalation_status NOT NULL DEFAULT 'open',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE  escalations IS 'Hand-off to KVK / agricultural expert.';
COMMENT ON COLUMN escalations.packet IS 'Snapshot sent to the expert: photos (keys), answers, posterior, plan.';
CREATE INDEX ix_escalations_case ON escalations (case_id);
CREATE INDEX ix_escalations_status ON escalations (status);

-- -----------------------------------------------------------------------------
-- updated_at triggers
-- -----------------------------------------------------------------------------
CREATE TRIGGER trg_diseases_upd          BEFORE UPDATE ON diseases          FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_symptom_questions_upd BEFORE UPDATE ON symptom_questions FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_treatments_upd        BEFORE UPDATE ON treatments        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_farmers_upd           BEFORE UPDATE ON farmers           FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_fields_upd            BEFORE UPDATE ON fields            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_cases_upd             BEFORE UPDATE ON cases             FOR EACH ROW EXECUTE FUNCTION set_updated_at();
