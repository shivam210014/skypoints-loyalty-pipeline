-- =====================================================================================
-- 01 RAW / LANDING LAYER
-- Exact copy of what the source sent. Every member field is VARCHAR so nothing is lost
-- in conversion (e.g. DOB 03051985 must not become the number 3051985).
-- Each row carries its lineage: source file, row number, country, business date.
-- =====================================================================================

CREATE DATABASE IF NOT EXISTS SKYPOINTS;
CREATE SCHEMA IF NOT EXISTS SKYPOINTS.RAW;
CREATE SCHEMA IF NOT EXISTS SKYPOINTS.STAGING;
CREATE SCHEMA IF NOT EXISTS SKYPOINTS.CORE;

USE SCHEMA SKYPOINTS.RAW;

-- Snowflake's COPY INTO cannot read .xlsx. The landing job converts each workbook to
-- CSV (or Parquet) before it reaches the stage; the column order is kept per country.
CREATE FILE FORMAT IF NOT EXISTS FF_MEMBER_CSV
    TYPE = CSV
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    TRIM_SPACE = TRUE
    NULL_IF = ('', 'NULL', 'N/A', 'NA');

CREATE FILE FORMAT IF NOT EXISTS FF_REDEMPTION_JSON
    TYPE = JSON
    STRIP_OUTER_ARRAY = TRUE;

-- In production this points at the bucket the source system writes to, e.g.
--   URL = 's3://skypoints-landing/' STORAGE_INTEGRATION = SKYPOINTS_S3_INT
CREATE STAGE IF NOT EXISTS MEMBER_STAGE FILE_FORMAT = FF_MEMBER_CSV;
CREATE STAGE IF NOT EXISTS REDEMPTION_STAGE FILE_FORMAT = FF_REDEMPTION_JSON;

CREATE TABLE IF NOT EXISTS RAW_MEMBER (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    COUNTRY_CODE        VARCHAR(5)     NOT NULL,   -- from the file name (AUS/USA/IND)
    SOURCE_MEMBER_ID    VARCHAR,
    MEMBER_NAME         VARCHAR,
    TIER_CODE           VARCHAR,
    DOB                 VARCHAR,
    ENROLLMENT_DATE     VARCHAR,
    LAST_FLIGHT_DATE    VARCHAR,
    MEMBER_TYPE         VARCHAR,                   -- IND only: I / C
    AGENT_NAME          VARCHAR,                   -- in the spec, not in supplied files
    STATE               VARCHAR,
    POST_CODE           VARCHAR,
    IS_ACTIVE           VARCHAR,
    BUSINESS_DATE       DATE           NOT NULL,
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW_REDEMPTION (
    SOURCE_FILE         VARCHAR        NOT NULL,
    PAYLOAD             VARIANT        NOT NULL,   -- one JSON document per row
    BUSINESS_DATE       DATE           NOT NULL,
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

-- Example daily load for one country (USA column order: ID, Name, TierCode,
-- EnrollmentDate, FlightDate). COPY INTO runs in parallel across files and skips
-- files it has already loaded, so re-running a day is safe.
SET BUSINESS_DATE = '2026-12-08';

COPY INTO RAW_MEMBER (SOURCE_FILE, SOURCE_ROW, COUNTRY_CODE, SOURCE_MEMBER_ID, MEMBER_NAME,
                      TIER_CODE, ENROLLMENT_DATE, LAST_FLIGHT_DATE, BUSINESS_DATE)
FROM (
    SELECT METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, 'USA', $1, $2, $3, $4, $5,
           $BUSINESS_DATE::DATE
    FROM @MEMBER_STAGE/USA/
)
ON_ERROR = CONTINUE;

COPY INTO RAW_REDEMPTION (SOURCE_FILE, PAYLOAD, BUSINESS_DATE)
FROM (
    SELECT METADATA$FILENAME, $1, $BUSINESS_DATE::DATE
    FROM @REDEMPTION_STAGE
);
