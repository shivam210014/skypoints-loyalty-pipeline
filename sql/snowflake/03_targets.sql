-- =====================================================================================
-- 03 TARGET LAYER
-- COUNTRY_MAP    : raw country code -> ISO-3 and its target table (mirrors the config)
-- MEMBER_CURRENT : one row per member, the latest record ("latest record wins")
-- TABLE_<COUNTRY>: the per-country tables the business asked for, same shape
-- =====================================================================================

USE SCHEMA SKYPOINTS.CORE;

CREATE TABLE IF NOT EXISTS COUNTRY_MAP (
    RAW_CODE            VARCHAR(5)     NOT NULL,
    COUNTRY_CODE        VARCHAR(3)     NOT NULL,
    TARGET_TABLE        VARCHAR        NOT NULL
);

-- The sample mixes ISO-3 (USA, IND, CAN), ISO-2 (AU) and a non-standard code (PHIL).
MERGE INTO COUNTRY_MAP t
USING (
    SELECT * FROM VALUES
        ('USA', 'USA', 'TABLE_USA'),         ('US', 'USA', 'TABLE_USA'),
        ('IND', 'IND', 'TABLE_INDIA'),       ('IN', 'IND', 'TABLE_INDIA'),
        ('CAN', 'CAN', 'TABLE_CANADA'),
        ('PHIL', 'PHL', 'TABLE_PHILIPPINES'), ('PHL', 'PHL', 'TABLE_PHILIPPINES'),
        ('PH', 'PHL', 'TABLE_PHILIPPINES'),
        ('AU', 'AUS', 'TABLE_AUSTRALIA'),    ('AUS', 'AUS', 'TABLE_AUSTRALIA')
        AS v (RAW_CODE, COUNTRY_CODE, TARGET_TABLE)
) s
ON t.RAW_CODE = s.RAW_CODE
WHEN NOT MATCHED THEN INSERT VALUES (s.RAW_CODE, s.COUNTRY_CODE, s.TARGET_TABLE);

CREATE TABLE IF NOT EXISTS MEMBER_CURRENT (
    MEMBER_ID           VARCHAR(18)    NOT NULL,   -- identifies the member
    MEMBER_NAME         VARCHAR(255)   NOT NULL,
    ENROLLMENT_DATE     DATE           NOT NULL,
    LAST_FLIGHT_DATE    DATE,
    TIER_CODE           VARCHAR(5),
    AGENT_NAME          VARCHAR(255),
    STATE               VARCHAR(5),
    COUNTRY             VARCHAR(5),
    COUNTRY_CODE        VARCHAR(3)     NOT NULL,
    POST_CODE           NUMBER(5),
    DOB                 DATE,
    IS_ACTIVE           CHAR(1),
    AGE                 NUMBER(3),      -- as of AS_OF_DATE; live value in 06_views.sql
    STALE_MEMBER        CHAR(1),        -- as of AS_OF_DATE; live value in 06_views.sql
    AS_OF_DATE          DATE,           -- the date AGE and STALE_MEMBER were calculated for
    SOURCE_FILE         VARCHAR        NOT NULL,
    SOURCE_ROW          NUMBER         NOT NULL,
    BUSINESS_DATE       DATE           NOT NULL,
    UPDATED_TS          TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP(),
    -- Informational only: Snowflake does not enforce PRIMARY KEY. Uniqueness is
    -- guaranteed by the MERGE in 12_route_members.sql and checked in 14_dq_checks.sql.
    CONSTRAINT PK_MEMBER_CURRENT PRIMARY KEY (MEMBER_ID)
)
CLUSTER BY (COUNTRY_CODE);

-- One table per country in COUNTRY_MAP.
CREATE TABLE IF NOT EXISTS TABLE_USA         LIKE MEMBER_CURRENT;
CREATE TABLE IF NOT EXISTS TABLE_INDIA       LIKE MEMBER_CURRENT;
CREATE TABLE IF NOT EXISTS TABLE_PHILIPPINES LIKE MEMBER_CURRENT;
CREATE TABLE IF NOT EXISTS TABLE_CANADA      LIKE MEMBER_CURRENT;
CREATE TABLE IF NOT EXISTS TABLE_AUSTRALIA   LIKE MEMBER_CURRENT;
