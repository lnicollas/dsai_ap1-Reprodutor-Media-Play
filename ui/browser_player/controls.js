// Controles extras: marcadores, loop A-B, velocidade, timer para dormir e atalhos.
(function(){
  const extras=document.getElementById('extras');
  const box=document.createElement('div');
  box.id='controls';
  box.innerHTML=
    '<button id="bookmark" type="button" data-l="Marcar posição">Marcar posição</button>'+
    '<button id="loopA" type="button" data-l="Marcar A">Marcar A</button>'+
    '<button id="loopB" type="button" data-l="Marcar B">Marcar B</button>'+
    '<button id="loopClear" type="button" data-l="Limpar loop" disabled>Limpar loop</button>'+
    '<label><span data-l="Velocidade">Velocidade</span> <select id="speed"></select></label>'+
    '<label><span data-l="Timer para dormir">Timer para dormir</span> <select id="sleep">'+
      '<option value="0" data-l="Desligado">Desligado</option>'+
      [5,10,15,30,45,60,90].map(m=>`<option value="${m}">${m} min</option>`).join('')+
      '<option value="end" data-l="Fim da faixa">Fim da faixa</option></select></label>'+
    '<button id="shortcutsHelp" type="button" aria-expanded="false" data-l="Atalhos (?)">Atalhos (?)</button>'+
    '<div id="loopStatus" aria-live="polite"></div><div id="sleepStatus" aria-live="polite"></div>'+
    '<dl id="shortcuts" hidden></dl>';
  extras.appendChild(box);
  const speed=document.getElementById('speed');
  for(let rate=0.5;rate<=2.001;rate+=0.25){
    const option=document.createElement('option');
    option.value=String(rate);option.textContent=`${rate.toFixed(2).replace(/0$/,'')}×`;
    speed.appendChild(option);
  }
  speed.value='1';
  const loopStatus=document.getElementById('loopStatus');
  const sleepStatus=document.getElementById('sleepStatus');
  const sleep=document.getElementById('sleep');
  const help=document.getElementById('shortcuts');
  const SHORTCUTS=[
    ['Espaço','Tocar ou pausar'],['← / →','Voltar ou avançar 5 s'],['Shift + ← / →','Voltar ou avançar 30 s'],
    ['↑ / ↓','Volume'],['N / P','Próxima ou anterior'],['M','Mudo'],['B','Marcar posição'],
    ['A / S','Marcar A ou B do loop'],['L','Limpar loop'],['[ / ]','Diminuir ou aumentar a velocidade'],['?','Mostrar atalhos'],
  ];
  let loopA=null, loopB=null, sleepAt=null, sleepEnd=false, sleepVolume=null, timer=null;

  function clock(seconds){const s=Math.max(0,Math.floor(seconds));return `${String(Math.floor(s/60)).padStart(2,'0')}:${String(s%60).padStart(2,'0')}`;}
  function showLoop(){
    document.getElementById('loopClear').disabled=loopA===null;
    loopStatus.textContent=loopA===null?'':loopB===null?L('Loop: A em {a}',{a:clock(loopA)}):L('Loop: {a} → {b}',{a:clock(loopA),b:clock(loopB)});
  }
  function markA(){loopA=audio.currentTime;loopB=null;showLoop();}
  function markB(){
    if(loopA===null||audio.currentTime<loopA+0.5){loopStatus.textContent=L('Marque B depois de A (pelo menos 0,5 s).');return;}
    loopB=audio.currentTime;showLoop();
  }
  function clearLoop(){loopA=loopB=null;showLoop();}
  function bookmark(){
    if(!tracks[index])return;
    report(currentState(),'bookmark',{bookmark:{track_id:tracks[index].id,position:audio.currentTime||0}});
    status.textContent=L('Posição marcada em {time}.',{time:clock(audio.currentTime)});
  }
  function setRate(value){
    const rate=Math.min(2,Math.max(0.5,Math.round(value*4)/4));
    audio.playbackRate=rate;audio.preservesPitch=true;speed.value=String(rate);
  }
  function cancelSleep(){
    sleepAt=null;sleepEnd=false;sleepStatus.textContent='';
    if(sleepVolume!==null){audio.volume=sleepVolume;sleepVolume=null;}
    clearInterval(timer);timer=null;
  }
  function tick(){
    if(sleepAt===null)return;
    const left=(sleepAt-Date.now())/1000;
    sleepStatus.textContent=L('Pausa em {time}.',{time:clock(left)});
    if(left<=10&&!audio.paused){
      if(sleepVolume===null)sleepVolume=audio.volume;
      audio.volume=Math.max(0,sleepVolume*Math.max(0,left)/10);
    }
    if(left<=0){const volume=sleepVolume;audio.pause();cancelSleep();if(volume!==null)audio.volume=volume;sleep.value='0';status.textContent=L('Timer para dormir: reprodução pausada.');}
  }
  sleep.onchange=()=>{
    cancelSleep();
    if(sleep.value==='end'){sleepEnd=true;sleepStatus.textContent=L('Pausa no fim da faixa.');return;}
    const minutes=Number(sleep.value);
    if(minutes>0){sleepAt=Date.now()+minutes*60000;timer=setInterval(tick,500);tick();}
  };
  document.getElementById('bookmark').onclick=bookmark;
  document.getElementById('loopA').onclick=markA;
  document.getElementById('loopB').onclick=markB;
  document.getElementById('loopClear').onclick=clearLoop;
  speed.onchange=()=>setRate(Number(speed.value));
  document.getElementById('shortcutsHelp').onclick=event=>{
    help.hidden=!help.hidden;
    event.target.setAttribute('aria-expanded',String(!help.hidden));
    help.replaceChildren(...SHORTCUTS.flatMap(([key,action])=>{
      const term=document.createElement('dt'),detail=document.createElement('dd');
      term.textContent=L(key);detail.textContent=L(action);return [term,detail];
    }));
  };
  hooks.time.push(()=>{
    if(loopA!==null&&loopB!==null&&audio.currentTime>=loopB){audio.currentTime=loopA;}
  });
  hooks.select.push(()=>{clearLoop();setRate(Number(speed.value));});
  hooks.ended.push(()=>{
    if(sleepEnd){cancelSleep();sleep.value='0';status.textContent=L('Timer para dormir: reprodução pausada.');return false;}
    return true;
  });
  audio.addEventListener('loadedmetadata',()=>setRate(Number(speed.value)));

  function typing(target){
    // Campos e controles focados recebem suas próprias teclas (espaço aciona botões).
    const tag=(target&&target.tagName||'').toLowerCase();
    if(['input','textarea','select','button','a'].includes(tag)||(target&&target.isContentEditable))return true;
    return Boolean(target&&target.closest&&target.closest('[role="slider"],[role="combobox"],[role="listbox"],[role="tab"],[role="option"]'));
  }
  function onKey(event){
    if(event.defaultPrevented||event.ctrlKey||event.metaKey||event.altKey||typing(event.target))return;
    if(window.lyricsSyncActive&&window.lyricsSyncActive())return;
    const key=event.key, step=event.shiftKey?30:5;
    const actions={
      ' ':()=>{audio.paused?start():audio.pause();},
      'ArrowRight':()=>{audio.currentTime=Math.min(audio.duration||0,audio.currentTime+step);},
      'ArrowLeft':()=>{audio.currentTime=Math.max(0,audio.currentTime-step);},
      'ArrowUp':()=>{audio.volume=Math.min(1,audio.volume+0.05);},
      'ArrowDown':()=>{audio.volume=Math.max(0,audio.volume-0.05);},
      'n':()=>document.getElementById('next').click(),'p':()=>document.getElementById('previous').click(),
      'm':()=>{audio.muted=!audio.muted;},'b':bookmark,'a':markA,'s':markB,'l':clearLoop,
      '[':()=>setRate(audio.playbackRate-0.25),']':()=>setRate(audio.playbackRate+0.25),
      '?':()=>document.getElementById('shortcutsHelp').click(),
    };
    const action=actions[key.length===1?key.toLowerCase():key];
    if(!action||!tracks.length)return;
    event.preventDefault();
    action();
  }
  document.addEventListener('keydown',onKey);
  // A página do Streamlit tem a mesma origem: atalhos funcionam também fora do player.
  try{window.parent.document.addEventListener('keydown',onKey);}catch(error){}
  window.playerControls={markA,markB,clearLoop,setRate,bookmark,cancelSleep,loop:()=>[loopA,loopB]};
})();
