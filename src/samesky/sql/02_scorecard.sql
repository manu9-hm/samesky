-- How often does each website match the airline, field by field?
CREATE VIEW airline_values AS
SELECT r.flight, r.field, min(r.minutes) AS minutes
FROM readings r JOIN airline_sites USING (source)
WHERE r.minutes IS NOT NULL
GROUP BY r.flight, r.field
HAVING count(DISTINCT r.minutes) = 1;

CREATE VIEW compared AS
SELECT r.source, r.flight, r.field, r.minutes, r.note,
       r.minutes = a.minutes AS is_right,
       -- Shortest way round the clock, so 23:58 against 00:03 is -5 and not 1435.
       (r.minutes - a.minutes + 2160) % 1440 - 720 AS minutes_off
FROM readings r
JOIN airline_values a USING (flight, field)
WHERE r.minutes IS NOT NULL
  AND r.source NOT IN (SELECT source FROM airline_sites);

-- One is added to the hits and two to the tries, so that a site with one lucky
-- match does not outrank a site with ninety.
CREATE TABLE scorecard AS
WITH ranked AS (
    SELECT source, field, minutes_off,
           row_number() OVER w AS n, count(*) OVER (PARTITION BY source, field) AS total
    FROM compared
    WINDOW w AS (PARTITION BY source, field ORDER BY minutes_off)
), middle AS (
    SELECT source, field, avg(minutes_off) AS median_off
    FROM ranked WHERE n IN ((total + 1) / 2, (total + 2) / 2)
    GROUP BY source, field
)
SELECT c.source, c.field, count(*) AS checked, sum(is_right) AS matched,
       round(1.0 * sum(is_right) / count(*), 4) AS match_rate,
       (sum(is_right) + 1.0) / (count(*) + 2) AS trust,
       m.median_off
FROM compared c JOIN middle m USING (source, field)
GROUP BY c.source, c.field;
