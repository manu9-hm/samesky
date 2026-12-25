-- Would the pipeline be right without the airline's website?
-- Hide the airline, rebuild every value the airline had confirmed, and compare.
-- Flights are split in five. Each part is scored with a scorecard built from the other four.
CREATE TABLE backtest AS
WITH parts AS (
    SELECT flight, (row_number() OVER (ORDER BY flight) - 1) % 5 AS part
    FROM (SELECT DISTINCT flight FROM readings)
), votes AS (
    SELECT flight, field, minutes,
           row_number() OVER (PARTITION BY flight, field ORDER BY count(*) DESC, minutes) AS place
    FROM compared GROUP BY flight, field, minutes
), feed_votes AS (
    SELECT c.flight, c.field, c.minutes,
           row_number() OVER (
               PARTITION BY c.flight, c.field ORDER BY count(DISTINCT f.feed) DESC, c.minutes
           ) AS place
    FROM compared c JOIN feeds f USING (source) GROUP BY c.flight, c.field, c.minutes
), records AS (
    SELECT held.part, c.source, c.field, (sum(c.is_right) + 1.0) / (count(*) + 2) AS trust
    FROM (SELECT DISTINCT part FROM parts) held
    JOIN parts p ON p.part <> held.part
    JOIN compared c ON c.flight = p.flight
    GROUP BY held.part, c.source, c.field
), best AS (
    SELECT c.flight, c.field, c.minutes,
           row_number() OVER (
               PARTITION BY c.flight, c.field ORDER BY coalesce(r.trust, 0) DESC, c.source
           ) AS place
    FROM compared c JOIN parts p USING (flight)
    LEFT JOIN records r ON r.part = p.part AND r.source = c.source AND r.field = c.field
), guesses AS (
    SELECT 'majority vote' AS method, * FROM votes
    UNION ALL SELECT 'one vote per feed', * FROM feed_votes
    UNION ALL SELECT 'best site first', * FROM best
)
SELECT g.method, a.flight, a.field, a.minutes AS airline, g.minutes AS guess,
       a.minutes = g.minutes AS is_right
FROM airline_values a JOIN guesses g USING (flight, field)
WHERE g.place = 1;
