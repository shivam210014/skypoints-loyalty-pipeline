-- =====================================================================================
-- 02 STAGING LAYER
-- Typed version of RAW_MEMBER plus the two derived columns, AGE and STALE_MEMBER.
-- DQ_ERRORS holds the validation failures for the row (empty array = clean row).
-- =====================================================================================

USE SCHEMA SKYPOINTS.STAGING;

CREATE TABLE IF NOT EXISTS STG_MEMBER (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    COUNTRY_CODE        VARCHAR(5)     NOT NULL,
    SOURCE_MEMBER_ID    VARCHAR(18),
    MEMBER_NAME         VARCHAR(255),
    TIER_CODE           CHAR(5),
    DOB                 DATE,
    ENROLLMENT_DATE     DATE,
    LAST_FLIGHT_DATE    DATE,
    MEMBER_TYPE         CHAR(1),
    AGENT_NAME          VARCHAR(255),
    STATE               CHAR(5),
    POST_CODE           NUMBER(5),
    IS_ACTIVE           CHAR(1),
    AGE                 NUMBER(3),      -- whole years from DOB to BUSINESS_DATE
    STALE_MEMBER        CHAR(1),        -- 'Y' when BUSINESS_DATE - LAST_FLIGHT_DATE > 90 days
    DQ_ERRORS           ARRAY           DEFAULT ARRAY_CONSTRUCT(),
    BUSINESS_DATE       DATE           NOT NULL,
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);

-- Rows that failed validation, with the reasons. Never silently dropped.
CREATE TABLE IF NOT EXISTS MEMBER_QUARANTINE (
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    COUNTRY_CODE        VARCHAR(5),
    MEMBER_NAME         VARCHAR,
    DQ_ERRORS           ARRAY          NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,
    QUARANTINED_TS      TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);
