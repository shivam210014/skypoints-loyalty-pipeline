-- =====================================================================================
-- 03 TARGET LAYER
-- MEMBER_CURRENT: one row per member, the latest record ("latest record wins").
-- TABLE_<COUNTRY>: the per-country tables the business asked for, same shape.
-- =====================================================================================

USE SCHEMA SKYPOINTS.CORE;

CREATE TABLE IF NOT EXISTS MEMBER_CURRENT (
    MEMBER_NAME         VARCHAR(255)   NOT NULL,   -- business key, per the spec
    SOURCE_MEMBER_ID    VARCHAR(18),
    COUNTRY_CODE        VARCHAR(5)     NOT NULL,
    TIER_CODE           CHAR(5),
    DOB                 DATE,
    ENROLLMENT_DATE     DATE           NOT NULL,
    LAST_FLIGHT_DATE    DATE,
    MEMBER_TYPE         CHAR(1),
    AGENT_NAME          VARCHAR(255),
    STATE               CHAR(5),
    POST_CODE           NUMBER(5),
    IS_ACTIVE           CHAR(1),
    AGE                 NUMBER(3),
    STALE_MEMBER        CHAR(1),
    SOURCE_FILE         VARCHAR,
    SOURCE_ROW          NUMBER,
    BUSINESS_DATE       DATE           NOT NULL,
    UPDATED_TS          TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT PK_MEMBER_CURRENT PRIMARY KEY (MEMBER_NAME)   -- informational in Snowflake
)
CLUSTER BY (COUNTRY_CODE);

-- One table per country in config/countries.yaml.
CREATE TABLE IF NOT EXISTS TABLE_AUSTRALIA LIKE MEMBER_CURRENT;
CREATE TABLE IF NOT EXISTS TABLE_USA       LIKE MEMBER_CURRENT;
CREATE TABLE IF NOT EXISTS TABLE_INDIA     LIKE MEMBER_CURRENT;
