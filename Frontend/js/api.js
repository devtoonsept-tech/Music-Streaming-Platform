'use strict';
const Sound = (() => {
  const KEY = 'project-sound-auth-v1';
  let refreshing;
  function auth(){ try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch { return null; } }
  function save(data){ localStorage.setItem(KEY, JSON.stringify(data)); return data; }
  function clear(){ localStorage.removeItem(KEY); }
  function home(role){ return role === 'advertiser' ? 'advertiser.html' : 'index.html'; }
  async function refresh(){
    if(!refreshing) refreshing = (async()=>{
      const old=auth(); if(!old?.session?.refresh_token) throw new Error('Please sign in again.');
      const r=await request('/auth/refresh',{method:'POST',body:{refresh_token:old.session.refresh_token},anonymous:true,timeout:8000});
      return save(r.data);
    })().finally(()=>{refreshing=null});
    return refreshing;
  }
  async function request(path, {method='GET', body, anonymous=false, retry=true, timeout=0}={}){
    const headers={Accept:'application/json'};
    if(!anonymous && auth()?.session?.access_token) headers.Authorization='Bearer '+auth().session.access_token;
    const isJson = body !== undefined && !(body instanceof FormData);
    if (isJson) headers['Content-Type']='application/json';
    const controller = timeout ? new AbortController() : null;
    const timer = controller && setTimeout(() => controller.abort(), timeout);
    let res, data;
    try {
      res = await fetch(SOUND_CONFIG.API_URL + path, {
        method, headers, body: isJson ? JSON.stringify(body) : body, signal: controller?.signal
      });
      data = await res.json();
    } catch {
      if (controller?.signal.aborted) throw new Error('The request timed out. Please try again.');
      if (!res) throw new Error('Cannot reach the Sound server. Check your connection and try again.');
    } finally {
      clearTimeout(timer);
    }
    if (res.status === 401 && !anonymous) {
      if (retry && auth()?.session?.refresh_token) {
        try {
          await refresh();
          return request(path, {method, body, anonymous, retry:false, timeout});
        } catch (error) {
          if (!error.status || error.status === 429 || error.status >= 500) throw error;
        }
      }
      clear();
      location.replace('login.html');
      throw new Error('Session expired. Please sign in again.');
    }
    if (!data || !res.ok || data.success === false) {
      const error = new Error(data?.message || `Request failed (${res.status}).`);
      error.status = res.status;
      error.code = data?.error;
      throw error;
    }
    return data;
  }
  async function guard(role){
    const a=auth(); if(!a?.user?.role||!a.session?.access_token){clear();location.replace('login.html');return null;}
    if(role && a.user.role!==role){location.replace(home(a.user.role));return null;}
    try {const r=await request('/auth/profile');const updated={...auth(),...r.data};save(updated); if(role && updated.user.role!==role){location.replace(home(updated.user.role));return null;} return updated;}
    catch(e){toast(e.message,true); return null;}
  }
  function toast(msg,error=false){const el=document.createElement('div');el.className='toast'+(error?' error':'');el.textContent=msg;document.querySelector('#toasts')?.append(el);setTimeout(()=>el.remove(),5000);}
  function busy(button,work){ if(button.disabled)return;const original=button.textContent;button.disabled=true;button.textContent='Please wait…';return Promise.resolve().then(work).catch(e=>toast(e.message,true)).finally(()=>{button.disabled=false;button.textContent=original;}); }
  function el(tag,cls,text){const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;}
  function duration(s){s=Math.max(0,Math.floor(Number(s)||0));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0');}
  function cover(url){const box=el('div','cover');box.textContent='♫';if(url){const im=document.createElement('img');im.src=url;im.alt='';im.loading='lazy';im.onerror=()=>im.remove();box.append(im);}return box;}
  function setupShell(a){document.querySelectorAll('[data-name]').forEach(x=>x.textContent=a.user.full_name||a.user.email||'Member');document.querySelectorAll('[data-avatar]').forEach(x=>x.textContent=(a.user.full_name||a.user.email||'S').slice(0,1).toUpperCase());document.querySelectorAll('[data-logout]').forEach(x=>x.onclick=()=>busy(x,async()=>{try{await request('/auth/logout',{method:'POST'});}catch{}finally{clear();location.replace('login.html');}}));}
  async function audioDuration(file){return new Promise((resolve,reject)=>{const audio=new Audio();const url=URL.createObjectURL(file);let timer;function done(err,n){clearTimeout(timer);audio.removeAttribute('src');audio.load();URL.revokeObjectURL(url);err?reject(err):resolve(n);}audio.preload='metadata';audio.onloadedmetadata=()=>Number.isFinite(audio.duration)&&audio.duration>0?done(null,Math.max(1,Math.round(audio.duration))):done(new Error('Invalid audio duration.'));audio.onerror=()=>done(new Error('Cannot read this audio file. Try MP3 or WAV.'));timer=setTimeout(()=>done(new Error('Audio metadata timed out.')),12000);audio.src=url;});}
  return {auth,save,clear,home,request,guard,toast,busy,el,duration,cover,setupShell,audioDuration};
})();
