-- =====================================================================================
-- 05 FUNCTIONS: the one definition of Age and Stale_Member
--
-- Age and Stale_Member are not facts: they depend on the date you ask. Every layer
-- calls these functions with its own as-of date:
--   staging (10_load_staging.sql)  -> the file's BUSINESS_DATE (record of that day)
--   country views (06_views.sql)   -> CURRENT_DATE() (always correct today)
--   a campaign snapshot            -> the snapshot date
-- Changing the rule (e.g. 90 -> 120 days) is one edit here.
-- Python twins: age_on() and stale_on() in src/skypoints/dates.py.
-- =====================================================================================

USE SCHEMA SKYPOINTS.CORE;

-- Whole years from DOB to AS_OF, minus one if the birthday has not come yet that year.
-- NULL when DOB is unknown.
CREATE OR REPLACE FUNCTION MEMBER_AGE(DOB DATE, AS_OF DATE)
RETURNS NUMBER(3)
AS
$$
    DATEDIFF('year', DOB, AS_OF) - IFF(TO_CHAR(AS_OF, 'MMDD') < TO_CHAR(DOB, 'MMDD'), 1, 0)
$$;

-- 'Y' when more than 90 days passed since the last flight, 'N' otherwise,
-- NULL when the member has never flown.
CREATE OR REPLACE FUNCTION STALE_FLAG(LAST_FLIGHT DATE, AS_OF DATE)
RETURNS VARCHAR(1)
AS
$$
    CASE WHEN LAST_FLIGHT IS NULL THEN NULL
         WHEN DATEDIFF('day', LAST_FLIGHT, AS_OF) > 90 THEN 'Y'
         ELSE 'N'
    END
$$;
