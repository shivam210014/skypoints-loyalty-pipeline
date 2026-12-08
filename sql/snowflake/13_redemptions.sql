-- =====================================================================================
-- 13 REDEMPTIONS: flatten the JSON feed and join it back to members
-- =====================================================================================

SET BUSINESS_DATE = '2024-01-15';

-- LATERAL FLATTEN turns each document's "redemptions" array into one row per txn.
-- QUALIFY keeps one row per TXN_ID if a partner resends a transaction.
-- MERGE makes re-running the same day safe.
MERGE INTO SKYPOINTS.CORE.REDEMPTION_FLAT t
USING (
    SELECT
        item.value:txn_id::VARCHAR                              AS TXN_ID,
        raw.PAYLOAD:member_id::VARCHAR                          AS MEMBER_ID,
        TRY_TO_DATE(raw.PAYLOAD:feed_date::VARCHAR, 'YYYYMMDD') AS FEED_DATE,
        TRY_TO_DATE(item.value:txn_date::VARCHAR, 'YYYYMMDD')   AS TXN_DATE,
        item.value:partner::VARCHAR                             AS PARTNER,
        -- Only a JSON integer counts as miles; true/"5000" become NULL and are flagged
        IFF(TYPEOF(item.value:miles_redeemed) = 'INTEGER',
            item.value:miles_redeemed::NUMBER, NULL)            AS MILES_REDEEMED,
        UPPER(item.value:status::VARCHAR)                       AS STATUS,
        raw.SOURCE_FILE,
        raw.BUSINESS_DATE
    FROM SKYPOINTS.RAW.RAW_REDEMPTION raw,
         LATERAL FLATTEN(INPUT => raw.PAYLOAD:redemptions) item
    WHERE raw.BUSINESS_DATE = $BUSINESS_DATE
      AND IS_ARRAY(raw.PAYLOAD:redemptions)        -- FLATTEN of an object yields its keys
      AND item.value:txn_id IS NOT NULL
      AND raw.PAYLOAD:member_id IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY TXN_ID ORDER BY raw.LOAD_TS DESC) = 1
) s
ON t.TXN_ID = s.TXN_ID
WHEN NOT MATCHED THEN INSERT
    (TXN_ID, MEMBER_ID, FEED_DATE, TXN_DATE, PARTNER, MILES_REDEEMED, STATUS,
     SOURCE_FILE, BUSINESS_DATE)
VALUES
    (s.TXN_ID, s.MEMBER_ID, s.FEED_DATE, s.TXN_DATE, s.PARTNER, s.MILES_REDEEMED,
     s.STATUS, s.SOURCE_FILE, s.BUSINESS_DATE);

-- Joining back to the member profile:
--   * Key: MEMBER_ID. It is mandatory in the member feed and present in every JSON
--     document; MEMBER_CURRENT holds one row per MEMBER_ID, so no fan-out.
--   * LEFT JOIN so no redemption is lost when its member's profile has not arrived yet;
--     MEMBER_FOUND flags those so they can be re-checked on a later run.
--   * Both sides are VARCHAR, so '022345' and '22345' are never silently equal.
--   * The join uses the member's CURRENT country. Reporting by the country at the time
--     of the redemption would need member history (SCD2), which is out of scope.
CREATE OR REPLACE VIEW SKYPOINTS.CORE.V_REDEMPTION_ENRICHED AS
SELECT
    r.*,
    m.MEMBER_NAME,
    m.COUNTRY_CODE,
    m.TIER_CODE,
    m.MEMBER_ID IS NOT NULL AS MEMBER_FOUND
FROM SKYPOINTS.CORE.REDEMPTION_FLAT r
LEFT JOIN SKYPOINTS.CORE.MEMBER_CURRENT m
  ON m.MEMBER_ID = r.MEMBER_ID;
