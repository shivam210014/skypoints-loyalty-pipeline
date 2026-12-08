-- =====================================================================================
-- 09 COPY RAW: load new files from the stages into the raw tables (daily)
--
-- COPY INTO runs in parallel across files and remembers which files it has already
-- loaded (for 64 days), so running it again, or alongside Snowpipe, never loads a file
-- twice. In production Snowpipe would run these same statements as files land
-- (AUTO_INGEST); the Airflow DAG still runs this step as a catch-up.
-- =====================================================================================

USE SCHEMA SKYPOINTS.RAW;

-- Member files: the business date is read from the file name (_YYYYMMDD_HHMMSSTT).
COPY INTO RAW_MEMBER_LINE (SOURCE_FILE, SOURCE_ROW, LINE, BUSINESS_DATE)
FROM (
    SELECT METADATA$FILENAME,
           METADATA$FILE_ROW_NUMBER,
           $1,
           TO_DATE(REGEXP_SUBSTR(METADATA$FILENAME, '_([0-9]{8})_[0-9]{8}[.]', 1, 1, 'e', 1),
                   'YYYYMMDD')
    FROM @MEMBER_STAGE
)
PATTERN = '.*SKYPOINTS_MEMBERS_[0-9]{8}_[0-9]{8}[.]txt';
-- Files whose name does not match are not loaded; 14_dq_checks.sql lists them.

-- Redemption feed: one JSON document per row, business date = the feed_date inside it.
COPY INTO RAW_REDEMPTION (SOURCE_FILE, PAYLOAD, BUSINESS_DATE)
FROM (
    SELECT METADATA$FILENAME, $1,
           TO_DATE($1:feed_date::VARCHAR, 'YYYYMMDD')
    FROM @REDEMPTION_STAGE
);
