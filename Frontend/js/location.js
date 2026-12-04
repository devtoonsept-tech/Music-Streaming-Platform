'use strict';

const SoundLocation = (() => {
  const endpoint = 'https://api.bigdatacloud.net/data/reverse-geocode-client';
  const refreshInterval = 120000;
  const cityAliases = new Map(Object.entries({
    'new delhi': 'Delhi',
    'delhi': 'Delhi',
    'nct of delhi': 'Delhi',
    'national capital territory of delhi': 'Delhi',
    'noida': 'Noida',
    'new okhla industrial development authority': 'Noida',
    'greater noida': 'Greater Noida',
    'gurgaon': 'Gurugram',
    'gurugram': 'Gurugram',
    'bangalore': 'Bengaluru',
    'bengaluru': 'Bengaluru',
    'bombay': 'Mumbai',
    'mumbai': 'Mumbai',
    'calcutta': 'Kolkata',
    'kolkata': 'Kolkata',
    'madras': 'Chennai',
    'chennai': 'Chennai'
  }));

  function clean(value) {
    return typeof value === 'string' ? value.trim().replace(/\s+/g, ' ').slice(0, 100) : '';
  }

  function cityName(value) {
    const city = clean(value);
    return cityAliases.get(city.toLowerCase()) || city;
  }

  function fromGeocode(data, accurate) {
    const country = clean(data.countryName);
    if (!country) throw new Error('The location service could not find your country.');

    const locality = clean(data.locality);
    const city = clean(data.city);
    const cityFromDevice = accurate && !/^ip/i.test(clean(data.lookupSource));
    let resolved = city || locality;
    if (country === 'India') {
      const knownCity = cityAliases.get(city.toLowerCase());
      const knownLocality = cityAliases.get(locality.toLowerCase());
      resolved = knownCity === 'Greater Noida' && knownLocality === 'Noida'
        ? knownCity : knownLocality || knownCity || resolved;
    }
    return {
      country,
      city: cityFromDevice ? resolved || null : null,
      state: cityFromDevice ? clean(data.principalSubdivision) || null : null,
      area: cityFromDevice && locality && locality !== resolved ? locality : null
    };
  }

  async function permission() {
    try {
      return (await navigator.permissions.query({name: 'geolocation'})).state;
    } catch {
      return 'prompt';
    }
  }

  function coordinates() {
    return new Promise((resolve, reject) => {
      if (!window.isSecureContext || !navigator.geolocation) {
        reject(new Error('Device location needs HTTPS or localhost. Enter your city below.'));
        return;
      }
      const unavailable = () => reject(new Error('Device location timed out. Try again or enter your city.'));
      const timer = setTimeout(unavailable, 8500);
      navigator.geolocation.getCurrentPosition(position => {
        clearTimeout(timer);
        resolve(position.coords);
      }, error => {
        clearTimeout(timer);
        if (error.code === 1) {
          reject(new Error('Location permission is blocked. Allow it in your browser or enter your city.'));
        } else if (error.code === 3) {
          unavailable();
        } else {
          reject(new Error('The device could not find your location. Try again or enter your city.'));
        }
      }, {enableHighAccuracy: true, timeout: 8000, maximumAge: 30000});
    });
  }

  async function lookup(coords) {
    const params = new URLSearchParams({
      latitude: coords.latitude,
      longitude: coords.longitude,
      localityLanguage: 'en'
    });
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);
    try {
      const response = await fetch(endpoint + '?' + params, {
        signal: controller.signal, referrerPolicy: 'no-referrer'
      });
      if (!response.ok) throw new Error('Location service unavailable');
      return await response.json();
    } catch {
      throw new Error('Could not look up your city. Try again or enter it below.');
    } finally {
      clearTimeout(timer);
    }
  }

  function create(profile, onStatus) {
    const preferenceKey = 'sound-location-manual-' + profile.id;
    let manual = false;
    try { manual = localStorage.getItem(preferenceKey) === 'true'; } catch {}
    let current = {...profile, source: manual ? 'manual' : 'saved'};
    let pending = null;
    let lastChecked = 0;

    async function save(location, source) {
      const response = await Sound.request('/auth/location', {
        method: 'PUT', body: location, timeout: 8000
      });
      const account = Sound.auth();
      if (account?.user?.id === profile.id) {
        Sound.save({...account, user: {...account.user, ...response.data}});
      }
      manual = source === 'manual';
      try {
        if (manual) localStorage.setItem(preferenceKey, 'true');
        else localStorage.removeItem(preferenceKey);
      } catch {}
      current = {...response.data, source};
      onStatus(current);
      return current;
    }

    async function useDevice() {
      if (pending) return pending;
      lastChecked = Date.now();
      pending = (async () => {
        const coords = await coordinates();
        const detected = fromGeocode(await lookup(coords), coords.accuracy <= 10000);
        if (!detected.city && (current.city || current.state || current.area)) {
          throw new Error('Only a country could be detected. Your saved location is still active.');
        }
        const source = detected.city ? 'device' : 'approximate';
        if (!manual && Object.keys(detected).every(key => detected[key] === current[key])) {
          current = {...current, source};
          onStatus(current);
          return current;
        }
        return save(detected, source);
      })().finally(() => { pending = null; });
      return pending;
    }

    async function refresh() {
      if (manual || pending || Date.now() - lastChecked < refreshInterval) return;
      if (await permission() !== 'granted' || manual || pending) return;
      try {
        await useDevice();
      } catch {
        // Keep the last successfully saved location if device detection is unavailable.
      }
    }

    async function setManual(fields) {
      const country = clean(fields.country);
      if (!country) throw new Error('Enter a country.');
      if (pending) await pending.catch(() => {});
      pending = save({
        country,
        city: clean(fields.city) || null,
        state: clean(fields.state) || null,
        area: clean(fields.area) || null
      }, 'manual').finally(() => { pending = null; });
      return pending;
    }

    onStatus(current);
    return {refresh, setManual, useDevice, current: () => current};
  }

  return {create, cityName};
})();
