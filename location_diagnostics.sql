-- Read-only. Run in Supabase SQL Editor.
-- Shows recent listening sessions and number of completed tracks.
SELECT p.email, h.session_id, count(*) AS starts,
       count(*) FILTER (WHERE h.completed) AS completed_songs,
       max(h.played_at) AS last_played
FROM public.listening_history h
JOIN public.profiles p ON p.id = h.user_id
GROUP BY p.email, h.session_id
ORDER BY last_played DESC LIMIT 20;

-- Inspect listener profile and ad eligibility. Replace email with the listener login email.
WITH listener AS (
  SELECT * FROM public.profiles WHERE role = 'user'
  AND lower(email) = lower('YOUR_LISTENER_EMAIL')
)
SELECT u.email, u.country AS listener_country, u.state AS listener_state,
 u.city AS listener_city, u.area AS listener_area,
 a.title, a.status, w.balance, w.reserved_coins,
 l.country AS target_country, l.state AS target_state,
 l.city AS target_city, l.area AS target_area, l.pincode,
 CASE
   WHEN a.status <> 'active' THEN 'Campaign not active'
   WHEN w.balance - w.reserved_coins < 1 THEN 'No available coins'
   WHEN a.duration IS NULL OR a.duration <= 0 THEN 'Invalid duration'
   WHEN a.starts_at IS NULL OR a.starts_at > now() OR (a.ends_at IS NOT NULL AND a.ends_at <= now()) THEN 'Outside campaign schedule'
   WHEN l.id IS NULL THEN 'No targeting row'
   WHEN l.pincode IS NOT NULL THEN 'Pincode is unsupported'
   WHEN lower(l.country) IS DISTINCT FROM lower(coalesce(u.country,'India')) THEN 'Country mismatch'
   WHEN l.state IS NOT NULL AND lower(l.state) IS DISTINCT FROM lower(u.state) THEN 'State mismatch'
   WHEN l.city IS NOT NULL AND lower(l.city) IS DISTINCT FROM lower(u.city) THEN 'City mismatch'
   WHEN l.area IS NOT NULL AND lower(l.area) IS DISTINCT FROM lower(u.area) THEN 'Area mismatch'
   ELSE 'Eligible (if an ad break is due)'
 END AS result
FROM listener u CROSS JOIN public.advertisements a
JOIN public.wallets w ON w.advertiser_id=a.advertiser_id
LEFT JOIN public.ad_locations l ON l.ad_id=a.id
ORDER BY a.created_at DESC;

-- Confirm recent ad requests and actual completed impressions.
SELECT a.title, i.status, i.session_id, i.break_number,
       i.started_at, i.completed_at, i.coin_cost
FROM public.ad_impressions i
JOIN public.advertisements a ON a.id=i.ad_id
ORDER BY i.started_at DESC LIMIT 20;
