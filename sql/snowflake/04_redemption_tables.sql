-- =====================================================================================
-- 04 REDEMPTION TABLE
-- One row per redemption transaction, flattened from RAW.RAW_REDEMPTION.PAYLOAD.
-- =====================================================================================

USE SCHEMA SKYPOINTS.CORE;

CREATE TABLE IF NOT EXISTS REDEMPTION_FLAT (
    TXN_ID              VARCHAR        NOT NULL,
    MEMBER_ID           VARCHAR(18)    NOT NULL,   -- joins to MEMBER_CURRENT.SOURCE_MEMBER_ID
    FEED_DATE           DATE,
    TXN_DATE            DATE,
    PARTNER             VARCHAR,
    MILES_REDEEMED      NUMBER(12),
    STATUS              VARCHAR(20),
    SOURCE_FILE         VARCHAR,
    BUSINESS_DATE       DATE           NOT NULL,
    LOAD_TS             TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT PK_REDEMPTION_FLAT PRIMARY KEY (TXN_ID)
)
CLUSTER BY (TXN_DATE);
