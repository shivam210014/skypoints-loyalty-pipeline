-- =====================================================================================
-- 10 LOAD STAGING
--   a) RAW_MEMBER_LINE -> RAW_MEMBER : split detail lines by the file's own header
--   b) RAW_MEMBER      -> STG_MEMBER : type dates, map country, derive AGE, STALE_MEMBER
-- Run once per business date. Set-based, so it scales with the warehouse size.
-- =====================================================================================

SET BUSINESS_DATE = '2024-01-15';

-- a) Header-driven split. ARRAY_POSITION finds each column in the file's |H| record,
--    so field order does not matter, a missing optional column (Post_Code) becomes
--    NULL and an unknown extra column is simply not read. A file whose header lacks a
--    MANDATORY column (Member_Name, Member_Id, Enrollment_Date) is not loaded at all;
--    14_dq_checks.sql lists such files and any unknown columns.
DELETE FROM SKYPOINTS.RAW.RAW_MEMBER WHERE BUSINESS_DATE = $BUSINESS_DATE;

INSERT INTO SKYPOINTS.RAW.RAW_MEMBER (
    SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE, MEMBER_NAME, MEMBER_ID, ENROLLMENT_DATE,
    LAST_FLIGHT_DATE, TIER_CODE, AGENT_NAME, STATE, COUNTRY, POST_CODE, DOB, IS_ACTIVE,
    FIELD_COUNT_OK
)
WITH lines AS (
    SELECT SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE, SPLIT(LINE, '|') AS F
    FROM SKYPOINTS.RAW.RAW_MEMBER_LINE
    WHERE BUSINESS_DATE = $BUSINESS_DATE
),
header AS (
    -- H_SIZE ignores a trailing pipe on the header line
    SELECT SOURCE_FILE, F AS H,
           ARRAY_SIZE(F) - IFF(F[ARRAY_SIZE(F) - 1]::VARCHAR = '', 1, 0) AS H_SIZE
    FROM lines
    WHERE F[1]::VARCHAR = 'H'
      AND ARRAY_CONTAINS('Member_Name'::VARIANT, F)
      AND ARRAY_CONTAINS('Member_Id'::VARIANT, F)
      AND ARRAY_CONTAINS('Enrollment_Date'::VARIANT, F)
),
detail AS (
    SELECT l.SOURCE_FILE, l.SOURCE_ROW, l.BUSINESS_DATE, l.F, h.H, h.H_SIZE
    FROM lines l
    JOIN header h ON h.SOURCE_FILE = l.SOURCE_FILE
    WHERE l.F[1]::VARCHAR = 'D'
)
SELECT
    SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE,
    NULLIF(TRIM(F[ARRAY_POSITION('Member_Name'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Member_Id'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Enrollment_Date'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Last_Flight_Date'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Tier_Code'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Agent_Name'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('State'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Country'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Post_Code'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('DOB'::VARIANT, H)]::VARCHAR), ''),
    NULLIF(TRIM(F[ARRAY_POSITION('Is_Active'::VARIANT, H)]::VARCHAR), ''),
    -- Same field count as the header, allowing one trailing pipe (an extra empty field)
    ARRAY_SIZE(F) = H_SIZE
        OR (ARRAY_SIZE(F) = H_SIZE + 1 AND F[ARRAY_SIZE(F) - 1]::VARCHAR = '')
FROM detail;

-- b) Typed staging. One date format per column; anything that is not exactly 8 digits
--    (e.g. DOB 3051985) becomes NULL here and is flagged by 11_validate.sql.
DELETE FROM SKYPOINTS.STAGING.STG_MEMBER WHERE BUSINESS_DATE = $BUSINESS_DATE;

INSERT INTO SKYPOINTS.STAGING.STG_MEMBER (
    SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE, MEMBER_NAME, MEMBER_ID, ENROLLMENT_DATE,
    LAST_FLIGHT_DATE, TIER_CODE, AGENT_NAME, STATE, COUNTRY, COUNTRY_CODE, POST_CODE,
    DOB, IS_ACTIVE, AGE, STALE_MEMBER
)
WITH typed AS (
    SELECT
        r.*,
        IFF(REGEXP_LIKE(r.ENROLLMENT_DATE, '[0-9]{8}'),
            TRY_TO_DATE(r.ENROLLMENT_DATE, 'YYYYMMDD'), NULL)    AS ENROLL_DT,
        IFF(REGEXP_LIKE(r.LAST_FLIGHT_DATE, '[0-9]{8}'),
            TRY_TO_DATE(r.LAST_FLIGHT_DATE, 'YYYYMMDD'), NULL)   AS FLIGHT_DT,
        IFF(REGEXP_LIKE(r.DOB, '[0-9]{8}'),
            TRY_TO_DATE(r.DOB, 'MMDDYYYY'), NULL)                AS DOB_DT,
        m.COUNTRY_CODE                                            AS ISO_CODE
    FROM SKYPOINTS.RAW.RAW_MEMBER r
    LEFT JOIN SKYPOINTS.CORE.COUNTRY_MAP m ON m.RAW_CODE = UPPER(r.COUNTRY)
    WHERE r.BUSINESS_DATE = $BUSINESS_DATE
)
SELECT
    SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE,
    LEFT(MEMBER_NAME, 255), LEFT(MEMBER_ID, 18), ENROLL_DT, FLIGHT_DT,
    LEFT(UPPER(TIER_CODE), 5), LEFT(AGENT_NAME, 255), LEFT(STATE, 5), LEFT(COUNTRY, 5),
    ISO_CODE, TRY_TO_NUMBER(POST_CODE), DOB_DT, LEFT(UPPER(IS_ACTIVE), 1),
    -- AGE: whole years, minus one if the birthday has not happened yet this year
    DATEDIFF('year', DOB_DT, BUSINESS_DATE)
        - IFF(TO_CHAR(BUSINESS_DATE, 'MMDD') < TO_CHAR(DOB_DT, 'MMDD'), 1, 0)  AS AGE,
    -- STALE_MEMBER: more than 90 days since the last flight (NULL if never flown)
    CASE WHEN FLIGHT_DT IS NULL THEN NULL
         WHEN DATEDIFF('day', FLIGHT_DT, BUSINESS_DATE) > 90 THEN 'Y'
         ELSE 'N' END                                                          AS STALE_MEMBER
FROM typed;
-- LEFT() only keeps the insert from failing; over-long values are still quarantined,
-- because 11_validate.sql checks lengths against RAW_MEMBER.
