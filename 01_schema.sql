-- Schema for the Medicare readmissions analysis (PostgreSQL)
DROP TABLE IF EXISTS hospitals CASCADE;
DROP TABLE IF EXISTS readmissions CASCADE;
DROP TABLE IF EXISTS conditions CASCADE;

-- One row per Medicare-registered hospital (CMS Hospital General Information)
CREATE TABLE hospitals (
    facility_id      TEXT PRIMARY KEY,   -- CMS Certification Number (CCN)
    facility_name    TEXT,
    city             TEXT,
    state            TEXT,
    county           TEXT,
    hospital_type    TEXT,
    ownership        TEXT,
    emergency_services TEXT,
    star_rating      INTEGER             -- 1-5, NULL when CMS shows "Not Available"
);

-- One row per hospital x condition (CMS HRRP, FY 2026, discharges Jul 2021 - Jun 2024)
CREATE TABLE readmissions (
    facility_id      TEXT,
    state            TEXT,
    measure_code     TEXT,
    discharges       INTEGER,            -- NULL when CMS shows N/A
    footnote         TEXT,
    excess_ratio     DOUBLE PRECISION, -- predicted / expected; above 1.0 = more readmissions than expected
    predicted_rate   DOUBLE PRECISION,
    expected_rate    DOUBLE PRECISION,
    readmissions     INTEGER,            -- NULL when CMS shows "Too Few to Report"
    PRIMARY KEY (facility_id, measure_code)
);

-- Lookup: readable condition names
CREATE TABLE conditions (
    measure_code     TEXT PRIMARY KEY,
    condition        TEXT
);
INSERT INTO conditions VALUES
    ('READM-30-AMI-HRRP',      'Heart attack (AMI)'),
    ('READM-30-HF-HRRP',       'Heart failure'),
    ('READM-30-PN-HRRP',       'Pneumonia'),
    ('READM-30-COPD-HRRP',     'COPD'),
    ('READM-30-CABG-HRRP',     'Bypass surgery (CABG)'),
    ('READM-30-HIP-KNEE-HRRP', 'Hip/knee replacement');
