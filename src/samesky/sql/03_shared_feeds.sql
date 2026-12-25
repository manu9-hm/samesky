-- Websites that give the same actual times almost every time are showing one feed.
-- Actual times are used because scheduled times agree everywhere.
CREATE TABLE same_feed AS
SELECT a.source AS source_a, b.source AS source_b,
       count(*) AS both_reported, round(avg(a.minutes = b.minutes), 4) AS agreement
FROM readings a
JOIN readings b ON a.flight = b.flight AND a.field = b.field AND a.source <> b.source
WHERE a.field IN ('act_dep', 'act_arr')
  AND a.minutes IS NOT NULL AND b.minutes IS NOT NULL
  AND a.source NOT IN (SELECT source FROM airline_sites)
  AND b.source NOT IN (SELECT source FROM airline_sites)
GROUP BY a.source, b.source
HAVING count(*) >= 30 AND avg(a.minutes = b.minutes) >= 0.95;

-- Follow the links, and name each group after its first member.
CREATE TABLE feeds AS
WITH RECURSIVE linked (source, member) AS (
    SELECT DISTINCT source, source FROM readings
    UNION
    SELECT l.source, s.source_b FROM linked l JOIN same_feed s ON s.source_a = l.member
)
SELECT source, min(member) AS feed FROM linked GROUP BY source;
