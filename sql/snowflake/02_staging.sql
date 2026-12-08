-- =====================================================================================
-- 02 STAGING LAYER
-- Typed version of RAW_MEMBER plus the two derived columns, AGE and STALE_MEMBER.
-- Column names follow the spec (the PDF's staging table shows "County" and a DOB that
-- lost its leading zero; neither can happen here).
-- DQ_ERRORS holds the validation failures for the row (empty array = clean row).
-- =====================================================================================

USE SCHEMA SKYPOINTS.STAGING;

CREATE TABLE IF NOT EXISTS STG_MEMBER (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,
    MEMBER_NAME         VARCHAR(255),
    MEMBER_ID           VARCHAR(18),
    ENROLLMENT_DATE     DATE,
    LAST_FLIGHT_DATE    DATE,
    TIER_CODE           VARCHAR(5),
    AGENT_NAME          VARCHAR(255),
    STATE               VARCHAR(5),
    COUNTRY             VARCHAR(5),     -- as received (AU, PHIL, ...)
    COUNTRY_CODE        VARCHAR(3),     -- ISO-3 from CORE.COUNTRY_MAP; NULL if unknown
    POST_CODE           NUMBER(5),
    DOB                 DATE,
    IS_ACTIVE           CHAR(1),
    AGE                 NUMBER(3),      -- whole years from DOB to BUSINESS_DATE
    STALE_MEMBER        CHAR(1),        -- 'Y' when BUSINESS_DATE - LAST_FLIGHT_DATE > 90 days
    DQ_ERRORS           ARRAY           DEFAULT ARRAY_CONSTRUCT(),
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

-- Rows that failed validation, with the reasons. Never silently dropped.
CREATE TABLE IF NOT EXISTS MEMBER_QUARANTINE (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,
    MEMBER_NAME         VARCHAR,
    MEMBER_ID           VARCHAR,
    DQ_ERRORS           ARRAY          NOT NULL,
    QUARANTINED_TS      TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);
