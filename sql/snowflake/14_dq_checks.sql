-- =====================================================================================
-- 14 DATA-QUALITY CHECKS, run after each load.
-- Checks 0a, 1-4 and 9 should return 0 rows / DIFF = 0; orchestration fails the batch
-- on any other result. Checks 0b and 5-8 are reports for the source-system team.
-- =====================================================================================

SET BUSINESS_DATE = '2024-01-15';

-- 0. Files in the stage whose name has no _YYYYMMDD_HHMMSSTT timestamp: COPY skipped
--    them (expect 0 rows)
SELECT METADATA$FILENAME AS SOURCE_FILE
FROM @SKYPOINTS.RAW.MEMBER_STAGE
WHERE NOT REGEXP_LIKE(METADATA$FILENAME, '.*SKYPOINTS_MEMBERS_[0-9]{8}_[0-9]{8}[.]txt')
GROUP BY 1;

-- 0a. Files rejected: header missing a mandatory column (expect 0 rows)
SELECT SOURCE_FILE, LINE AS HEADER
FROM SKYPOINTS.RAW.RAW_MEMBER_LINE
WHERE BUSINESS_DATE = $BUSINESS_DATE
  AND STARTSWITH(LINE, '|H|')
  AND NOT (ARRAY_CONTAINS('Member_Name'::VARIANT, SPLIT(LINE, '|'))
       AND ARRAY_CONTAINS('Member_Id'::VARIANT, SPLIT(LINE, '|'))
       AND ARRAY_CONTAINS('Enrollment_Date'::VARIANT, SPLIT(LINE, '|')));

-- 0b. Unknown header columns: the file still loads, these columns are ignored (report)
SELECT l.SOURCE_FILE, ARRAY_AGG(c.value::VARCHAR) AS UNKNOWN_COLUMNS
FROM SKYPOINTS.RAW.RAW_MEMBER_LINE l,
     LATERAL FLATTEN(INPUT => SPLIT(l.LINE, '|')) c
WHERE l.BUSINESS_DATE = $BUSINESS_DATE
  AND STARTSWITH(l.LINE, '|H|')
  AND c.index >= 2                                   -- skip '' and 'H'
  AND c.value::VARCHAR <> ''                         -- trailing pipe
  AND c.value::VARCHAR NOT IN ('Member_Name', 'Member_Id', 'Enrollment_Date',
        'Last_Flight_Date', 'Tier_Code', 'Agent_Name', 'State', 'Country', 'Post_Code',
        'DOB', 'Is_Active')
GROUP BY l.SOURCE_FILE;

-- 1. Key uniqueness in MEMBER_CURRENT (expect 0 rows; PRIMARY KEY is not enforced)
SELECT MEMBER_ID, COUNT(*) AS N
FROM SKYPOINTS.CORE.MEMBER_CURRENT
GROUP BY MEMBER_ID HAVING COUNT(*) > 1;

-- 2. No member in more than one country table (expect 0 rows)
SELECT MEMBER_ID, COUNT(*) AS N
FROM (
              SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_USA
    UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_INDIA
    UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_PHILIPPINES
    UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_CANADA
    UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_AUSTRALIA
)
GROUP BY MEMBER_ID HAVING COUNT(*) > 1;

-- 3. Country tables add up to MEMBER_CURRENT (expect DIFF = 0)
SELECT (SELECT COUNT(*) FROM SKYPOINTS.CORE.MEMBER_CURRENT)
     - (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_USA)
     - (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_INDIA)
     - (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_PHILIPPINES)
     - (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_CANADA)
     - (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_AUSTRALIA) AS DIFF;

-- 4. Row reconciliation: every detail line reached RAW_MEMBER and STG_MEMBER
SELECT
    (SELECT COUNT(*) FROM SKYPOINTS.RAW.RAW_MEMBER_LINE
      WHERE BUSINESS_DATE = $BUSINESS_DATE AND STARTSWITH(LINE, '|D|'))  AS DETAIL_LINES,
    (SELECT COUNT(*) FROM SKYPOINTS.RAW.RAW_MEMBER
      WHERE BUSINESS_DATE = $BUSINESS_DATE)                              AS RAW_ROWS,
    (SELECT COUNT(*) FROM SKYPOINTS.STAGING.STG_MEMBER
      WHERE BUSINESS_DATE = $BUSINESS_DATE)                              AS STG_ROWS,
    (SELECT COUNT(*) FROM SKYPOINTS.STAGING.MEMBER_QUARANTINE
      WHERE BUSINESS_DATE = $BUSINESS_DATE)                              AS QUARANTINED;

-- 5. Column loss between raw and staging (the PDF's staging table lost Agent_Name for
--    4 of 5 rows). Any column with fewer non-empty values in staging is a load defect.
SELECT
    COUNT(r.AGENT_NAME) AS RAW_AGENT,  COUNT(s.AGENT_NAME) AS STG_AGENT,
    COUNT(r.STATE)      AS RAW_STATE,  COUNT(s.STATE)      AS STG_STATE,
    COUNT(r.TIER_CODE)  AS RAW_TIER,   COUNT(s.TIER_CODE)  AS STG_TIER,
    COUNT(r.IS_ACTIVE)  AS RAW_ACTIVE, COUNT(s.IS_ACTIVE)  AS STG_ACTIVE
FROM SKYPOINTS.RAW.RAW_MEMBER r
JOIN SKYPOINTS.STAGING.STG_MEMBER s
  ON s.SOURCE_FILE = r.SOURCE_FILE AND s.SOURCE_ROW = r.SOURCE_ROW
WHERE r.BUSINESS_DATE = $BUSINESS_DATE;

-- 6. Quarantine reasons for the day
SELECT e.value::VARCHAR AS REASON, COUNT(*) AS N
FROM SKYPOINTS.STAGING.MEMBER_QUARANTINE q,
     LATERAL FLATTEN(INPUT => q.DQ_ERRORS) e
WHERE q.BUSINESS_DATE = $BUSINESS_DATE
GROUP BY 1 ORDER BY 2 DESC;

-- 7. Member Name is the spec's key column: names used by more than one Member_Id
SELECT MEMBER_NAME, ARRAY_AGG(DISTINCT MEMBER_ID) AS MEMBER_IDS
FROM SKYPOINTS.CORE.MEMBER_CURRENT
GROUP BY MEMBER_NAME HAVING COUNT(DISTINCT MEMBER_ID) > 1;

-- 8. Member IDs of an unusual length (sample: 22345 and 2256 next to 223457),
--    a sign of truncation or lost leading zeros
WITH usual AS (
    SELECT MODE(LENGTH(MEMBER_ID)) AS LEN FROM SKYPOINTS.CORE.MEMBER_CURRENT
)
SELECT c.MEMBER_ID, c.MEMBER_NAME, LENGTH(c.MEMBER_ID) AS LEN, u.LEN AS USUAL_LEN
FROM SKYPOINTS.CORE.MEMBER_CURRENT c CROSS JOIN usual u
WHERE LENGTH(c.MEMBER_ID) <> u.LEN;

-- 9. Redemptions: invalid values (expect 0 rows)
SELECT * FROM SKYPOINTS.CORE.REDEMPTION_FLAT
WHERE BUSINESS_DATE = $BUSINESS_DATE
  AND (FEED_DATE IS NULL OR TXN_DATE IS NULL OR TXN_DATE > FEED_DATE
       OR PARTNER IS NULL OR TRIM(PARTNER) = ''
       OR MILES_REDEEMED IS NULL OR MILES_REDEEMED <= 0
       OR STATUS NOT IN ('COMPLETED', 'PENDING', 'CANCELLED', 'FAILED'));

-- 9b. JSON documents whose "redemptions" is missing or not an array (expect 0 rows)
SELECT SOURCE_FILE, PAYLOAD:member_id::VARCHAR AS MEMBER_ID
FROM SKYPOINTS.RAW.RAW_REDEMPTION
WHERE BUSINESS_DATE = $BUSINESS_DATE
  AND NOT IS_ARRAY(PAYLOAD:redemptions);

-- 10. Redemptions whose member has no profile yet (report; re-check next run)
SELECT COUNT(*) AS UNMATCHED
FROM SKYPOINTS.CORE.V_REDEMPTION_ENRICHED
WHERE BUSINESS_DATE = $BUSINESS_DATE AND NOT MEMBER_FOUND;
