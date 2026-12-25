-- Which values still need someone to confirm them?
SELECT flight, field, printf('%02d:%02d', minutes / 60, minutes % 60) AS suggested,
       source AS suggested_by, round(trust, 2) AS trust
FROM trusted WHERE needs_review ORDER BY flight, field;
