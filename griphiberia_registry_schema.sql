-- GRIPLIBERIA Participant Registry: starter schema (v0.1)
-- Based on the Combined TOR Manual 2027-2029 (MEAL, Safeguarding, Program Mgmt parts).
-- Written in portable SQL: works on SQLite (good for offline/field use) and mostly on PostgreSQL.
-- SQLite: run `PRAGMA foreign_keys = ON;` on every connection.
--
-- DESIGN RULES TAKEN FROM THE MANUAL
--  1. Unique reach: each young person is counted ONCE (participants.participant_code).
--  2. Data minimization: identity details live in a separate, restricted table.
--  3. Consent/assent first: no participant without a consent record; guardian consent if under 18.
--  4. No activity without a completed risk assessment (safeguarding rule).
--  5. Safeguarding case details are NOT stored here. Keep them in a separate, locked system.
--     This DB only logs that a referral was made, with no sensitive details.
--  6. Corrections must be traceable (audit_log).

-- ---------------------------------------------------------------
-- REFERENCE TABLES
-- ---------------------------------------------------------------
CREATE TABLE pillars (
    pillar_id   INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE
);

INSERT INTO pillars (pillar_id, name) VALUES
 (1, 'GRIP Skills for Life'),
 (2, 'GRIP Clean Communities'),
 (3, 'GRIP Safe Futures'),
 (4, 'GRIP Creative Minds'),
 (5, 'GRIP Future Leaders'),
 (6, 'GRIP Digital Generation'),
 (7, 'GRIP Enterprise and Innovation'),
 (8, 'GRIP Community Champions');

CREATE TABLE communities (
    community_id INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    district     TEXT,
    county       TEXT DEFAULT 'Montserrado'
);

CREATE TABLE partners (
    partner_id   INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    partner_type TEXT,                      -- school, training provider, employer, NGO...
    agreement_signed_on TEXT,               -- ISO date; NULL = no agreement yet
    due_diligence_done  INTEGER NOT NULL DEFAULT 0 CHECK (due_diligence_done IN (0,1)),
    safeguarding_clause INTEGER NOT NULL DEFAULT 0 CHECK (safeguarding_clause IN (0,1))
);

-- Staff, facilitators, champions who log in or appear in records
CREATE TABLE personnel (
    personnel_id INTEGER PRIMARY KEY,
    full_name    TEXT NOT NULL,
    role         TEXT NOT NULL CHECK (role IN
                   ('program_manager','pillar_lead','facilitator','champion',
                    'meal','finance','safeguarding','admin')),
    pillar_id    INTEGER REFERENCES pillars(pillar_id),
    safeguarding_trained INTEGER NOT NULL DEFAULT 0 CHECK (safeguarding_trained IN (0,1)),
    code_of_conduct_signed INTEGER NOT NULL DEFAULT 0 CHECK (code_of_conduct_signed IN (0,1)),
    active       INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);

-- ---------------------------------------------------------------
-- PARTICIPANTS (coded ID for analysis; identity kept separate)
-- ---------------------------------------------------------------
CREATE TABLE participants (
    participant_code TEXT PRIMARY KEY,      -- e.g. 'GRIP-2027-000123' (generated, no personal info)
    sex              TEXT CHECK (sex IN ('F','M','other','not_stated')),
    date_of_birth    TEXT,                  -- ISO date; age group is derived, not stored
    has_disability   INTEGER CHECK (has_disability IN (0,1)),   -- NULL = not asked
    out_of_school    INTEGER CHECK (out_of_school IN (0,1)),
    community_id     INTEGER REFERENCES communities(community_id),
    registered_on    TEXT NOT NULL,
    registered_by    INTEGER REFERENCES personnel(personnel_id),
    status           TEXT NOT NULL DEFAULT 'active'
                       CHECK (status IN ('active','completed','withdrawn','merged_duplicate'))
);

-- RESTRICTED TABLE: limit access to authorised staff only
CREATE TABLE participant_identity (
    participant_code TEXT PRIMARY KEY REFERENCES participants(participant_code),
    full_name        TEXT NOT NULL,
    phone            TEXT,
    guardian_name    TEXT,
    guardian_phone   TEXT,
    match_key        TEXT                   -- hash of normalized name+DOB+community, used to flag duplicates
);
CREATE INDEX idx_identity_match ON participant_identity(match_key);

CREATE TABLE consents (
    consent_id       INTEGER PRIMARY KEY,
    participant_code TEXT NOT NULL REFERENCES participants(participant_code),
    consent_type     TEXT NOT NULL CHECK (consent_type IN
                       ('participation','data_use','photo_video','story_publication','followup_contact')),
    given_by         TEXT NOT NULL CHECK (given_by IN ('participant','guardian')),
    assent_by_child  INTEGER DEFAULT 0 CHECK (assent_by_child IN (0,1)),
    given_on         TEXT NOT NULL,
    withdrawn_on     TEXT,
    UNIQUE (participant_code, consent_type)
);

-- ---------------------------------------------------------------
-- ACTIVITIES, COHORTS, ATTENDANCE
-- ---------------------------------------------------------------
CREATE TABLE activities (
    activity_id      INTEGER PRIMARY KEY,
    pillar_id        INTEGER NOT NULL REFERENCES pillars(pillar_id),
    title            TEXT NOT NULL,
    activity_type    TEXT,                  -- training, club, campaign, mentoring, event...
    cohort_name      TEXT,
    partner_id       INTEGER REFERENCES partners(partner_id),
    community_id     INTEGER REFERENCES communities(community_id),
    start_date       TEXT NOT NULL,
    end_date         TEXT,
    lead_personnel_id INTEGER REFERENCES personnel(personnel_id),
    risk_assessment_done INTEGER NOT NULL DEFAULT 0 CHECK (risk_assessment_done IN (0,1)),
    funded_and_approved  INTEGER NOT NULL DEFAULT 0 CHECK (funded_and_approved IN (0,1)),
    -- Manual: do not run activities that are unfunded or lack a risk assessment
    CHECK (risk_assessment_done = 1 AND funded_and_approved = 1)
);

CREATE TABLE enrollments (
    enrollment_id    INTEGER PRIMARY KEY,
    participant_code TEXT NOT NULL REFERENCES participants(participant_code),
    activity_id      INTEGER NOT NULL REFERENCES activities(activity_id),
    enrolled_on      TEXT NOT NULL,
    completed        INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0,1)),
    completed_on     TEXT,
    UNIQUE (participant_code, activity_id)
);

CREATE TABLE sessions (
    session_id   INTEGER PRIMARY KEY,
    activity_id  INTEGER NOT NULL REFERENCES activities(activity_id),
    session_date TEXT NOT NULL,
    facilitator_id INTEGER REFERENCES personnel(personnel_id),
    topic        TEXT
);

CREATE TABLE attendance (
    session_id       INTEGER NOT NULL REFERENCES sessions(session_id),
    participant_code TEXT NOT NULL REFERENCES participants(participant_code),
    present          INTEGER NOT NULL CHECK (present IN (0,1)),
    PRIMARY KEY (session_id, participant_code)
);

-- ---------------------------------------------------------------
-- RESULTS (outcomes, not just attendance)
-- ---------------------------------------------------------------
CREATE TABLE assessments (
    assessment_id    INTEGER PRIMARY KEY,
    participant_code TEXT NOT NULL REFERENCES participants(participant_code),
    activity_id      INTEGER NOT NULL REFERENCES activities(activity_id),
    kind             TEXT NOT NULL CHECK (kind IN ('baseline','post_test','skills_demo','rubric')),
    score            REAL,
    max_score        REAL,
    assessed_on      TEXT NOT NULL,
    assessor_id      INTEGER REFERENCES personnel(personnel_id)
);

-- Graduate follow-up at completion, 6 and 12 months
CREATE TABLE follow_ups (
    followup_id      INTEGER PRIMARY KEY,
    participant_code TEXT NOT NULL REFERENCES participants(participant_code),
    activity_id      INTEGER REFERENCES activities(activity_id),
    interval_months  INTEGER NOT NULL CHECK (interval_months IN (0,6,12)),
    reached          INTEGER NOT NULL CHECK (reached IN (0,1)),   -- record non-response too
    outcome          TEXT CHECK (outcome IN
                       ('employed','self_employed','apprenticeship','enterprise_active',
                        'in_education','none','not_stated')),
    followup_on      TEXT NOT NULL,
    UNIQUE (participant_code, activity_id, interval_months)
);

-- Referral LOG only. No case details (those stay in the safeguarding system).
CREATE TABLE referrals (
    referral_id      INTEGER PRIMARY KEY,
    participant_code TEXT REFERENCES participants(participant_code),
    service_type     TEXT,                  -- health, psychosocial, legal, protection, training...
    referred_on      TEXT NOT NULL,
    referred_by      INTEGER REFERENCES personnel(personnel_id),
    accepted         INTEGER CHECK (accepted IN (0,1))
);

-- ---------------------------------------------------------------
-- DATA QUALITY AND TRACEABILITY
-- ---------------------------------------------------------------
CREATE TABLE audit_log (
    log_id       INTEGER PRIMARY KEY,
    table_name   TEXT NOT NULL,
    record_key   TEXT NOT NULL,
    action       TEXT NOT NULL CHECK (action IN ('insert','update','delete','merge')),
    reason       TEXT,
    changed_by   INTEGER REFERENCES personnel(personnel_id),
    changed_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------
-- REPORTING VIEWS
-- ---------------------------------------------------------------

-- Headline number: unique young people reached per year (counted once, ever)
CREATE VIEW v_unique_reach_by_year AS
SELECT strftime('%Y', registered_on) AS year,
       COUNT(*)                      AS new_unique_participants
FROM participants
WHERE status <> 'merged_duplicate'
GROUP BY year;

-- Participation per pillar (a person in 3 pillars appears 3 times here, but only once above)
CREATE VIEW v_participation_by_pillar AS
SELECT p.name AS pillar,
       COUNT(DISTINCT e.participant_code) AS participants,
       SUM(e.completed)                   AS completers
FROM enrollments e
JOIN activities a ON a.activity_id = e.activity_id
JOIN pillars p    ON p.pillar_id   = a.pillar_id
GROUP BY p.name;

-- Attendance rate per activity (dosage check)
CREATE VIEW v_attendance_rate AS
SELECT s.activity_id,
       ROUND(100.0 * SUM(at.present) / COUNT(*), 1) AS attendance_pct
FROM attendance at
JOIN sessions s ON s.session_id = at.session_id
GROUP BY s.activity_id;

-- Possible duplicates: same match_key on more than one participant
CREATE VIEW v_possible_duplicates AS
SELECT i.match_key AS match_key, COUNT(*) AS n,
       GROUP_CONCAT(i.participant_code) AS codes
FROM participant_identity i
JOIN participants p ON p.participant_code = i.participant_code
WHERE i.match_key IS NOT NULL AND p.status <> 'merged_duplicate'
GROUP BY i.match_key
HAVING COUNT(*) > 1;
