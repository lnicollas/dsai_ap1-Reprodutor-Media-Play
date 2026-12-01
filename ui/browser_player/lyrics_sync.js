// Sincronizador de letras: marca o tempo de cada linha enquanto a música toca.
(function(){
  const extras=document.getElementById('extras');
  const panel=document.createElement('section');
  panel.id='lyricsSync';
  panel.hidden=true;
  panel.setAttribute('aria-label','Sincronizar letra');
  panel.dataset.la='Sincronizar letra';
  panel.innerHTML='<strong data-l="Sincronizar letra">Sincronizar letra</strong>'+
    '<p id="syncLine" aria-live="polite"></p><p id="syncProgress"></p>'+
    '<button id="syncMark" type="button" data-l="Marcar linha (Enter)">Marcar linha (Enter)</button>'+
    '<button id="syncUndo" type="button" data-l="Voltar linha">Voltar linha</button>'+
    '<button id="syncDone" type="button" data-l="Concluir">Concluir</button>'+
    '<button id="syncCancel" type="button" data-l="Cancelar">Cancelar</button>';
  extras.before(panel);
  const style=document.createElement('style');
  style.textContent='#lyricsSync{border:1px solid #76baff;border-radius:6px;padding:8px;margin:8px 0}#syncLine{font-size:1.2em;font-weight:700;min-height:1.4em}';
  document.head.appendChild(style);
  const line=document.getElementById('syncLine');
  const progress=document.getElementById('syncProgress');
  let job=null, stamps=[], done=null;
  window.pendingSync=null;

  function show(){
    if(!job)return;
    const next=job.lines[stamps.length];
    line.textContent=next===undefined?L('Todas as linhas marcadas. Clique em Concluir.'):(next||'♪');
    progress.textContent=L('{done} de {total} linhas',{done:stamps.length,total:job.lines.length});
    document.getElementById('syncUndo').disabled=!stamps.length;
    document.getElementById('syncMark').disabled=stamps.length>=job.lines.length;
  }
  function mark(){if(job&&stamps.length<job.lines.length){stamps.push(Math.round((audio.currentTime||0)*100)/100);show();}}
  function undo(){if(stamps.length){stamps.pop();show();}}
  function finish(kind){
    if(!job)return;
    // O resultado segue em todos os eventos até o servidor confirmar (job sai dos args):
    // dois envios seguidos fariam o Streamlit descartar o primeiro.
    window.pendingSync={token:job.token,track_id:job.track_id,stamps:kind==='lyrics_sync'?stamps:null,cancel:kind!=='lyrics_sync'};
    done=job.token;
    report(currentState(),kind,{lyrics_sync:window.pendingSync});
    job=null;stamps=[];panel.hidden=true;
  }
  document.getElementById('syncMark').onclick=mark;
  document.getElementById('syncUndo').onclick=undo;
  document.getElementById('syncDone').onclick=()=>finish('lyrics_sync');
  document.getElementById('syncCancel').onclick=()=>finish('lyrics_sync_cancel');
  function onKey(event){
    if(!job||event.ctrlKey||event.metaKey||event.altKey)return;
    const tag=(event.target&&event.target.tagName||'').toLowerCase();
    if(tag==='input'||tag==='textarea')return;
    if(event.key==='Enter'||event.key===' '){event.preventDefault();mark();}
    else if(event.key==='Backspace'){event.preventDefault();undo();}
  }
  document.addEventListener('keydown',onKey);
  try{window.parent.document.addEventListener('keydown',onKey);}catch(error){}
  hooks.render.push(args=>{
    const request=args.lyrics_sync;
    if(!request){window.pendingSync=null;if(job){job=null;stamps=[];panel.hidden=true;}return;}
    if(request.token===done||(job&&job.token===request.token))return;
    job=request;stamps=[];panel.hidden=false;show();
  });
  window.lyricsSyncActive=()=>Boolean(job);
  window.lyricsSync={mark,undo,finish,stamps:()=>stamps};
})();
