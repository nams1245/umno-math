(() => {
  'use strict';
  const root=document.getElementById('solo-game');
  if(!root) return;
  const timer=document.getElementById('solo-timer');
  const bar=document.getElementById('solo-timebar');
  const form=document.getElementById('solo-answer-form');
  const leave=document.getElementById('solo-leave');
  // Server supplies remaining time; performance.now is monotonic on the client.
  const remaining=Number(root.dataset.remaining);
  const started=performance.now();
  const total=Number(root.dataset.duration)*1000;
  let expired=false,submitting=false;
  leave.addEventListener('submit',event=>{
    if(!window.confirm('Завершить игру досрочно? Опыт за незавершённое испытание не начислится.')) event.preventDefault();
  });
  form.addEventListener('submit',event=>{
    if(expired||submitting){event.preventDefault();return;}
    submitting=true;
  });
  function tick(){
    const ms=Math.max(0,remaining-(performance.now()-started));
    const s=Math.ceil(ms/1000);
    timer.textContent=Math.floor(s/60)+':'+String(s%60).padStart(2,'0');
    bar.style.width=Math.max(0,Math.min(100,ms/total*100))+'%';
    if(ms===0 && !expired && !submitting){
      expired=true;
      form.querySelectorAll('button,input').forEach(el=>{el.disabled=true;});
      // Refresh to receive the authoritative server result; server also checks
      // the deadline on every submission, so changing a device clock cannot cheat.
      window.location.replace(root.dataset.url);
    }
  }
  tick();
  window.setInterval(tick,200);
})();
