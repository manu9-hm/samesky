-- How late does each airline arrive, using confirmed times only?
SELECT substr(a.flight, 1, 2) AS airline, count(*) AS flights,
       round(avg((a.minutes - s.minutes + 2160) % 1440 - 720), 1) AS average_minutes_late,
       sum((a.minutes - s.minutes + 2160) % 1440 - 720 >= 15) AS late_15_or_more
FROM trusted a
JOIN trusted s ON s.flight = a.flight AND s.field = 'sched_arr'
WHERE a.field = 'act_arr' AND NOT a.needs_review
GROUP BY airline ORDER BY airline;
