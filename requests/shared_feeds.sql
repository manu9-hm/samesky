-- Which websites show the same feed, so agreement between them proves nothing?
SELECT feed, count(*) AS websites, group_concat(source, ', ') AS members
FROM (SELECT source, feed FROM feeds ORDER BY source)
GROUP BY feed HAVING count(*) > 1
ORDER BY websites DESC, feed;
