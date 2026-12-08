-- =====================================================================================
-- 10 LOAD STAGING: RAW_MEMBER -> STG_MEMBER, with AGE and STALE_MEMBER
-- Run once per business date. Set-based, so it scales with the warehouse size.
-- =====================================================================================

SET BUSINESS_DATE = '2026-12-08';

-- One fixed date format per country (mirrors config/countries.yaml).
-- USA dates lost their leading zero, so they are left-padded to 8 digits first.
-- TRY_TO_DATE returns NULL instead of failing; validation then flags the row.
CREATE OR REPLACE FUNCTION SKYPOINTS.STAGING.PARSE_SOURCE_DATE(V VARCHAR, COUNTRY VARCHAR)
RETURNS DATE
AS
$$
    CASE COUNTRY
        WHEN 'AUS' THEN TRY_TO_DATE(V, 'YYYY-MM-DD')
        WHEN 'USA' THEN TRY_TO_DATE(LPAD(V, 8, '0'), 'MMDDYYYY')
        WHEN 'IND' THEN TRY_TO_DATE(V, 'MM/DD/YYYY')
    END
$$;

-- Delete first so re-running the same day does not duplicate rows.
DELETE FROM SKYPOINTS.STAGING.STG_MEMBER WHERE BUSINESS_DATE = $BUSINESS_DATE;

INSERT INTO SKYPOINTS.STAGING.STG_MEMBER (
    SOURCE_FILE, SOURCE_ROW, COUNTRY_CODE, SOURCE_MEMBER_ID, MEMBER_NAME, TIER_CODE,
    DOB, ENROLLMENT_DATE, LAST_FLIGHT_DATE, MEMBER_TYPE, AGENT_NAME, STATE, POST_CODE,
    IS_ACTIVE, AGE, STALE_MEMBER, BUSINESS_DATE
)
WITH typed AS (
    SELECT
        r.*,
        SKYPOINTS.STAGING.PARSE_SOURCE_DATE(r.DOB, r.COUNTRY_CODE)              AS DOB_DT,
        SKYPOINTS.STAGING.PARSE_SOURCE_DATE(r.ENROLLMENT_DATE, r.COUNTRY_CODE)  AS ENROLL_DT,
        SKYPOINTS.STAGING.PARSE_SOURCE_DATE(r.LAST_FLIGHT_DATE, r.COUNTRY_CODE) AS FLIGHT_DT
    FROM SKYPOINTS.RAW.RAW_MEMBER r
    WHERE r.BUSINESS_DATE = $BUSINESS_DATE
)
SELECT
    SOURCE_FILE, SOURCE_ROW, COUNTRY_CODE,
    TRIM(SOURCE_MEMBER_ID),
    TRIM(MEMBER_NAME),
    UPPER(TRIM(TIER_CODE)),
    DOB_DT, ENROLL_DT, FLIGHT_DT,
    UPPER(TRIM(MEMBER_TYPE)),
    TRIM(AGENT_NAME), TRIM(STATE), TRY_TO_NUMBER(POST_CODE), UPPER(TRIM(IS_ACTIVE)),
    -- AGE: whole years, minus one if the birthday has not happened yet this year
    DATEDIFF('year', DOB_DT, BUSINESS_DATE)
        - IFF(TO_CHAR(BUSINESS_DATE, 'MMDD') < TO_CHAR(DOB_DT, 'MMDD'), 1, 0)     AS AGE,
    -- STALE_MEMBER: more than 90 days since the last flight (NULL if never flown)
    CASE WHEN FLIGHT_DT IS NULL THEN NULL
         WHEN DATEDIFF('day', FLIGHT_DT, BUSINESS_DATE) > 90 THEN 'Y'
         ELSE 'N' END                                                             AS STALE_MEMBER,
    BUSINESS_DATE
FROM typed;
