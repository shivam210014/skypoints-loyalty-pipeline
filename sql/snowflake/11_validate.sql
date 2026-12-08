-- =====================================================================================
-- 11 VALIDATE: fill STG_MEMBER.DQ_ERRORS and copy failing rows to MEMBER_QUARANTINE
-- Same rules as src/skypoints/validation.py. Raw values are joined in so that a value
-- that was supplied but failed to parse is reported as invalid, not as missing.
-- =====================================================================================

SET BUSINESS_DATE = '2024-01-15';

CREATE OR REPLACE TEMPORARY TABLE SKYPOINTS.STAGING.DQ_RESULT AS
SELECT
    s.SOURCE_FILE,
    s.SOURCE_ROW,
    ARRAY_CONSTRUCT_COMPACT(
        -- layout
        IFF(NOT r.FIELD_COUNT_OK, 'FIELD_COUNT_MISMATCH', NULL),
        -- field lengths from the spec
        IFF(LENGTH(r.MEMBER_NAME) > 255, 'TOO_LONG:member_name>255', NULL),
        IFF(LENGTH(r.MEMBER_ID) > 18,    'TOO_LONG:member_id>18', NULL),
        IFF(LENGTH(r.TIER_CODE) > 5,     'TOO_LONG:tier_code>5', NULL),
        IFF(LENGTH(r.AGENT_NAME) > 255,  'TOO_LONG:agent_name>255', NULL),
        IFF(LENGTH(r.STATE) > 5,         'TOO_LONG:state>5', NULL),
        IFF(LENGTH(r.COUNTRY) > 5,       'TOO_LONG:country>5', NULL),
        IFF(LENGTH(r.POST_CODE) > 5,     'TOO_LONG:post_code>5', NULL),
        IFF(LENGTH(r.IS_ACTIVE) > 1,     'TOO_LONG:is_active>1', NULL),
        -- mandatory fields
        IFF(r.MEMBER_NAME IS NULL,     'MISSING_MANDATORY:member_name', NULL),
        IFF(r.MEMBER_ID IS NULL,       'MISSING_MANDATORY:member_id', NULL),
        IFF(r.ENROLLMENT_DATE IS NULL, 'MISSING_MANDATORY:enrollment_date', NULL),
        -- dates supplied but not 8 digits / not a real date
        IFF(r.ENROLLMENT_DATE IS NOT NULL AND s.ENROLLMENT_DATE IS NULL,
            'INVALID_DATE:enrollment_date=' || r.ENROLLMENT_DATE, NULL),
        IFF(r.LAST_FLIGHT_DATE IS NOT NULL AND s.LAST_FLIGHT_DATE IS NULL,
            'INVALID_DATE:last_flight_date=' || r.LAST_FLIGHT_DATE, NULL),
        IFF(r.DOB IS NOT NULL AND s.DOB IS NULL, 'INVALID_DATE:dob=' || r.DOB, NULL),
        -- routing needs a known country
        IFF(r.COUNTRY IS NULL, 'MISSING_COUNTRY', NULL),
        IFF(r.COUNTRY IS NOT NULL AND s.COUNTRY_CODE IS NULL,
            'UNKNOWN_COUNTRY:' || r.COUNTRY, NULL),
        -- allowed values
        IFF(s.TIER_CODE NOT IN ('GLD', 'SLV', 'PLT'), 'INVALID_TIER:' || s.TIER_CODE, NULL),
        IFF(s.IS_ACTIVE NOT IN ('A', 'I'), 'INVALID_IS_ACTIVE:' || s.IS_ACTIVE, NULL),
        IFF(r.POST_CODE IS NOT NULL AND s.POST_CODE IS NULL,
            'POST_CODE_NOT_NUMERIC:' || r.POST_CODE, NULL),
        -- date sanity: nothing after the business date, flight after enrollment
        IFF(s.ENROLLMENT_DATE > s.BUSINESS_DATE, 'FUTURE_DATE:enrollment_date', NULL),
        IFF(s.LAST_FLIGHT_DATE > s.BUSINESS_DATE, 'FUTURE_DATE:last_flight_date', NULL),
        IFF(s.DOB > s.BUSINESS_DATE, 'FUTURE_DATE:dob', NULL),
        IFF(s.LAST_FLIGHT_DATE < s.ENROLLMENT_DATE, 'FLIGHT_BEFORE_ENROLLMENT', NULL),
        IFF(s.DOB >= s.ENROLLMENT_DATE, 'DOB_NOT_BEFORE_ENROLLMENT', NULL),
        IFF(s.AGE > 120, 'AGE_OUT_OF_RANGE:' || s.AGE, NULL),
        -- key-column uniqueness within one file
        IFF(r.MEMBER_ID IS NOT NULL
            AND COUNT(*) OVER (PARTITION BY s.SOURCE_FILE, r.MEMBER_ID) > 1,
            'DUPLICATE_KEY_IN_FILE:member_id', NULL)
    ) AS ERRORS
FROM SKYPOINTS.STAGING.STG_MEMBER s
JOIN SKYPOINTS.RAW.RAW_MEMBER r
  ON r.SOURCE_FILE = s.SOURCE_FILE
 AND r.SOURCE_ROW = s.SOURCE_ROW
WHERE s.BUSINESS_DATE = $BUSINESS_DATE;

UPDATE SKYPOINTS.STAGING.STG_MEMBER s
   SET DQ_ERRORS = d.ERRORS
  FROM SKYPOINTS.STAGING.DQ_RESULT d
 WHERE s.SOURCE_FILE = d.SOURCE_FILE
   AND s.SOURCE_ROW = d.SOURCE_ROW;

DELETE FROM SKYPOINTS.STAGING.MEMBER_QUARANTINE WHERE BUSINESS_DATE = $BUSINESS_DATE;

INSERT INTO SKYPOINTS.STAGING.MEMBER_QUARANTINE
    (SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE, MEMBER_NAME, MEMBER_ID, DQ_ERRORS)
SELECT SOURCE_FILE, SOURCE_ROW, BUSINESS_DATE, MEMBER_NAME, MEMBER_ID, DQ_ERRORS
FROM SKYPOINTS.STAGING.STG_MEMBER
WHERE BUSINESS_DATE = $BUSINESS_DATE
  AND ARRAY_SIZE(DQ_ERRORS) > 0;
