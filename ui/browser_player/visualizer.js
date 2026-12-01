// Visualizador: espectro e osciloscópio ao vivo, e forma de onda clicável da faixa.
(function(){
  const extras=document.getElementById('extras');
  const panel=document.createElement('div');
  panel.id='visualizer';
  panel.hidden=true;
  panel.innerHTML='<canvas id="live" width="600" height="110" role="img" data-la="Visualizador de áudio"></canvas>'+
    '<canvas id="waveform" width="600" height="56" role="slider" tabindex="0" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0" data-la="Forma de onda da faixa: clique para mudar a posição"></canvas>';
  extras.before(panel);
  const style=document.createElement('style');
  style.textContent='#visualizer canvas{display:block;width:100%;background:#0b1828;border-radius:6px;margin:6px 0}#waveform{cursor:pointer}#waveform:focus-visible{outline:3px solid #fff}';
  document.head.appendChild(style);
  const live=document.getElementById('live');
  const wave=document.getElementById('waveform');
  const reduced=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const peaksCache=new Map();
  let mode='off', lastFrame=0, frame=null, peaks=null;

  function decodeTrack(track){
    // OfflineAudioContext decodifica sem criar um AudioContext tocando.
    if(!peaksCache.has(track.id)){
      const promise=fetch(track.src).then(r=>r.arrayBuffer()).then(data=>new OfflineAudioContext(1,1,44100).decodeAudioData(data)).then(buffer=>{
        const samples=buffer.getChannelData(0), columns=600, step=Math.max(1,Math.floor(samples.length/columns)), result=[];
        for(let c=0;c<columns;c++){
          let peak=0;
          for(let i=c*step;i<Math.min(samples.length,(c+1)*step);i+=8)peak=Math.max(peak,Math.abs(samples[i]));
          result.push(peak);
        }
        const top=Math.max(...result,0.0001);
        return result.map(v=>v/top);
      }).catch(()=>null);
      peaksCache.set(track.id,promise);
    }
    return peaksCache.get(track.id);
  }
  function drawWaveform(){
    const ctx=wave.getContext('2d'), w=wave.width, h=wave.height;
    ctx.clearRect(0,0,w,h);
    const duration=Number.isFinite(audio.duration)&&audio.duration>0?audio.duration:0;
    const progress=duration?audio.currentTime/duration:0;
    wave.setAttribute('aria-valuenow',String(Math.round(progress*100)));
    if(!peaks){ctx.fillStyle='#214767';ctx.fillRect(0,h/2-1,w,2);return;}
    const bar=w/peaks.length;
    peaks.forEach((value,i)=>{
      const height=Math.max(2,value*(h-6));
      ctx.fillStyle=i/peaks.length<=progress?'#00e5ff':'#3d6a8f';
      ctx.fillRect(i*bar,(h-height)/2,Math.max(1,bar-1),height);
    });
    const marks=tracks[index]?.bookmarks||[];
    ctx.fillStyle='#ffd166';
    if(duration)marks.forEach(mark=>ctx.fillRect(mark/duration*w-1,0,2,h));
  }
  function drawLive(){
    const ctx=live.getContext('2d'), w=live.width, h=live.height;
    ctx.clearRect(0,0,w,h);
    const analyser=audioGraph&&audioGraph.analyser;
    if(!analyser)return;
    if(mode==='spectrum'||mode==='both'){
      const data=new Uint8Array(analyser.frequencyBinCount);
      analyser.getByteFrequencyData(data);
      const bars=64, width=w/bars;
      for(let b=0;b<bars;b++){
        // Escala logarítmica: graves ocupam mais barras que agudos.
        const start=Math.floor(Math.pow(data.length,b/bars)), end=Math.max(start+1,Math.floor(Math.pow(data.length,(b+1)/bars)));
        let sum=0;for(let i=start;i<end;i++)sum+=data[i];
        const value=sum/(end-start)/255, height=value*(mode==='both'?h*0.6:h);
        ctx.fillStyle=`hsl(${190+b*1.5},90%,${45+value*25}%)`;
        ctx.fillRect(b*width,h-height,width-1,height);
      }
    }
    if(mode==='oscilloscope'||mode==='both'){
      const data=new Uint8Array(analyser.fftSize);
      analyser.getByteTimeDomainData(data);
      ctx.strokeStyle='#ffffff';ctx.lineWidth=2;ctx.beginPath();
      for(let i=0;i<data.length;i++){
        const x=i/data.length*w, y=(data[i]/255)*(mode==='both'?h*0.4:h);
        if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);
      }
      ctx.stroke();
    }
  }
  function loop(now){
    frame=null;
    if(mode==='off'||document.hidden)return;
    if(!reduced||now-lastFrame>250){lastFrame=now;drawLive();drawWaveform();}
    if(!audio.paused)frame=requestAnimationFrame(loop);
  }
  function wake(){if(mode!=='off'&&!frame)frame=requestAnimationFrame(loop);}
  function loadPeaks(){
    peaks=null;
    const track=tracks[index];
    if(mode!=='off'&&track)decodeTrack(track).then(result=>{if(tracks[index]===track){peaks=result;drawWaveform();}});
  }
  function seekTo(ratio){
    const duration=Number.isFinite(audio.duration)?audio.duration:0;
    if(duration){audio.currentTime=Math.max(0,Math.min(1,ratio))*duration;drawWaveform();}
  }
  wave.addEventListener('click',event=>{const box=wave.getBoundingClientRect();seekTo((event.clientX-box.left)/box.width);});
  wave.addEventListener('keydown',event=>{
    const duration=Number.isFinite(audio.duration)?audio.duration:0;
    if(!duration)return;
    if(event.key==='ArrowRight'||event.key==='ArrowLeft'){
      event.preventDefault();event.stopPropagation();
      seekTo((audio.currentTime+(event.key==='ArrowRight'?5:-5))/duration);
    }
  });
  hooks.render.push(args=>{
    const next=(args.audio_settings&&args.audio_settings.visualizer)||'off';
    if(next===mode)return;
    mode=next;
    panel.hidden=mode==='off';
    live.hidden=mode==='off';
    if(mode!=='off'){ensureGraph();loadPeaks();wake();}
  });
  hooks.select.push(loadPeaks);
  hooks.time.push(()=>{if(mode!=='off'){if(audio.paused)drawWaveform();wake();}});
  audio.addEventListener('play',wake);
  document.addEventListener('visibilitychange',wake);
  window.mediaVisualizer={decodeTrack,drawWaveform,seekTo,mode:()=>mode};
})();
