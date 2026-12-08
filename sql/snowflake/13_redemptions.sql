-- =====================================================================================
-- 13 REDEMPTIONS: flatten the JSON feed and join it back to members
-- =====================================================================================

SET BUSINESS_DATE = '2026-12-08';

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
        item.value:miles_redeemed::NUMBER                       AS MILES_REDEEMED,
        UPPER(item.value:status::VARCHAR)                       AS STATUS,
        raw.SOURCE_FILE,
        raw.BUSINESS_DATE
    FROM SKYPOINTS.RAW.RAW_REDEMPTION raw,
         LATERAL FLATTEN(INPUT => raw.PAYLOAD:redemptions) item
    WHERE raw.BUSINESS_DATE = $BUSINESS_DATE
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
--   * LEFT JOIN so no redemption is lost when its member is unknown (MEMBER_FOUND).
--   * The join key is the member ID. The profile spec has a Member_Id field; the
--     supplied files only carry per-file row numbers (1, 2, 3), so those IDs are not
--     unique and are excluded from the lookup instead of matching several people.
--   * Both sides are VARCHAR, so '022345' and '22345' are never silently equal.
CREATE OR REPLACE VIEW SKYPOINTS.CORE.V_REDEMPTION_ENRICHED AS
WITH unique_ids AS (
    SELECT *
    FROM SKYPOINTS.CORE.MEMBER_CURRENT
    WHERE SOURCE_MEMBER_ID IS NOT NULL
    QUALIFY COUNT(*) OVER (PARTITION BY SOURCE_MEMBER_ID) = 1
)
SELECT
    r.*,
    m.MEMBER_NAME,
    m.COUNTRY_CODE,
    m.TIER_CODE,
    m.MEMBER_NAME IS NOT NULL AS MEMBER_FOUND
FROM SKYPOINTS.CORE.REDEMPTION_FLAT r
LEFT JOIN unique_ids m
  ON m.SOURCE_MEMBER_ID = r.MEMBER_ID;
