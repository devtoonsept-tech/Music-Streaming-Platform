'use strict';

(async () => {
  const account = await Sound.guard('user');
  if (!account) return;
  Sound.setupShell(account);

  const $ = selector => document.querySelector(selector);
  const audio = $('#audio');
  const grid = $('#track-grid');
  const songsPerAd = SOUND_CONFIG.SONGS_PER_AD;
  const sessionKey = 'sound-player-v1-' + account.user.id;
  const session = {id: null, count: 0, pending: false, claim: null};
  try {
    const saved = JSON.parse(sessionStorage.getItem(sessionKey));
    if (saved?.id) Object.assign(session, saved);
  } catch {}
  audio.volume = Number($('#volume').value);

  let tracks = [];
  let page = 1;
  let search = '';
  let trackRequest = 0;
  let historyRequest = 0;
  let mode = 'idle';
  let current = null;
  let queued = null;
  let playback = null;
  let ad = null;
  let mediaVersion = 0;
  let transition = null;
  let confirming = null;
  let coinBalance = null;

  function persist() {
    try { sessionStorage.setItem(sessionKey, JSON.stringify(session)); } catch {}
    const listened = session.count % songsPerAd;
    $('#ad-count').textContent = session.pending ? 'Ad due' : listened + '/' + songsPerAd + ' tracks';
    $('#playback-counter').textContent = session.pending
      ? 'Sponsored break before the next track'
      : listened + ' of ' + songsPerAd + ' tracks listened';
    $('#retry-reward').hidden = !session.claim || Boolean(confirming);
  }

  function note(message) {
    $('#playback-note').textContent = message;
  }

  function setControls() {
    const inAd = mode === 'ad' || mode === 'ad-confirm';
    const busy = Boolean(transition);
    document.body.classList.toggle('ad-mode', inAd);
    $('#ad-banner').hidden = !inAd;
    $('#seek').disabled = inAd || busy || mode !== 'song' || !Number.isFinite(audio.duration);
    $('#prev-track').disabled = inAd || busy || !tracks.length;
    $('#next-track').disabled = inAd || busy || !tracks.length;
    $('#play-first').disabled = inAd || busy || !tracks.length;
    for (const card of grid.querySelectorAll('.track-card')) card.disabled = inAd || busy;
    const toggle = $('#play-toggle');
    toggle.disabled = busy || (mode === 'idle' && !queued && !tracks.length);
    toggle.textContent = audio.paused ? '▶' : '❚❚';
    toggle.setAttribute('aria-label', audio.paused ? 'Play' : 'Pause');
  }

  function run(work) {
    if (transition) return transition;
    transition = Promise.resolve().then(work).catch(error => {
      Sound.toast(error.message, true);
    }).finally(() => {
      transition = null;
      setControls();
    });
    setControls();
    return transition;
  }

  function loadAudio(url, title, artist, cover) {
    mediaVersion++;
    audio.src = url;
    $('#now-title').textContent = title;
    $('#now-artist').textContent = artist;
    $('#now-cover').replaceChildren(...Sound.cover(cover).childNodes);
    $('#elapsed').textContent = '0:00';
    $('#seek').value = 0;
    $('#total-time').textContent = '0:00';
  }

  async function playAudio() {
    try {
      await audio.play();
    } catch (error) {
      if (error.name === 'NotAllowedError') Sound.toast('Press Play to start audio.');
    }
  }

  function renderTracks(total) {
    grid.replaceChildren();
    if (!tracks.length) {
      const empty = Sound.el('div', 'empty');
      empty.append(
        Sound.el('strong', '', search ? 'No matching tracks' : 'No tracks yet'),
        Sound.el('p', '', search ? 'Try a different title or artist.' : 'Upload a track to start listening.')
      );
      if (!search) {
        const link = Sound.el('a', 'btn secondary small empty-action', 'Upload music');
        link.href = 'upload.html';
        empty.append(link);
      }
      grid.append(empty);
    }
    for (const song of tracks) {
      const card = Sound.el('button', 'track-card');
      card.type = 'button';
      card.setAttribute('aria-label', 'Play ' + song.title);
      card.append(Sound.cover(song.cover_url), Sound.el('span', 'playbadge', '▶'),
        Sound.el('strong', '', song.title), Sound.el('small', '', song.artist));
      card.onclick = () => choose(song);
      grid.append(card);
    }
    $('#page-label').textContent = search
      ? tracks.length + (tracks.length === 1 ? ' result' : ' results')
      : 'Page ' + page + ' of ' + Math.max(1, Math.ceil(total / 20));
    $('#prev-page').disabled = Boolean(search) || page <= 1;
    $('#next-page').disabled = Boolean(search) || page * 20 >= total;
    setControls();
  }

  async function loadTracks() {
    const requestId = ++trackRequest;
    const path = search
      ? '/music/search?q=' + encodeURIComponent(search)
      : '/music/songs?page=' + page + '&limit=20';
    $('#prev-page').disabled = $('#next-page').disabled = true;
    try {
      const response = await Sound.request(path);
      if (requestId !== trackRequest) return;
      tracks = response.data || [];
      const total = response.pagination?.total ?? tracks.length;
      if (!search && page > 1 && (page - 1) * 20 >= total) {
        page = Math.max(1, Math.ceil(total / 20));
        return loadTracks();
      }
      renderTracks(total);
    } catch (error) {
      if (requestId !== trackRequest) return;
      tracks = [];
      $('#page-label').textContent = '';
      const empty = Sound.el('div', 'empty', 'Could not load tracks. ' + error.message);
      const retry = Sound.el('button', 'btn secondary small empty-action', 'Reload tracks');
      retry.type = 'button';
      retry.onclick = loadTracks;
      empty.append(document.createElement('br'), retry);
      grid.replaceChildren(empty);
      setControls();
    }
  }

  function historyMessage(message) {
    const body = $('#history-body');
    body.replaceChildren();
    const cell = body.insertRow().insertCell();
    cell.colSpan = 3;
    cell.className = 'muted';
    cell.textContent = message;
  }

  async function loadHistory() {
    const requestId = ++historyRequest;
    try {
      const response = await Sound.request('/music/history');
      if (requestId !== historyRequest) return;
      if (!response.data?.length) {
        historyMessage('No listening activity yet.');
        return;
      }
      const body = $('#history-body');
      body.replaceChildren();
      for (const item of response.data.slice(0, 8)) {
        const row = body.insertRow();
        const song = item.songs || {};
        const track = Sound.el('div', 'track-row');
        const metadata = Sound.el('div');
        metadata.append(Sound.el('strong', '', song.title || 'Track'), Sound.el('small', '', song.artist || ''));
        track.append(Sound.cover(song.cover_url), metadata);
        row.insertCell().append(track);
        row.insertCell().textContent = new Date(item.played_at).toLocaleString();
        row.insertCell().append(Sound.el('span', 'status active', 'Listened'));
      }
    } catch (error) {
      if (requestId === historyRequest) historyMessage('Could not load listening history. Choose Refresh to retry.');
    }
  }

  function nextSong(step = 1) {
    if (!tracks.length) return null;
    const index = tracks.findIndex(song => song.id === current?.id);
    return tracks[index < 0 ? 0 : (index + step + tracks.length) % tracks.length];
  }

  async function startQueuedSong() {
    mode = 'idle';
    if (!queued) return;
    const response = await Sound.request('/music/play/' + queued.id, {
      method: 'POST', body: {session_id: session.id}, timeout: 12000
    });
    const data = response.data;
    current = data.song || queued;
    queued = null;
    playback = {id: data.history_id, listened: false, marking: null, attempted: false};
    session.id = data.session_id;
    persist();
    mode = 'song';
    loadAudio(data.audio_url, current.title, current.artist, current.cover_url);
    await playAudio();
  }

  function heardSeconds() {
    let seconds = 0;
    const ranges = audio.played;
    for (let i = 0; i < ranges.length; i++) seconds += ranges.end(i) - ranges.start(i);
    return seconds;
  }

  function markListened() {
    if (mode !== 'song' || !playback || playback.listened) return;
    const track = playback;
    if (track.marking) return track.marking;
    const seconds = Math.floor(heardSeconds());
    if (seconds < 1) return;
    track.attempted = true;
    track.marking = Sound.request('/music/complete/' + track.id, {
      method: 'POST', body: {played_seconds: seconds}, timeout: 6000
    }).then(response => {
      const count = response.data?.completed_songs;
      if (!Number.isInteger(count)) throw new Error('The server did not confirm the listening count.');
      track.listened = true;
      if (count > session.count && response.data.advertisement_required) session.pending = true;
      session.count = Math.max(count, session.count);
      persist();
      loadHistory();
    }).catch(() => {
      note('Could not save this track to your listening history.');
    }).finally(() => { track.marking = null; });
    return track.marking;
  }

  function showBalance(balance) {
    if (!Number.isInteger(balance) || balance < 0) return;
    coinBalance = Math.max(coinBalance ?? 0, balance);
    $('#listener-coins').textContent = coinBalance + (coinBalance === 1 ? ' coin' : ' coins');
  }

  async function loadBalance() {
    try {
      const response = await Sound.request('/ads/rewards', {timeout: 8000});
      showBalance(response.data.coin_balance);
    } catch {
      if (coinBalance === null) $('#listener-coins').textContent = 'Coins unavailable';
    }
  }

  async function releaseAd(impressionId) {
    try {
      await Sound.request('/ads/cancel/' + impressionId, {method: 'POST', timeout: 4500});
    } catch {
      // The database expires any reservation that could not be released here.
    }
  }

  function confirmReward() {
    if (confirming) return confirming;
    if (!session.claim) return;
    const claim = session.claim;
    confirming = (async () => {
      try {
        const response = await Sound.request('/ads/complete/' + claim.id, {
          method: 'POST', body: {played_seconds: claim.seconds}, timeout: 9000
        });
        if (response.data?.coins_earned !== 1 || !Number.isInteger(response.data.coin_balance)) {
          throw new Error('Coin credit could not be confirmed.');
        }
        showBalance(response.data.coin_balance);
        session.claim = null;
        note('');
        Sound.toast('+1 coin earned');
      } catch (error) {
        if ([400, 403, 404, 409, 410, 422].includes(error.status)) {
          session.claim = null;
          note(error.message);
          await releaseAd(claim.id);
        } else {
          note('Your coin credit is pending. Retry to update your balance.');
        }
      }
    })().finally(() => {
      confirming = null;
      persist();
    });
    persist();
    return confirming;
  }

  async function continueMusic() {
    if (!queued || !session.pending) {
      await startQueuedSong();
      return;
    }
    note('Finding a sponsored ad…');
    try {
      await confirmReward();
      if (session.claim) {
        note('Your coin credit is pending. Retry to update your balance.');
      } else {
        const response = await Sound.request('/ads/next', {
          method: 'POST', body: {session_id: session.id}, timeout: 8000
        });
        ad = response.data;
        if (ad) {
          mode = 'ad';
          $('#ad-banner').textContent = 'Sponsored audio · Finish to earn 1 coin';
          loadAudio(ad.audio_url, ad.title, 'Sponsored audio');
          note('');
          await playAudio();
          return;
        }
        note('No sponsored ad is available for this break.');
      }
    } catch {
      note('Sponsored audio is unavailable. Keep listening.');
    }
    session.pending = false;
    persist();
    await startQueuedSong();
  }

  async function finishAd() {
    mode = 'ad-confirm';
    $('#ad-banner').textContent = 'Confirming your coin…';
    session.claim = {id: ad.impression_id, seconds: Math.round(heardSeconds())};
    session.pending = false;
    ad = null;
    persist();
    await confirmReward();
    await startQueuedSong();
  }

  function choose(song) {
    if (!song || mode === 'ad' || mode === 'ad-confirm') return;
    return run(async () => {
      audio.pause();
      await markListened();
      queued = song;
      if (!session.claim) note('');
      await continueMusic();
    });
  }

  async function handleMediaEvent(event) {
    const version = mediaVersion;
    await transition;
    if (version !== mediaVersion || transition) return;
    if (event.type === 'ended' && mode === 'song') {
      run(async () => {
        await markListened();
        queued = nextSong();
        await continueMusic();
      });
    } else if (event.type === 'ended' && mode === 'ad') {
      run(finishAd);
    } else if (event.type === 'error' && mode === 'ad') {
      run(async () => {
        const failedAd = ad;
        ad = null;
        session.pending = false;
        persist();
        note('Sponsored audio could not play. Music will resume.');
        await releaseAd(failedAd.impression_id);
        await startQueuedSong();
      });
    } else if (event.type === 'error' && mode === 'song') {
      mode = 'idle';
      note('This track could not play. Choose another track.');
      setControls();
    }
  }

  audio.addEventListener('ended', handleMediaEvent);
  audio.addEventListener('error', handleMediaEvent);
  audio.addEventListener('timeupdate', () => {
    if (mode === 'song' && !playback?.attempted) markListened();
    $('#elapsed').textContent = Sound.duration(audio.currentTime);
    if (Number.isFinite(audio.duration) && audio.duration > 0) {
      $('#seek').value = audio.currentTime / audio.duration * 100;
      $('#total-time').textContent = Sound.duration(audio.duration);
    }
  });
  for (const event of ['play', 'pause', 'loadedmetadata', 'durationchange']) {
    audio.addEventListener(event, setControls);
  }

  $('#seek').oninput = event => {
    if (!transition && mode === 'song' && Number.isFinite(audio.duration)) {
      audio.currentTime = Number(event.target.value) / 100 * audio.duration;
    }
  };
  $('#volume').oninput = event => { audio.volume = Number(event.target.value); };
  $('#play-toggle').onclick = () => {
    if (mode === 'idle') choose(queued || tracks[0]);
    else if (audio.paused) playAudio();
    else audio.pause();
  };
  $('#next-track').onclick = () => choose(nextSong());
  $('#prev-track').onclick = () => choose(nextSong(-1));
  $('#play-first').onclick = () => choose(tracks[0]);
  $('#search-form').onsubmit = event => {
    event.preventDefault();
    search = $('#search').value.trim();
    page = 1;
    loadTracks();
  };
  $('#prev-page').onclick = () => { page = Math.max(1, page - 1); loadTracks(); };
  $('#next-page').onclick = () => { page++; loadTracks(); };
  $('#history-refresh').onclick = event => Sound.busy(event.currentTarget, loadHistory);
  $('#retry-reward').onclick = confirmReward;

  const locationDialog = $('#location-dialog');
  const locationForm = $('#location-form');
  const deviceButton = $('#detect-location');
  const locationSave = locationForm.querySelector('button[type=submit]');
  const locationStatus = $('#location-dialog-status');
  const locationManager = SoundLocation.create(account.user, value => {
    const label = [value.city, value.country].filter(Boolean).join(', ');
    document.querySelectorAll('[data-location]').forEach(element => {
      element.textContent = label || 'Set location';
    });
    const status = $('#location-status');
    if (!label) status.textContent = 'Set your location to help find relevant ads.';
    else if (!value.city && !value.state && !value.area) status.textContent = 'Country-wide ad targeting in ' + value.country + '.';
    else if (value.source === 'device') status.textContent = 'Device location is active for local ads.';
    else status.textContent = 'Your saved location is active for local ads.';
  });
  function openLocation() {
    const saved = locationManager.current();
    for (const name of ['country', 'city', 'state', 'area']) {
      locationForm.elements[name].value = saved[name] || '';
    }
    locationForm.querySelector('details').open = false;
    locationStatus.classList.remove('error-text');
    locationStatus.textContent = '';
    locationDialog.showModal();
  }
  async function changeLocation(work, pendingMessage) {
    deviceButton.disabled = locationSave.disabled = true;
    locationStatus.classList.remove('error-text');
    locationStatus.textContent = pendingMessage;
    try {
      const value = await work();
      locationDialog.close();
      Sound.toast('Location saved · ' + [value.city, value.country].filter(Boolean).join(', '));
    } catch (error) {
      locationStatus.classList.add('error-text');
      locationStatus.textContent = error.message;
    } finally {
      deviceButton.disabled = locationSave.disabled = false;
    }
  }

  $('#location-open').onclick = $('#location-sidebar').onclick = openLocation;
  $('#location-close').onclick = () => locationDialog.close();
  deviceButton.onclick = () => changeLocation(() => locationManager.useDevice(), 'Finding your device location…');
  for (const name of ['country', 'city']) {
    locationForm.elements[name].oninput = () => {
      if (!locationForm.querySelector('details').open) {
        locationForm.elements.state.value = locationForm.elements.area.value = '';
      }
    };
  }
  locationForm.onsubmit = event => {
    event.preventDefault();
    if (locationSave.disabled) return;
    const fields = Object.fromEntries(new FormData(locationForm));
    changeLocation(() => locationManager.setManual(fields), 'Saving location…');
  };
  window.addEventListener('online', confirmReward);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      locationManager.refresh();
      loadBalance();
    }
  });

  persist();
  setControls();
  await Promise.all([loadTracks(), loadHistory(), loadBalance(), locationManager.refresh(), confirmReward()]);
})().catch(error => Sound.toast(error.message, true));
