(() => {
  'use strict';
  const root = document.getElementById('arena');
  if (!root) return;
  const $ = id => document.getElementById(id);
  const views = ['lobby','countdown','playing','finished','closed'];
  let state = null, offset = 0, currentIndex = null, busy = false, polling = false, generation = 0, stopped = false, reviewDone = false;
  const input = $('answer-input');
  const controls = [...$('answer-form').querySelectorAll('button'), input];
  function text(id, value) { $(id).textContent = value; }
  function show(id, yes) { $(id).hidden = !yes; }
  function connection(message) { text('connection', message); show('connection', !!message); }
  function timerLabel(seconds) { return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0'); }
  function renderTimer() {
    if (!state) return;
    const t = Date.now()+offset;
    if (state.status==='countdown') text('countdown-number', Math.max(0,Math.ceil((state.starts_at-t)/1000)) || '!');
    if (state.status==='playing') {
      const ms = Math.max(0,state.ends_at-t);
      text('timer', timerLabel(Math.ceil(ms/1000)));
      $('timebar').style.width = Math.min(100,ms/(state.duration*10))+'%';
    }
  }
  function setBusy(value) {
    busy = value;
    controls.forEach(el => {el.disabled = value;});
    $('start').disabled = value || !state || state.player!==0 || !state.players[1].name;
    $('leave').disabled = value;
  }
  function render(s) {
    state = s; offset = s.server_now-Date.now();
    const me = s.players[s.player], rival = s.players[1-s.player];
    for (const [prefix,p] of [['my',me],['rival',rival]]) {
      text(prefix+'-name',p.name || 'Ожидание…');
      text(prefix+'-score',p.score);
      text(prefix+'-count',p.answered+' / '+s.total+' решено');
      $(prefix+'-progress').style.width=(p.answered/s.total*100)+'%';
    }
    const labels={lobby:'Лобби',countdown:'Старт',playing:'Игра',finished:'Итоги',closed:'Закрыта'};
    text('phase-label',labels[s.status] || '');
    views.forEach(v=>show(v,v===s.status));
    show('leave',!['finished','closed'].includes(s.status));
    if(s.status==='lobby') {
      text('lobby-title',rival.name ? 'Соперник готов' : 'Пригласи соперника');
      text('lobby-description',rival.name ? 'Оба игрока получат одни и те же задания.' : 'Передай другу код комнаты. Можно играть с телефона или компьютера.');
      text('lobby-status',s.players[1].name ? (s.player===0 ? 'Можно начинать матч.' : 'Ожидаем запуска от создателя комнаты…') : 'Ожидаем второго игрока…');
      show('start',s.player===0);
    }
    if(s.status==='playing') {
      const q = s.question;
      show('question-card',!!q); show('waiting',!q);
      text('question-number', q ? 'Задание '+(q.index+1)+' из '+s.total : 'Все задания пройдены');
      if(q && currentIndex!==q.index) {
        currentIndex=q.index;
        text('question-topic',q.topic);text('question-text',q.text);
        input.value='';show('answer-error',false);
      }
    }
    if(s.status==='finished' && !reviewDone) {
      reviewDone=true;
      text('result-title',s.winner===null?'Ничья!':s.winner===s.player?'Ты победил!':'Победил соперник');
      text('result-symbol',s.winner===null?'=':s.winner===s.player?'★':'↗');
      const detail=s.surrendered!==null?'Один из игроков завершил матч досрочно.':
        me.score===rival.score && s.winner!==null?'При равном счёте победил игрок с меньшей суммой времени верных ответов.':'Матч завершён.';
      text('result-caption','Счёт '+me.score+' : '+rival.score+'. '+detail);
      text('result-xp','Получено опыта: +'+(s.reward_xp||0)+' XP');
      const review=$('review');
      s.review.forEach((q,i)=>{
        const card=document.createElement('article');card.className='duel-card duel-review-item';
        const badge=document.createElement('span');badge.className='duel-review-status'+(q.correct?' good':'');badge.textContent=q.correct?'Верно':q.answer?'Неверно':'Без ответа';
        const title=document.createElement('h3');title.textContent=(i+1)+'. '+q.question;
        const values=document.createElement('p');values.textContent='Твой ответ: '+(q.answer||'—')+' · Правильный ответ: '+q.expected;
        const explanation=document.createElement('p');explanation.className='duel-review-solution';explanation.textContent=q.explanation;
        card.append(badge,title,values,explanation);review.append(card);
      });
    }
    renderTimer();
    setBusy(busy);
  }
  async function get(url, form=null) {
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),8000);
    try {
      const response=await fetch(url,{method:form?'POST':'GET',body:form||undefined,credentials:'same-origin',cache:'no-store',signal:controller.signal});
      if(!response.headers.get('content-type')?.includes('application/json')) {
        if(response.status===404) {stopped=true;throw new Error('Комната больше недоступна. Вернись к списку дуэлей.');}
        throw new Error('Сервер не ответил. Обнови страницу или попробуй снова.');
      }
      const payload=await response.json();
      if(!response.ok) throw new Error(payload.error||'Не удалось выполнить действие.');
      return payload;
    }finally{clearTimeout(timeout);}
  }
  async function poll() {
    if(stopped || busy || polling || (state && ['closed','finished'].includes(state.status))) return;
    polling=true; const version=generation;
    try {
      const payload=await get(root.dataset.state);
      if(version===generation && !busy){render(payload); connection('');}
    } catch(e) {if(version===generation) connection(e.message||'Связь потеряна. Переподключаемся…');}
    finally{polling=false;}
  }
  async function action(kind, fields={}, errorId=null) {
    if(busy || stopped) return;
    generation++;setBusy(true);
    if(errorId) show(errorId,false);
    const form=new URLSearchParams({csrf:root.dataset.csrf,...fields});
    try {
      const payload=await get(root.dataset[kind],form);
      if(kind==='leave') {stopped=true;window.location.assign(root.dataset.home);return;}
      render(payload);connection('');
    } catch(e) {
      if(errorId){text(errorId,e.message);show(errorId,true);}
      else connection(e.message);
    } finally {setBusy(false);}
  }
  $('start').addEventListener('click',()=>action('start'));
  $('answer-form').addEventListener('submit',e=>{e.preventDefault();if(state?.question)action('answer',{index:String(state.question.index),answer:input.value},'answer-error');});
  $('skip').addEventListener('click',()=>{if(state?.question)action('answer',{index:String(state.question.index),skip:'1'},'answer-error');});
  $('leave').addEventListener('click',()=>{
    const active=state && ['countdown','playing'].includes(state.status);
    if(window.confirm(active?'Выйти? Это будет считаться поражением.':'Покинуть комнату?'))action('leave');
  });
  $('copy-invite').addEventListener('click',async()=>{
    const el=$('invite-link');
    try{await navigator.clipboard.writeText(el.value); text('copy-invite','Ссылка скопирована ✓');}
    catch(e){el.select();text('copy-invite','Выделено — скопируй ссылку');}
  });
  // Build invite link from the current origin; reverse proxies may report their internal scheme.
  const link=new URL($('invite-link').value,window.location.href);
  $('invite-link').value=new URL(link.pathname+link.search,window.location.origin).href;
  poll(); window.setInterval(poll,1300);window.setInterval(renderTimer,200);
})();
