-- =====================================================================================
-- 01 RAW / LANDING LAYER
--
-- The source system sends one pipe-delimited member file a day for all countries:
--     SKYPOINTS_MEMBERS_<YYYYMMDD>_<HHMMSSTT>.txt   (date and time format from the brief)
--     |H|Member_Name|Member_Id|...|Is_Active
--     |D|Elena|223457|...|A
--
-- RAW_MEMBER_LINE  : every line exactly as received (landing, for replay and audit)
-- RAW_MEMBER       : detail lines split into fields BY HEADER NAME, still all VARCHAR,
--                    so a header without Post_Code still loads and no value is converted
--                    (DOB 03051985 must not become the number 3051985)
-- RAW_REDEMPTION   : one JSON document per row in a VARIANT column
-- =====================================================================================

CREATE DATABASE IF NOT EXISTS SKYPOINTS;
CREATE SCHEMA IF NOT EXISTS SKYPOINTS.RAW;
CREATE SCHEMA IF NOT EXISTS SKYPOINTS.STAGING;
CREATE SCHEMA IF NOT EXISTS SKYPOINTS.CORE;

USE SCHEMA SKYPOINTS.RAW;

-- Whole line per row: the header decides the field positions, not this file format.
CREATE FILE FORMAT IF NOT EXISTS FF_MEMBER_LINES
    TYPE = CSV
    FIELD_DELIMITER = NONE
    SKIP_HEADER = 0
    TRIM_SPACE = TRUE;

CREATE FILE FORMAT IF NOT EXISTS FF_REDEMPTION_JSON
    TYPE = JSON
    STRIP_OUTER_ARRAY = TRUE;

-- In production these point at the bucket the source system writes to, e.g.
--   URL = 's3://skypoints-landing/members/' STORAGE_INTEGRATION = SKYPOINTS_S3_INT
CREATE STAGE IF NOT EXISTS MEMBER_STAGE FILE_FORMAT = FF_MEMBER_LINES;
CREATE STAGE IF NOT EXISTS REDEMPTION_STAGE FILE_FORMAT = FF_REDEMPTION_JSON;

CREATE TABLE IF NOT EXISTS RAW_MEMBER_LINE (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    LINE                VARCHAR        NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,   -- from the file name
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW_MEMBER (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,
    MEMBER_NAME         VARCHAR,
    MEMBER_ID           VARCHAR,
    ENROLLMENT_DATE     VARCHAR,
    LAST_FLIGHT_DATE    VARCHAR,
    TIER_CODE           VARCHAR,
    AGENT_NAME          VARCHAR,
    STATE               VARCHAR,
    COUNTRY             VARCHAR,
    POST_CODE           VARCHAR,
    DOB                 VARCHAR,
    IS_ACTIVE           VARCHAR,
    FIELD_COUNT_OK      BOOLEAN,                   -- detail has as many fields as header
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW_REDEMPTION (
    SOURCE_FILE         VARCHAR        NOT NULL,
    PAYLOAD             VARIANT        NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

-- The daily load (COPY INTO) is in 09_copy_raw.sql, so this file only creates objects
-- and can be run once.
