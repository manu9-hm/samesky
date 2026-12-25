-- Which websites are usually wrong about a field, and by how much?
SELECT source, field, checked, match_rate, median_off AS typical_minutes_off
FROM scorecard
WHERE checked >= 20 AND match_rate < 0.5
ORDER BY match_rate, field, source;
