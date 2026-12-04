-- Run once in Supabase SQL Editor. Requires the previous process_ad_playback RPC.
-- Existing campaigns with a city are intentionally broadened to that whole city.
-- State-only / area-only legacy campaigns are not broadened.
BEGIN;
CREATE OR REPLACE FUNCTION public.sound_city_key(value text)
RETURNS text LANGUAGE sql IMMUTABLE SET search_path = '' AS $$
 SELECT CASE lower(regexp_replace(btrim(value), '[[:space:]]+', ' ', 'g'))
   WHEN 'new delhi' THEN 'Delhi'
   WHEN 'delhi' THEN 'Delhi'
   WHEN 'nct of delhi' THEN 'Delhi'
   WHEN 'national capital territory of delhi' THEN 'Delhi'
   WHEN 'noida' THEN 'Noida'
   WHEN 'new okhla industrial development authority' THEN 'Noida'
   WHEN 'greater noida' THEN 'Greater Noida'
   WHEN 'gurgaon' THEN 'Gurugram'
   WHEN 'gurugram' THEN 'Gurugram'
   WHEN 'bangalore' THEN 'Bengaluru'
   WHEN 'bengaluru' THEN 'Bengaluru'
   WHEN 'bombay' THEN 'Mumbai'
   WHEN 'mumbai' THEN 'Mumbai'
   WHEN 'calcutta' THEN 'Kolkata'
   WHEN 'kolkata' THEN 'Kolkata'
   WHEN 'madras' THEN 'Chennai'
   WHEN 'chennai' THEN 'Chennai'
   ELSE NULLIF(regexp_replace(btrim(value), '[[:space:]]+', ' ', 'g'), '')
 END;
$$;
CREATE OR REPLACE FUNCTION public.sound_normalize_listener_city()
RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
 NEW.city := public.sound_city_key(NEW.city);
 NEW.country := NULLIF(btrim(NEW.country), '');
 RETURN NEW;
END;
$$;
CREATE OR REPLACE FUNCTION public.sound_normalize_campaign_city()
RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
 NEW.city := public.sound_city_key(NEW.city);
 NEW.country := btrim(NEW.country);
 IF NEW.city IS NOT NULL THEN
   NEW.state := NULL;
   NEW.area := NULL;
   NEW.pincode := NULL;
 END IF;
 RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS sound_listener_city_normalize ON public.profiles;
CREATE TRIGGER sound_listener_city_normalize
BEFORE INSERT OR UPDATE OF city, country ON public.profiles
FOR EACH ROW EXECUTE FUNCTION public.sound_normalize_listener_city();
DROP TRIGGER IF EXISTS sound_campaign_city_normalize ON public.ad_locations;
CREATE TRIGGER sound_campaign_city_normalize
BEFORE INSERT OR UPDATE OF city, country, state, area, pincode ON public.ad_locations
FOR EACH ROW EXECUTE FUNCTION public.sound_normalize_campaign_city();
UPDATE public.profiles SET city = city WHERE city IS NOT NULL;
UPDATE public.ad_locations SET city = city WHERE NULLIF(btrim(city),'') IS NOT NULL;
REVOKE ALL ON FUNCTION public.sound_city_key(text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.sound_city_key(text) TO service_role;
REVOKE ALL ON FUNCTION public.sound_normalize_listener_city() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.sound_normalize_campaign_city() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.sound_normalize_listener_city() TO service_role;
GRANT EXECUTE ON FUNCTION public.sound_normalize_campaign_city() TO service_role;
COMMIT;
-- Inspect normalized campaign targets and aliases after applying.
SELECT a.title, l.country, l.city, l.state, l.area, l.pincode
FROM public.ad_locations l JOIN public.advertisements a ON a.id=l.ad_id
ORDER BY a.created_at DESC;
