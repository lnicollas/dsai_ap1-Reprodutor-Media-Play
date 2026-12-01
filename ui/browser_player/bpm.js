// Estimativa de BPM da faixa atual: envelope de energia + autocorrelação (60 a 200 BPM).
(function(){
  const asked=new Set();
  function estimate(samples,rate){
    const frame=1024,hop=512,energies=[];
    const limit=Math.min(samples.length,rate*60);
    for(let start=0;start+frame<limit;start+=hop){
      let sum=0;for(let i=start;i<start+frame;i+=2)sum+=samples[i]*samples[i];
      energies.push(Math.sqrt(sum/(frame/2)));
    }
    const onsets=energies.map((value,i)=>i?Math.max(0,value-energies[i-1]):0);
    const mean=onsets.reduce((a,b)=>a+b,0)/Math.max(onsets.length,1);
    const centered=onsets.map(value=>value-mean);
    const perSecond=rate/hop;
    let best=0,bestLag=0;
    for(let bpm=60;bpm<=200;bpm+=0.5){
      const lag=perSecond*60/bpm;
      const whole=Math.floor(lag),part=lag-whole;
      let score=0;
      for(let i=0;i+whole+1<centered.length;i++){
        score+=centered[i]*((1-part)*centered[i+whole]+part*centered[i+whole+1]);
      }
      if(score>best){best=score;bestLag=lag;}
    }
    if(!bestLag)return null;
    let bpm=perSecond*60/bestLag;
    while(bpm<70)bpm*=2;
    while(bpm>180)bpm/=2;
    return Math.round(bpm*10)/10;
  }
  function analyse(){
    const track=tracks[index];
    if(!track||track.bpm||asked.has(track.id)||!window.OfflineAudioContext)return;
    asked.add(track.id);
    fetch(track.src).then(r=>r.arrayBuffer()).then(data=>new OfflineAudioContext(1,1,44100).decodeAudioData(data)).then(buffer=>{
      const bpm=estimate(buffer.getChannelData(0),buffer.sampleRate);
      // Vai junto do próximo evento: dois envios seguidos fariam o Streamlit descartar um deles.
      if(bpm&&tracks[index]===track){track.bpm=bpm;pendingBpm={track_id:track.id,value:bpm};}
    }).catch(()=>{});
  }
  hooks.select.push(()=>setTimeout(analyse,1500));
  window.tempoEstimate={estimate,analyse};
})();
