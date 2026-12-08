-- =====================================================================================
-- 06 LIVE COUNTRY VIEWS
--
-- The country tables store AGE and STALE_MEMBER as of the day each row was loaded
-- (labelled by AS_OF_DATE). A member missing from later files would keep those values,
-- e.g. STALE_MEMBER = 'N' two years after their last flight.
--
-- These views recalculate both from the stored facts (DOB, LAST_FLIGHT_DATE) using
-- today's date, so they are always correct and need no daily rewrite of the tables.
-- Country teams query the views.
--
-- Performance tip: to find stale members in a large table, filter on the stored date,
--     WHERE LAST_FLIGHT_DATE < DATEADD('day', -90, CURRENT_DATE())
-- rather than on STALE_MEMBER: Snowflake can then skip whole blocks of recent flyers.
-- =====================================================================================

USE SCHEMA SKYPOINTS.CORE;

CREATE OR REPLACE VIEW V_MEMBER_CURRENT AS
SELECT * EXCLUDE (AGE, STALE_MEMBER, AS_OF_DATE),
       MEMBER_AGE(DOB, CURRENT_DATE())              AS AGE,
       STALE_FLAG(LAST_FLIGHT_DATE, CURRENT_DATE()) AS STALE_MEMBER,
       CURRENT_DATE()                               AS AS_OF_DATE
FROM MEMBER_CURRENT;

CREATE OR REPLACE VIEW V_TABLE_USA AS
SELECT * EXCLUDE (AGE, STALE_MEMBER, AS_OF_DATE),
       MEMBER_AGE(DOB, CURRENT_DATE())              AS AGE,
       STALE_FLAG(LAST_FLIGHT_DATE, CURRENT_DATE()) AS STALE_MEMBER,
       CURRENT_DATE()                               AS AS_OF_DATE
FROM TABLE_USA;

CREATE OR REPLACE VIEW V_TABLE_INDIA AS
SELECT * EXCLUDE (AGE, STALE_MEMBER, AS_OF_DATE),
       MEMBER_AGE(DOB, CURRENT_DATE())              AS AGE,
       STALE_FLAG(LAST_FLIGHT_DATE, CURRENT_DATE()) AS STALE_MEMBER,
       CURRENT_DATE()                               AS AS_OF_DATE
FROM TABLE_INDIA;

CREATE OR REPLACE VIEW V_TABLE_PHILIPPINES AS
SELECT * EXCLUDE (AGE, STALE_MEMBER, AS_OF_DATE),
       MEMBER_AGE(DOB, CURRENT_DATE())              AS AGE,
       STALE_FLAG(LAST_FLIGHT_DATE, CURRENT_DATE()) AS STALE_MEMBER,
       CURRENT_DATE()                               AS AS_OF_DATE
FROM TABLE_PHILIPPINES;

CREATE OR REPLACE VIEW V_TABLE_CANADA AS
SELECT * EXCLUDE (AGE, STALE_MEMBER, AS_OF_DATE),
       MEMBER_AGE(DOB, CURRENT_DATE())              AS AGE,
       STALE_FLAG(LAST_FLIGHT_DATE, CURRENT_DATE()) AS STALE_MEMBER,
       CURRENT_DATE()                               AS AS_OF_DATE
FROM TABLE_CANADA;

CREATE OR REPLACE VIEW V_TABLE_AUSTRALIA AS
SELECT * EXCLUDE (AGE, STALE_MEMBER, AS_OF_DATE),
       MEMBER_AGE(DOB, CURRENT_DATE())              AS AGE,
       STALE_FLAG(LAST_FLIGHT_DATE, CURRENT_DATE()) AS STALE_MEMBER,
       CURRENT_DATE()                               AS AS_OF_DATE
FROM TABLE_AUSTRALIA;
