-- One value per flight and field. A person's decision wins, then the airline's own
-- website, then the website with the best record for that field.
CREATE TABLE trusted AS
WITH candidates AS (
    SELECT flight, field, minutes, 'decision' AS basis, decided_by AS source, 1.0 AS trust, 1 AS tier
    FROM decisions
    UNION ALL
    SELECT flight, field, minutes, 'airline', 'airline', 1.0, 2 FROM airline_values
    UNION ALL
    SELECT r.flight, r.field, r.minutes, 'best site', r.source, coalesce(s.trust, 0), 3
    FROM readings r LEFT JOIN scorecard s USING (source, field)
    WHERE r.minutes IS NOT NULL AND r.source NOT IN (SELECT source FROM airline_sites)
), ranked AS (
    SELECT *, row_number() OVER (
        PARTITION BY flight, field ORDER BY tier, trust DESC, source
    ) AS place
    FROM candidates
), wanted AS (
    SELECT DISTINCT flight, field FROM readings
)
SELECT w.flight, w.field, r.minutes, coalesce(r.basis, 'missing') AS basis, r.source,
       round(r.trust, 4) AS trust,
       coalesce(r.basis, 'missing') IN ('best site', 'missing') AS needs_review
FROM wanted w
LEFT JOIN ranked r ON r.flight = w.flight AND r.field = w.field AND r.place = 1;

-- What happened to every value that came in.
CREATE TABLE change_log AS
SELECT r.row_id, r.source, r.flight, r.field, r.raw_value, r.minutes AS read_as,
       t.minutes AS trusted, t.basis,
       CASE
           WHEN t.minutes IS NULL THEN 'still missing'
           WHEN r.minutes IS NULL THEN 'filled'
           WHEN r.minutes <> t.minutes THEN 'corrected'
           WHEN r.status = 'reformatted' THEN 'reformatted'
           ELSE 'unchanged'
       END AS action
FROM readings r JOIN trusted t USING (flight, field);
