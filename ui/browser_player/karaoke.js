// Modo karaokê: camada grande com a linha atual da letra, a próxima e os controles.
(function(){
  const extras=document.getElementById('extras');
  const open=document.createElement('button');
  open.type='button';open.id='karaokeOpen';open.dataset.l='🎤 Karaokê';open.textContent='🎤 Karaokê';
  extras.prepend(open);
  const layer=document.createElement('section');
  layer.id='karaoke';layer.hidden=true;layer.setAttribute('role','dialog');layer.setAttribute('aria-modal','true');
  layer.dataset.la='Modo karaokê';
  layer.innerHTML='<div class="k-head"><div id="kTitle"></div><div id="kArtist"></div></div>'+
    '<p id="kPrevious" class="k-side"></p><p id="kCurrent" aria-live="polite"></p><p id="kNext" class="k-side"></p>'+
    '<div class="k-bar"><div id="kProgress"></div></div>'+
    '<div class="k-controls"><button id="kToggle" type="button" data-l="Tocar ou pausar">Tocar ou pausar</button>'+
    '<button id="kClose" type="button" data-l="Sair (Esc)">Sair (Esc)</button></div>';
  document.body.appendChild(layer);
  const style=document.createElement('style');
  style.textContent='#karaoke{position:fixed;inset:0;z-index:10;display:flex;flex-direction:column;justify-content:center;align-items:center;'+
    'text-align:center;padding:24px;background:radial-gradient(circle at 50% 30%,var(--accent,#76baff) -40%,var(--bg,#112337) 70%);color:var(--fg,#fff)}'+
    '#karaoke[hidden]{display:none}#kTitle{font-size:1.4em;font-weight:700}#kArtist{opacity:.8}'+
    '#kCurrent{font-size:2.4em;font-weight:800;margin:.4em 0;min-height:1.3em;max-width:90%}'+
    '.k-side{font-size:1.2em;opacity:.55;min-height:1.3em;margin:0}.k-bar{width:70%;height:6px;background:rgba(255,255,255,.2);border-radius:3px;margin:18px 0}'+
    '#kProgress{height:100%;width:0;background:var(--accent,#76baff);border-radius:3px}'+
    '.reduce-motion #kCurrent{transition:none}';
  document.head.appendChild(style);
  const current=document.getElementById('kCurrent'),previous=document.getElementById('kPrevious'),next=document.getElementById('kNext');
  let active=false;

  function lines(){
    const lyrics=tracks[index]?.lyrics;
    return lyrics?lyrics.lines:[];
  }
  function position(){
    const all=lines();
    if(!all.length)return -1;
    if(tracks[index].lyrics.synced){
      let found=-1;
      for(let i=0;i<all.length&&all[i].time<=audio.currentTime;i++)found=i;
      return found;
    }
    // Sem tempos: avança proporcionalmente à duração da faixa.
    const duration=Number.isFinite(audio.duration)&&audio.duration>0?audio.duration:0;
    return duration?Math.min(all.length-1,Math.floor(audio.currentTime/duration*all.length)):0;
  }
  function draw(){
    if(!active)return;
    const all=lines(),at=position();
    document.getElementById('kTitle').textContent=tracks[index]?.title||'';
    document.getElementById('kArtist').textContent=tracks[index]?.artist||'';
    previous.textContent=at>0?all[at-1].text:'';
    current.textContent=at>=0?(all[at].text||'♪'):(all.length?'♪':L('Sem letra para esta faixa.'));
    next.textContent=at+1<all.length?all[at+1].text:'';
    const duration=Number.isFinite(audio.duration)&&audio.duration>0?audio.duration:0;
    document.getElementById('kProgress').style.width=(duration?audio.currentTime/duration*100:0)+'%';
  }
  function show(){
    active=true;layer.hidden=false;draw();
    send('streamlit:setFrameHeight',{height:Math.max(560,document.documentElement.scrollHeight)});
    if(document.documentElement.requestFullscreen)document.documentElement.requestFullscreen().catch(()=>{});
    document.getElementById('kClose').focus();
  }
  function hide(){
    active=false;layer.hidden=true;
    if(document.fullscreenElement&&document.exitFullscreen)document.exitFullscreen().catch(()=>{});
    frameHeight();open.focus();
  }
  open.onclick=show;
  document.getElementById('kClose').onclick=hide;
  document.getElementById('kToggle').onclick=()=>{audio.paused?start():audio.pause();};
  document.addEventListener('keydown',event=>{if(active&&event.key==='Escape'){event.preventDefault();hide();}});
  document.addEventListener('fullscreenchange',()=>{if(active&&!document.fullscreenElement&&layer.dataset.full)hide();layer.dataset.full=document.fullscreenElement?'1':'';});
  hooks.time.push(draw);
  hooks.select.push(draw);
  window.karaoke={show,hide,active:()=>active};
})();
