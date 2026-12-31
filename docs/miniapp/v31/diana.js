/* ===== Агент · DianaLovis — голосовой чат: пишешь вопрос — получаешь ответ голосом (локальный тест v31) ===== */
(function(){
  "use strict";
  var LS_KEY = 'agamma.diana.v1';
  var LS_MODEL = 'agamma.diana.model';
  var MODEL_KEY = 'dianalovis';
  var VOICE = 'Kore';
  var API_BASE = '';
  var USE_HTTP = false;
  try {
    var qp = new URLSearchParams(location.search).get('diana_api');
    if (qp !== null) { USE_HTTP = true; API_BASE = String(qp).replace(/\/+$/, ''); }
    else if (/^(127\.0\.0\.1|localhost|\[::1\])$/.test(location.hostname)) USE_HTTP = true;
  } catch (e) {}
  var CTX_TURNS = 8;
  var MAX_STORE = 24;
  var DEFAULT_STATUS = 'голосовой ассистент · A-Gamma2';
  var ICON_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4l14 8-14 8z"/></svg>';
  var ICON_PAUSE = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="4" width="5" height="16" rx="1.2"/><rect x="14" y="4" width="5" height="16" rx="1.2"/></svg>';
  var WAVE_BARS = '<i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i>';
  var LOVIS_FACTS = [
    'DianaLovis — новая голосовая модель проекта A-Gamma: пишешь вопрос — она отвечает голосом.',
    'Название пишется слитно латиницей: DianaLovis, а язык, на котором она говорит, называется Diana Lovis.',
    'DianaLovis не заменяет обычные ответы бота: это отдельный агент для разговоров голосом.',
    'Модель отвечает коротко — одним-двумя предложениями, чтобы ответ было приятно слушать.',
    'DianaLovis помнит последние сообщения диалога и продолжает разговор с места, где вы остановились.',
    'Голос у DianaLovis женский, тёплый и живой: Kore из Gemini TTS.',
    'DianaLovis запускается один раз — как язык Lerwaxik: скачивается под музыку и после загрузки появляется вкладка «Агент».',
    'Агент не читает архив и чужие переписки — он отвечает только на то, что вы ему пишете.',
    'DianaLovis живет в проекте Matvey: создатель — Матвей (Zyza), разработка — Laki Good.',
    'Если нет возможности ответить голосом, DianaLovis всё равно покажет ответ текстом в чате.'
  ];
  var LOVIS_FACT = LOVIS_FACTS.join('\n\n');

  var $ = function(s, r){ return (r || document).querySelector(s); };
  var st = { msgs: [], muted: false, busy: false };
  var el = {};
  var audio = null, silentUrl = '', activeRow = null, rows = [];

  function api(path){ return API_BASE + path; }
  function fmtDur(d){ var s = Math.max(0, Math.round(d || 0)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
  function setStatus(s){ if (el.status) el.status.textContent = s || DEFAULT_STATUS; }
  function scrollLog(){ try { el.log.scrollTop = el.log.scrollHeight; } catch (e) {} }

  function wavDuration(buf){
    try {
      var dv = new DataView(buf);
      var ch = dv.getUint16(22, true), rate = dv.getUint32(24, true), byteRate = dv.getUint32(28, true);
      var len = buf.byteLength - 44;
      if (!byteRate) byteRate = rate * ch * 2;
      if (byteRate > 0 && len > 0) return len / byteRate;
    } catch (e) {}
    return 0;
  }

  function makeSilentWavUrl(){
    try {
      var n = 800;
      var buf = new ArrayBuffer(44 + n * 2);
      var v = new DataView(buf);
      function w(o, s){ for (var i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); }
      w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
      v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
      v.setUint32(24, 8000, true); v.setUint32(28, 16000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
      w(36, 'data'); v.setUint32(40, n * 2, true);
      return URL.createObjectURL(new Blob([buf], {type: 'audio/wav'}));
    } catch (e) { return ''; }
  }

  /* разблокировка звука в жесте пользователя (iOS/WebView не даёт играть после await) */
  function unlockAudio(){
    if (!audio) return;
    if (audio.dataset && audio.dataset.unlocked === '1') return;
    if (!silentUrl) silentUrl = makeSilentWavUrl();
    if (!silentUrl) return;
    try {
      if (audio.dataset) audio.dataset.unlocked = '1';
      audio.src = silentUrl;
      var p = audio.play();
      if (p && p.catch) p.catch(function(){});
    } catch (e) {}
  }

  function setPlaying(row){
    if (activeRow && activeRow !== row) {
      activeRow.classList.remove('playing');
      var oldBtn = activeRow.querySelector('.dnPlay');
      if (oldBtn) oldBtn.innerHTML = ICON_PLAY;
    }
    activeRow = row || null;
    if (row) {
      row.classList.add('playing');
      var btn = row.querySelector('.dnPlay');
      if (btn) btn.innerHTML = ICON_PAUSE;
      setStatus('говорит…');
    } else {
      setStatus(st.busy ? '…' : DEFAULT_STATUS);
    }
    if (el.wrap) el.wrap.classList.toggle('speaking', !!row);
  }

  function stopSpeaking(){
    try { if (audio) { audio.onended = null; audio.pause(); } } catch (e) {}
    try { if (window.speechSynthesis) speechSynthesis.cancel(); } catch (e) {}
    setPlaying(null);
  }

  function playRow(row){
    if (!audio || !row || !row._url) return;
    try { if (window.speechSynthesis) speechSynthesis.cancel(); } catch (e) {}
    try { audio.pause(); } catch (e) {}
    audio.src = row._url;
    setPlaying(row);
    var p = audio.play();
    if (p && p.catch) p.catch(function(){
      if (activeRow === row) setPlaying(null);
    });
  }

  function speakBrowser(text){
    try {
      if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) return;
      speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = 'ru-RU';
      u.rate = 1.02;
      u.pitch = 1.12;
      var vs = speechSynthesis.getVoices() || [];
      for (var i = 0; i < vs.length; i++) { if (/^ru/i.test(vs[i].lang)) { u.voice = vs[i]; break; } }
      u.onstart = function(){ if (el.wrap) el.wrap.classList.add('speaking'); setStatus('говорит…'); };
      u.onend = function(){ if (el.wrap) el.wrap.classList.remove('speaking'); setStatus(st.busy ? '…' : DEFAULT_STATUS); };
      u.onerror = function(){ if (el.wrap) el.wrap.classList.remove('speaking'); };
      speechSynthesis.speak(u);
    } catch (e) {}
  }

  function fetchTtsOnce(text){
    return fetch(api('/api/diana/tts'), {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text: text, voice: VOICE})
    }).then(function(r){
      var ct = r.headers.get('Content-Type') || '';
      if (!r.ok || ct.indexOf('audio') !== 0) throw new Error('tts ' + r.status);
      return r.arrayBuffer();
    }).then(function(buf){
      var dur = wavDuration(buf);
      var url = URL.createObjectURL(new Blob([buf], {type: 'audio/wav'}));
      return {url: url, dur: dur};
    });
  }
  function fetchTts(text){
    return fetchTtsOnce(text).catch(function(){
      // одна повторная попытка через 500 мс — TTS иногда отвечает 502
      return new Promise(function(res){ setTimeout(res, 500); }).then(function(){
        return fetchTtsOnce(text);
      }).catch(function(){ return null; });
    });
  }

  function setDur(row, dur){
    var d = row.querySelector('.dnDur');
    if (d) d.textContent = dur ? fmtDur(dur) : '—';
  }

  function onPlayClick(row){
    if (!row) return;
    if (row.classList.contains('playing')) {
      try { audio.pause(); } catch (e) {}
      setPlaying(null);
      return;
    }
    if (row._url) { playRow(row); return; }
    var tx = row.querySelector('.dnTxt');
    var text = tx ? tx.textContent : '';
    if (!text) return;
    unlockAudio();
    var btn = row.querySelector('.dnPlay');
    var tag = row.querySelector('.dnTag');
    if (btn) btn.disabled = true;
    if (tag) tag.textContent = 'загружаю голос…';
    fetchTts(text).then(function(tt){
      if (btn) btn.disabled = false;
      if (!tt) {
        if (tag) tag.textContent = 'голос браузера';
        speakBrowser(text);
        return;
      }
      row._url = tt.url;
      setDur(row, tt.dur);
      if (tag) tag.textContent = '';
      playRow(row);
    });
  }

  function addRow(role, text, opts){
    opts = opts || {};
    var row = document.createElement('div');
    row.className = 'dnRow ' + (role === 'user' ? 'user' : 'bot') + (opts.err ? ' err' : '') + (opts.typing ? ' dnTyping' : '');
    if (opts.err) row.dataset.err = '1';
    var av = document.createElement('div');
    av.className = 'dnAv';
    av.textContent = role === 'user' ? 'Ты' : 'D';
    var bub = document.createElement('div');
    bub.className = 'dnBub';
    if (opts.typing) {
      var dots = document.createElement('span');
      dots.className = 'dnDots';
      dots.innerHTML = '<i></i><i></i><i></i>';
      var tt = document.createElement('span');
      tt.className = 'dnTypingTx';
      tt.textContent = opts.typing;
      bub.appendChild(dots);
      bub.appendChild(tt);
    } else {
      var t = document.createElement('div');
      t.className = 'dnTxt';
      t.textContent = text;
      bub.appendChild(t);
      if (role !== 'user' && !opts.err) {
        var bar = document.createElement('div');
        bar.className = 'dnAudio';
        bar.innerHTML = '<button class="dnPlay" type="button" aria-label="Прослушать">' + ICON_PLAY + '</button>' +
          '<span class="dnWave">' + WAVE_BARS + '</span>' +
          '<span class="dnDur">' + (opts.dur ? fmtDur(opts.dur) : '—') + '</span>' +
          '<span class="dnTag"></span>';
        bub.appendChild(bar);
        var pb = bar.querySelector('.dnPlay');
        pb.addEventListener('click', function(e){
          e.preventDefault();
          unlockAudio();
          onPlayClick(row);
        });
      }
    }
    row.appendChild(av);
    row.appendChild(bub);
    el.log.appendChild(row);
    scrollLog();
    return row;
  }

  function save(){
    try {
      localStorage.setItem(LS_KEY, JSON.stringify({msgs: st.msgs.slice(-MAX_STORE), muted: !!st.muted}));
    } catch (e) {}
  }

  function loadState(){
    try {
      var raw = localStorage.getItem(LS_KEY);
      if (!raw) return;
      var j = JSON.parse(raw);
      if (j && Array.isArray(j.msgs)) {
        st.msgs = j.msgs.filter(function(m){
          return m && (m.role === 'user' || m.role === 'model') && typeof m.text === 'string' && m.text;
        }).slice(-MAX_STORE);
      }
      if (j && j.muted) st.muted = true;
    } catch (e) {}
  }

  function renderAll(){
    el.log.innerHTML = '';
    rows = [];
    activeRow = null;
    if (!st.msgs.length) {
      var g = addRow('model', 'Привет! Я DianaLovis — голосовой агент A-Gamma. Напиши вопрос, и я отвечу голосом.');
      g.dataset.greeting = '1';
      if (el.quick) el.quick.classList.remove('hide');
      return;
    }
    if (el.quick) el.quick.classList.add('hide');
    st.msgs.forEach(function(m, i){
      var row = addRow(m.role === 'user' ? 'user' : 'model', m.text, {dur: m.dur || 0});
      rows[i] = row;
    });
  }

  function clearChat(){
    stopSpeaking();
    st.msgs = [];
    save();
    renderAll();
    setStatus(DEFAULT_STATUS);
    try { if (el.input) el.input.focus({preventScroll: true}); } catch (e) {}
  }

  function supaBase(){
    try { if (typeof SUPA_URL !== 'undefined' && SUPA_URL) return SUPA_URL; } catch (e) {}
    return 'https://pvjrzugiabeuvqfdrdfo.supabase.co';
  }
  function supaKey(){
    try { if (typeof SUPA_KEY !== 'undefined' && SUPA_KEY) return SUPA_KEY; } catch (e) {}
    return '';
  }
  function supaRpc(name, payload){
    return fetch(supaBase() + '/rest/v1/rpc/' + name, {
      method: 'POST',
      headers: {'apikey': supaKey(), 'Authorization': 'Bearer ' + supaKey(), 'Content-Type': 'application/json'},
      body: JSON.stringify(payload || {})
    }).then(function(r){
      if (!r.ok) {
        return r.text().then(function(txt){ throw new Error(name + ' ' + r.status + ' ' + String(txt || '').slice(0, 100)); });
      }
      return r.json();
    });
  }
  function panelToken(){
    try { if (typeof currentToken === 'function') return currentToken() || ''; } catch (e) {}
    return '';
  }
  function b64ToBytes(b64){
    var bin = atob(b64 || '');
    var len = bin.length;
    var out = new Uint8Array(len);
    for (var i = 0; i < len; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  /* локальный/HTTP-режим: /api/diana/ask + /api/diana/tts */
  function askViaHttp(question, history, onText){
    return fetch(api('/api/diana/ask'), {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({question: question, history: history})
    }).then(function(r){
      return r.json().then(function(j){
        if (!r.ok || !j.ok || !j.text) throw new Error(j && j.error ? String(j.error) : ('HTTP ' + r.status));
        return j;
      });
    }).then(function(j){
      var text = String(j.text).trim();
      onText(text);
      return fetchTts(text).then(function(tt){
        return {text: text, url: tt ? tt.url : '', dur: tt ? tt.dur : 0};
      });
    });
  }

  /* боевой режим: очередь Supabase (diana_jobs) → её обрабатывает бот на GitHub Actions */
  function askViaRpc(question, history, onText){
    var tok = panelToken();
    return supaRpc('diana_put', {p_token: tok, p_question: question, p_history: history || [], p_voice: VOICE}).then(function(jobId){
      if (!jobId) throw new Error('не удалось поставить вопрос в очередь');
      var t0 = Date.now(), textShown = false;
      return new Promise(function(resolve, reject){
        function tick(){
          if (Date.now() - t0 > 70000) { reject(new Error('DianaLovis не ответила — бот сейчас не в сети')); return; }
          supaRpc('diana_get', {p_id: jobId, p_token: tok}).then(function(j){
            if (!j || !j.status) throw new Error('пустой ответ очереди');
            if (j.status === 'missing') throw new Error('задача не найдена');
            if (j.status === 'err') throw new Error(j.err || 'ошибка модели');
            if (j.answer && !textShown) { textShown = true; onText(String(j.answer)); }
            if (j.status === 'done') {
              var text = String(j.answer || '');
              if (j.audio) {
                var bytes = b64ToBytes(j.audio);
                var url = URL.createObjectURL(new Blob([bytes], {type: 'audio/wav'}));
                resolve({text: text, url: url, dur: wavDuration(bytes.buffer)});
              } else {
                resolve({text: text, url: '', dur: 0});
              }
              return;
            }
            setTimeout(tick, 350);
          }).catch(reject);
        }
        setTimeout(tick, 300);
      });
    });
  }

  function send(question){
    question = String(question == null ? '' : question).trim();
    if (!question || st.busy) return;
    unlockAudio();
    st.busy = true;
    if (el.send) el.send.disabled = true;
    var prevMsgs = st.msgs.slice(-CTX_TURNS).map(function(m){
      return {role: m.role === 'model' ? 'model' : 'user', text: m.text};
    });
    st.msgs.push({role: 'user', text: question, ts: Date.now()});
    rows[st.msgs.length - 1] = addRow('user', question);
    save();
    var greeting = el.log.querySelector('[data-greeting="1"]');
    if (greeting) greeting.remove();
    if (el.quick) el.quick.classList.add('hide');
    setStatus('думает…');
    var typing = addRow('model', '', {typing: 'DianaLovis печатает…'});
    scrollLog();

    var curMsg = null, row = null, playBtn = null, tag = null, shownText = '';
    function showText(text){
      text = String(text || '').trim();
      if (!text) return;
      shownText = text;
      if (typing && typing.parentNode) typing.remove();
      curMsg = {role: 'model', text: text, dur: 0, ts: Date.now()};
      st.msgs.push(curMsg);
      row = addRow('model', text, {});
      rows[st.msgs.length - 1] = row;
      playBtn = row.querySelector('.dnPlay');
      tag = row.querySelector('.dnTag');
      if (playBtn) playBtn.disabled = true;
      if (tag) tag.textContent = 'записываю голос…';
      setStatus('записывает голосовое…');
      save();
      scrollLog();
    }

    var flow = (typeof USE_HTTP !== 'undefined' && USE_HTTP)
      ? askViaHttp(question, prevMsgs, showText)
      : askViaRpc(question, prevMsgs, showText);

    flow.then(function(res){
      if (!shownText) showText(res.text);
      if (playBtn) playBtn.disabled = false;
      if (res.url) {
        if (curMsg) curMsg.dur = Math.round((res.dur || 0) * 10) / 10;
        if (row) row._url = res.url;
        if (row) setDur(row, res.dur || 0);
        if (tag) tag.textContent = '';
        save();
        scrollLog();
        if (!st.muted && row) playRow(row); else setStatus(DEFAULT_STATUS);
      } else {
        if (tag) tag.textContent = 'голос браузера';
        if (!st.muted) speakBrowser(shownText); else setStatus(DEFAULT_STATUS);
      }
    }).catch(function(err){
      if (typing && typing.parentNode) typing.remove();
      var msgText = 'DianaLovis не ответила: ' + (err && err.message ? err.message : err) + '.';
      addRow('model', msgText, {err: true});
      setStatus(DEFAULT_STATUS);
    }).then(function(){
      st.busy = false;
      if (el.send) el.send.disabled = false;
      try { if (el.input) el.input.focus({preventScroll: true}); } catch (e) {}
    });
  }

  function updateMute(){
    if (!el.mute) return;
    el.mute.textContent = st.muted ? '🔇' : '🔊';
    el.mute.classList.toggle('off', !!st.muted);
    el.mute.setAttribute('aria-pressed', st.muted ? 'true' : 'false');
    el.mute.title = st.muted ? 'Звук ответов выключен' : 'Звук ответов включён';
  }

  /* ---------- загрузка модели DianaLovis (один раз, как язык Lerwaxik) ---------- */
  function modelInstalled(){
    try { return localStorage.getItem(LS_MODEL) === '1'; } catch (e) { return false; }
  }
  function modelSetInstalled(){
    try { localStorage.setItem(LS_MODEL, '1'); } catch (e) {}
    applyModelLock(true);
  }
  function applyModelLock(forceUnlocked){
    var tab = document.getElementById('tabDiana');
    if (!tab) return;
    var on = forceUnlocked === true ? true : (forceUnlocked === false ? false : modelInstalled());
    tab.classList.toggle('dn-locked', !on);
    // если вкладка «Агент» ещё не установлена, openPage('diana') не откроет страницу
  }

  var DL_PHASE = 'idle', DL_TIMER = null, DL_AUDIO = null, DL_LAST_CHARS = -1, DL_DUR = 88, DL_LAST = 0;
  function dlStateHtml(){
    if (modelInstalled()) return '<span class="devlangdone">установлено</span>';
    if (DL_PHASE === 'load') return '<span class="devwait"><i class="devspin"></i>(загрузка)</span>';
    return '<button class="btn small primary" id="devDianaLoad">Загрузить</button>';
  }
  function refreshLock(){
    var tab = document.getElementById('tabDiana');
    if (!tab) return;
    tab.classList.toggle('dn-locked', !modelInstalled());
  }
  function dlRender(){
    var el1 = document.getElementById('devDianaState');
    if (el1) el1.innerHTML = dlStateHtml();
  }
  function dlPaint(pct, cur, dur){
    pct = Math.max(0, Math.min(1, pct || 0));
    var fill = document.getElementById('llBarFill'); if (fill) fill.style.width = Math.round(pct * 100) + '%';
    var pe = document.getElementById('llPct'); if (pe) pe.textContent = Math.round(pct * 100) + '%';
    var te = document.getElementById('llTime'); if (te) te.textContent = fmtDur(cur) + ' / ' + fmtDur(dur);
    var fe = document.getElementById('llFact');
    if (fe) {
      var n = Math.floor(pct * LOVIS_FACT.length);
      if (n !== DL_LAST_CHARS) {
        DL_LAST_CHARS = n;
        fe.textContent = LOVIS_FACT.slice(0, n);
        try { fe.scrollTop = fe.scrollHeight; } catch (e) {}
      }
    }
  }
  function dlLoaderOpen(){
    var el1 = document.getElementById('langLoader'); if (!el1) return;
    DL_DUR = 88;
    var top = el1.querySelector('.llTop');
    if (top) top.innerHTML = '<span class="devheart">💙</span> Загрузка модели';
    var nm = document.getElementById('llName');
    if (nm) {
      nm.classList.remove('swap2');
      nm.innerHTML = '<span class="llNameItem llN1">DianaLovis</span><span class="llNameItem llN2">DianaLovis <span class="devheart">💙</span></span>';
    }
    try { if (window.LL_NAME_SWAP) { clearInterval(window.LL_NAME_SWAP); window.LL_NAME_SWAP = null; } } catch (e) {}
    el1.classList.add('on', 'dlMode'); el1.setAttribute('aria-hidden', 'false');
    DL_LAST_CHARS = -1;
    dlPaint(0, 0, DL_DUR);
    var d = document.getElementById('llDisc'), eq = document.getElementById('llEq');
    if (d) d.classList.add('paused'); if (eq) eq.classList.add('paused');
    try { haptic(); } catch (e) {}
  }
  function dlLoaderClose(){
    var el1 = document.getElementById('langLoader'); if (!el1) return;
    el1.classList.remove('on', 'dlMode'); el1.setAttribute('aria-hidden', 'true');
    var top = el1.querySelector('.llTop');
    if (top) top.innerHTML = '<span class="devheart">💗</span> Загрузка языка';
    var nm = document.getElementById('llName');
    if (nm) {
      nm.innerHTML = '<span class="llNameItem llN1">lerwaxik mi(y) <span class="devfavorit">favorit</span> <span class="devheart">💗</span></span><span class="llNameItem llN2">Diana Lovis <span class="devheart">💙</span></span>';
    }
  }
  function dlFinish(){
    DL_PHASE = 'idle';
    if (DL_TIMER) { clearInterval(DL_TIMER); DL_TIMER = null; }
    var au = DL_AUDIO; DL_AUDIO = null;
    if (au) { try { au.onended = null; au.onerror = null; au.pause(); } catch (e) {} }
    dlLoaderClose();
    modelSetInstalled();
    dlRender();
    try { window.renderDev && window.renderDev(); } catch (e) {}
    try { haptic(); } catch (e) {}
    try { toast('Модель DianaLovis установлена'); } catch (e) {}
    applyModelLock(true);
    try { window.menuSetActive && window.menuSetActive(window.state && window.state.page || 'archive'); } catch (e) {}
  }
  function dlLoad(){
    if (DL_PHASE === 'load' || modelInstalled()) return;
    DL_PHASE = 'load';
    dlRender();
    dlLoaderOpen();
    var audio = null, t0 = Date.now(), done = false;
    try {
      audio = new Audio('../lang/lerwaxik.mp3');   // та же музыка, что у языка
      audio.preload = 'auto';
      audio.onloadedmetadata = function(){
        try { if (isFinite(audio.duration) && audio.duration > 0) { DL_DUR = audio.duration; dlPaint(0, 0, DL_DUR); } } catch (e) {}
      };
      audio.onerror = function(){ audio = null; };
      var pr = audio.play();
      if (pr && pr.catch) pr.catch(function(){});
    } catch (e) { audio = null; }
    DL_AUDIO = audio;
    if (audio) {
      try {
        var ph = function(){ var d = document.getElementById('llDisc'), eq = document.getElementById('llEq'); if (d) d.classList.remove('paused'); if (eq) eq.classList.remove('paused'); };
        var pa = function(){ var d = document.getElementById('llDisc'), eq = document.getElementById('llEq'); if (d) d.classList.add('paused'); if (eq) eq.classList.add('paused'); };
        audio.addEventListener('play', ph);
        audio.addEventListener('playing', ph);
        audio.addEventListener('pause', pa);
        audio.addEventListener('ended', pa);
      } catch (e) {}
    }
    function finish(){ if (done) return; done = true; dlFinish(); }
    DL_TIMER = setInterval(function(){
      if (done) return;
      var dur = DL_DUR, cur;
      var ok = !!(audio && !audio.error && isFinite(audio.duration) && audio.duration > 0);
      if (ok) {
        dur = audio.duration || DL_DUR;
        if (audio.ended) { finish(); return; }
        cur = audio.currentTime || 0;
        if (audio.paused && cur <= 0.01) { cur = Math.min(dur, (Date.now() - t0) / 1000); }
      } else {
        cur = Math.min(dur, (Date.now() - t0) / 1000);
      }
      if (cur >= dur) { dlPaint(1, dur, dur); finish(); return; }
      dlPaint(cur / dur, cur, dur);
    }, 100);
  }
  function dlRender(){
    var el1 = document.getElementById('devDianaState');
    if (el1) el1.innerHTML = dlStateHtml();
  }
  function dlPaint(pct, cur, dur){
    pct = Math.max(0, Math.min(1, pct || 0));
    var fill = document.getElementById('llBarFill'); if (fill) fill.style.width = Math.round(pct * 100) + '%';
    var pe = document.getElementById('llPct'); if (pe) pe.textContent = Math.round(pct * 100) + '%';
    var te = document.getElementById('llTime'); if (te) te.textContent = fmtDur(cur) + ' / ' + fmtDur(dur);
    var fe = document.getElementById('llFact');
    if (fe) {
      var n = Math.floor(pct * LOVIS_FACT.length);
      if (n !== DL_LAST_CHARS) {
        DL_LAST_CHARS = n;
        fe.textContent = LOVIS_FACT.slice(0, n);
        try { fe.scrollTop = fe.scrollHeight; } catch (e) {}
      }
    }
  }
  function dlLoaderOpen(){
    var el1 = document.getElementById('langLoader'); if (!el1) return;
    var mode = localStorage.getItem('gamma.lang.mode') || 'lang'; // последний режим окна (язык/модель)
    var dName = localStorage.getItem('gamma.dianalovis.dur');
    DL_DUR = dName ? parseFloat(dName) || 88 : 88;
    var top = el1.querySelector('.llTop');
    if (top) top.innerHTML = '<span class="devheart">💙</span> Загрузка модели';
    var nm = document.getElementById('llName');
    if (nm) {
      nm.innerHTML = '<span class="llNameItem llN1">DianaLovis</span><span class="llNameItem llN2">DianaLovis <span class="devheart">💙</span></span>';
    }
    // не даём языковому коду крутить имена в этом режиме
    try { if (window.LL_NAME_SWAP) { clearInterval(window.LL_NAME_SWAP); window.LL_NAME_SWAP = null; } } catch (e) {}
    el1.classList.add('on', 'dlMode'); el1.setAttribute('aria-hidden', 'false');
    DL_LAST_CHARS = -1;
    dlPaint(0, 0, DL_DUR);
    var d = document.getElementById('llDisc'), eq = document.getElementById('llEq');
    if (d) d.classList.add('paused'); if (eq) eq.classList.add('paused');
    try { haptic(); } catch (e) {}
  }
  function dlLoaderClose(){
    var el1 = document.getElementById('langLoader'); if (!el1) return;
    el1.classList.remove('on', 'dlMode'); el1.setAttribute('aria-hidden', 'true');
    var top = el1.querySelector('.llTop');
    if (top) top.innerHTML = '<span class="devheart">💗</span> Загрузка языка'; // вернуть как было для языка
    var nm = document.getElementById('llName');
    if (nm) {
      nm.innerHTML = '<span class="llNameItem llN1">lerwaxik mi(y) <span class="devfavorit">favorit</span> <span class="devheart">💗</span></span><span class="llNameItem llN2">Diana Lovis <span class="devheart">💙</span></span>';
    }
    var x = document.querySelector('link[rel~="icon"]'); if (x) { var nc = document.createElement('link'); nc.rel = 'icon'; document.head.appendChild(nc); document.head.removeChild(nc); }
  }
  function dlFinish(){
    DL_PHASE = 'idle';
    if (DL_TIMER) { clearInterval(DL_TIMER); DL_TIMER = null; }
    var au = DL_AUDIO; DL_AUDIO = null;
    if (au) { try { au.onended = null; au.onerror = null; au.pause(); } catch (e) {} }
    if (localStorage.getItem('gamma.lang.mode') === 'model') try { localStorage.removeItem('gamma.lang.mode'); } catch (e) {}
    dlLoaderClose();
    modelSetInstalled();
    dlRender();
    try { renderDev(); } catch (e) {}
    try { haptic(); } catch (e) {}
    try { sedToast && sedToast('Модель DianaLovis установлена'); } catch (e) {}
    try { toast('Модель DianaLovis установлена'); } catch (e) {}
    // вкладка «Агент» появилась — можно открывать
    try { var t = document.getElementById('tabDiana'); if (t) t.classList.remove('dn-locked'); } catch (e) {}
  }
  function dlLoad(){
    if (DL_PHASE === 'load' || modelInstalled()) return;
    DL_PHASE = 'load';
    try { localStorage.setItem('gamma.lang.mode', 'model'); } catch (e) {}
    dlRender();
    dlLoaderOpen();
    var audio = null, t0 = Date.now(), done = false;
    try {
      audio = new Audio('../lang/lerwaxik.mp3');   // та же музыка, что у языка
      audio.preload = 'auto';
      audio.onloadedmetadata = function(){
        try { if (isFinite(audio.duration) && audio.duration > 0) { DL_DUR = audio.duration; dlPaint(0, 0, DL_DUR); } } catch (e) {}
      };
      audio.onerror = function(){ audio = null; };
      var pr = audio.play();
      if (pr && pr.catch) pr.catch(function(){});
    } catch (e) { audio = null; }
    DL_AUDIO = audio;
    if (audio) {
      try {
        audio.addEventListener('play', function(){ var d = document.getElementById('llDisc'), eq = document.getElementById('llEq'); if (d) d.classList.remove('paused'); if (eq) eq.classList.remove('paused'); });
        audio.addEventListener('playing', function(){ var d = document.getElementById('llDisc'), eq = document.getElementById('llEq'); if (d) d.classList.remove('paused'); if (eq) eq.classList.remove('paused'); });
        audio.addEventListener('pause', function(){ var d = document.getElementById('llDisc'), eq = document.getElementById('llEq'); if (d) d.classList.add('paused'); if (eq) eq.classList.add('paused'); });
        audio.addEventListener('ended', function(){ var d = document.getElementById('llDisc'), eq = document.getElementById('llEq'); if (d) d.classList.add('paused'); if (eq) eq.classList.add('paused'); });
      } catch (e) {}
    }
    function finish(){ if (done) return; done = true; dlFinish(); }
    DL_TIMER = setInterval(function(){
      if (done) return;
      var dur = DL_DUR, cur;
      var ok = !!(audio && !audio.error && isFinite(audio.duration) && audio.duration > 0);
      if (ok) {
        dur = audio.duration || DL_DUR;
        if (audio.ended) { finish(); return; }
        cur = audio.currentTime || 0;
        if (audio.paused && cur <= 0.01) { cur = Math.min(dur, (Date.now() - t0) / 1000); }
      } else {
        cur = Math.min(dur, (Date.now() - t0) / 1000);
      }
      if (cur >= dur) { dlPaint(1, dur, dur); finish(); return; }
      dlPaint(cur / dur, cur, dur);
    }, 100);
  }

  function wireDevRow(){
    // строка в меню разработчика: вставляем после строки языка (если ещё нет)
    var host = document.getElementById('devBody');
    if (!host) return;
    if (document.getElementById('devDianaRow')) return;
    var langRow = host.querySelector('.devlang');
    var row = document.createElement('div');
    row.className = 'devrow devlang dlrow'; row.id = 'devDianaRow';
    row.innerHTML = '<b>DianaLovis <span class="dlbadge">агент</span> <span class="devheart dlheart">💙</span></b><span id="devDianaState">' + dlStateHtml() + '</span>';
    if (langRow && langRow.parentNode) langRow.parentNode.insertBefore(row, langRow.nextSibling);
    else host.appendChild(row);
  }
  var _renderDev = window.renderDev;
  if (typeof _renderDev === 'function') {
    window.renderDev = function(){
      var r = _renderDev.apply(this, arguments);
      try { wireDevRow(); } catch (e) {}
      return r;
    };
  }
  document.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('#devDianaLoad') : null;
    if (b) { e.preventDefault(); e.stopPropagation(); dlLoad(); }
  }, true);

  /* ---------- страница: блокируем «Агент» до установки модели ---------- */
  function onPage(page){
    if (document.body) document.body.classList.toggle('v30-diana', page === 'diana');
    if (page !== 'diana') { stopSpeaking(); return; }
    if (!modelInstalled()) {
      // вкладка ещё не установлена — не пускаем и возвращаемся в архив
      try { if (window.openPage && window.openPage !== onPage) window.openPage('archive'); } catch (e) {}
      return;
    }
    scrollLog();
    setTimeout(function(){ try { if (el.input) el.input.focus({preventScroll: true}); } catch (e) {} }, 80);
  }

  function hookPages(){
    if (typeof window.openPage === 'function' && !window.openPage.__diana) {
      var prev = window.openPage;
      var wrapped = function(page){
        if (page === 'diana' && !modelInstalled()) { try { toast('Сначала загрузи модель DianaLovis в меню разработчика'); } catch (e) {} page = 'archive'; }
        var res = prev.apply(this, arguments === undefined ? [page] : [page]);
        try { onPage(page); } catch (e) {}
        return res;
      };
      wrapped.__diana = true;
      window.openPage = wrapped;
    }
    if (typeof window.v30ModeChanged === 'function' && !window.v30ModeChanged.__diana) {
      var prevMode = window.v30ModeChanged;
      var wm = function(mob){
        var r = prevMode.apply(this, arguments);
        try {
          var tab = document.querySelector('.tab.on');
          if (tab && tab.getAttribute('data-go') === 'diana' && modelInstalled()) onPage('diana');
        } catch (e) {}
        return r;
      };
      wm.__diana = true;
      window.v30ModeChanged = wm;
    }
  }

  function init(){
    el.wrap = $('#dnWrap'); el.log = $('#dnLog'); el.quick = $('#dnQuick'); el.form = $('#dnForm');
    el.input = $('#dnInput'); el.send = $('#dnSend'); el.status = $('#dnStatus');
    el.mute = $('#dnMute'); el.clear = $('#dnClear');
    if (!el.wrap || !el.log || !el.form) return;

    audio = new Audio();
    audio.preload = 'auto';
    audio.addEventListener('ended', function(){ if (activeRow) setPlaying(null); });
    audio.addEventListener('error', function(){ if (activeRow) setPlaying(null); });

    loadState();
    updateMute();
    renderAll();
    applyModelLock();

    el.form.addEventListener('submit', function(e){
      e.preventDefault();
      var v = el.input.value;
      el.input.value = '';
      send(v);
    });
    el.quick.addEventListener('click', function(e){
      var b = e.target.closest ? e.target.closest('button[data-q]') : null;
      if (!b) return;
      unlockAudio();
      send(b.getAttribute('data-q'));
    });
    el.mute.addEventListener('click', function(){
      st.muted = !st.muted;
      save();
      updateMute();
      if (st.muted) stopSpeaking();
    });
    el.clear.addEventListener('click', function(){ clearChat(); });

    hookPages();
    setTimeout(hookPages, 300);
    setTimeout(hookPages, 1500);
    try { setInterval(refreshLock, 2000); } catch (e) {}

    window.dianaModelInstalled = modelInstalled;
    window.dianaLoadModel = dlLoad;
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
