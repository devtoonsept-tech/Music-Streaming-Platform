'use strict';
const form=document.querySelector('#auth-form'); let email='';
const existing = Sound.auth();
if (existing?.user?.role && existing.session?.access_token) location.replace(Sound.home(existing.user.role));
function showVerification() {
  form.hidden = true;
  document.querySelector('#verify-panel').hidden = false;
  document.querySelector('#otp-form input').focus();
}
function finish(response) {
  if (response.data?.session?.access_token) {
    Sound.save(response.data);
    location.replace(Sound.home(response.data.user.role));
  } else if (response.verification_required) {
    showVerification();
  } else {
    throw new Error(response.message || 'No session received.');
  }
}
form.addEventListener('submit', event => {
  event.preventDefault();
  Sound.busy(form.querySelector('button[type=submit]'), async () => {
    const body = Object.fromEntries(new FormData(form));
    email = body.email;
    try {
      finish(await Sound.request('/auth/' + form.dataset.mode, {method:'POST', body, anonymous:true}));
    } catch (error) {
      if (error.code === 'EMAIL_NOT_VERIFIED') showVerification();
      else throw error;
    }
  });
});
const otp=document.querySelector('#otp-form');otp.addEventListener('submit',e=>{e.preventDefault();Sound.busy(otp.querySelector('button'),async()=>finish(await Sound.request('/auth/verify-email',{method:'POST',anonymous:true,body:{email,token:otp.elements.token.value}})));});
document.querySelector('#resend').onclick=e=>Sound.busy(e.currentTarget,async()=>{const r=await Sound.request('/auth/resend-verification',{method:'POST',anonymous:true,body:{email}});Sound.toast(r.message);});
form.querySelector('button[type=submit]').disabled = false;
otp.querySelector('button[type=submit]').disabled = false;
