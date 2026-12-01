"""Browser checks for lyrics highlighting and the optional Web Audio graph."""

from playwright.sync_api import expect

LRC = "[00:00.50]Primeira linha\n[00:01.50]Segunda linha\n[00:25]Final"


def prepare_lyrics(tracks):
    from core.lyrics import save_lyrics
    for track in tracks:
        save_lyrics(track["id"], LRC)


def check_lyrics(frame, audio):
    lyrics = frame.locator('#lyrics')
    expect(lyrics).to_be_visible()
    expect(lyrics.locator('li')).to_have_count(3)
    audio.evaluate('(a) => {a.currentTime=1.6; a.play();}')
    expect(lyrics.locator('li[aria-current="true"]')).to_have_text('Segunda linha')
    audio.evaluate('(a) => {a.currentTime=0.6;}')
    expect(lyrics.locator('li[aria-current="true"]')).to_have_text('Primeira linha')
    # Ajustes padrão não criam AudioContext: a reprodução segue sem Web Audio.
    assert audio.evaluate('() => audioGraph === null')


def _apply_bass_preset(page, audio, attempts=3):
    """Reruns do player podem fechar o dropdown ou descartar um clique; repetir."""
    from browser_flow import choose_rule_option
    ready = expect(page.get_by_test_id('stApp'))
    for attempt in range(attempts):
        choose_rule_option(page, 'eq_preset', 'Graves')
        normalize = page.get_by_role('checkbox', name='Normalizar volume entre faixas')
        if not normalize.is_checked():
            page.get_by_text('Normalizar volume entre faixas', exact=True).click()
        ready.to_have_attribute('data-test-script-state', 'notRunning')
        page.get_by_role('button', name='Aplicar ajustes de áudio').click()
        applied = audio.evaluate('''async () => {
            for(let i=0;i<100 && !(audioGraph && audioGraph.filters[0].gain.value===6 && settings.normalize);i++)
                await new Promise(r=>setTimeout(r,50));
            return Boolean(audioGraph && settings.normalize);
        }''')
        if applied:
            return
    raise AssertionError('Equalizer settings were not applied')


def check_equalizer(page, audio):
    page.get_by_text('🎧 Tocando Agora', exact=True).click()
    page.get_by_text('🎚️ Equalizador e volume').click()
    _apply_bass_preset(page, audio)
    assert audio.evaluate('() => audioGraph !== null && audioGraph.filters.length === 5'), 'Equalizer graph missing'
    assert audio.evaluate('() => audioGraph.filters[0].gain.value === 6 && audioGraph.filters[4].type === "highshelf"')
    audio.evaluate('(a) => {a.currentTime=3; a.play();}')
    page.wait_for_timeout(600)
    state = audio.evaluate('(a) => ({paused:a.paused, time:a.currentTime, context:audioGraph.context.state})')
    assert not state['paused'] and state['time'] > 3.2 and state['context'] == 'running', state
    # Normalização mede a faixa no navegador quando não há ReplayGain na tag.
    audio.evaluate('''async () => {
        for(let i=0;i<60 && !loudness.get(tracks[index].id);i++) await new Promise(r=>setTimeout(r,50));
    }''')
    assert audio.evaluate('() => loudness.get(tracks[index].id) > 0'), 'Loudness was not measured'


def _wait(audio, condition, attempts=100):
    return audio.evaluate(f'''async () => {{
        for(let i=0;i<{attempts} && !({condition});i++) await new Promise(r=>setTimeout(r,50));
        return Boolean({condition});
    }}''')


def check_visualizer(page, audio):
    from browser_flow import choose_rule_option
    # Reruns do player podem fechar o dropdown ou descartar o clique em Aplicar.
    for _ in range(3):
        choose_rule_option(page, 'visualizer_mode', 'Ambos')
        expect(page.get_by_test_id('stApp')).to_have_attribute('data-test-script-state', 'notRunning')
        page.get_by_role('button', name='Aplicar ajustes de áudio').click()
        if _wait(audio, "mediaVisualizer.mode()==='both'"):
            break
    else:
        raise AssertionError('Visualizer was not enabled')
    audio.evaluate('(a) => a.play()')
    drawn = '''(() => {
        const c=document.getElementById('live'), d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
        for(let i=3;i<d.length;i+=4) if(d[i]) return true; return false; })()'''
    assert _wait(audio, drawn), 'Spectrum canvas stayed empty'
    box = audio.evaluate('''() => {const r=document.getElementById('waveform').getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height};}''')
    frame = page.frame_locator('iframe[src*="media_play_browser"]')
    frame.locator('#waveform').click(position={'x': box['w'] * 0.5, 'y': box['h'] / 2})
    position = audio.evaluate('(a) => a.currentTime / a.duration')
    assert 0.4 < position < 0.6, position


def check_player_controls(page, frame, audio):
    audio.evaluate('(a) => {a.currentTime=1;}')
    frame.get_by_role('button', name='Marcar A', exact=True).click()
    audio.evaluate('(a) => {a.currentTime=2.5;}')
    frame.get_by_role('button', name='Marcar B', exact=True).click()
    assert audio.evaluate('() => playerControls.loop()[1] > playerControls.loop()[0]')
    audio.evaluate('(a) => {a.currentTime=2.3; a.play();}')
    page.wait_for_timeout(700)
    assert audio.evaluate('(a) => a.currentTime >= 1 && a.currentTime < 2.6'), 'A-B loop did not jump back'
    frame.get_by_role('button', name='Limpar loop', exact=True).click()
    frame.get_by_label('Velocidade').select_option('1.5')
    assert audio.evaluate('(a) => a.playbackRate === 1.5')
    frame.locator('#status').click()
    muted = audio.evaluate('(a) => a.muted')
    frame.locator('body').press('m')
    assert audio.evaluate('(a) => a.muted') != muted, 'Keyboard shortcut M did not toggle mute'
    frame.locator('body').press('m')
    frame.get_by_label('Velocidade').select_option('1')
    frame.get_by_role('button', name='Marcar posição', exact=True).click()
    assert _wait(audio, '(tracks[index].bookmarks||[]).length > 0'), 'Bookmark did not reach the server'


def check_lyrics_sync(page, frame, audio):
    page.get_by_text('✍️ Editar e sincronizar letra').click()
    page.get_by_role('button', name='🎯 Sincronizar no player').click()
    expect(frame.locator('#lyricsSync')).to_be_visible()
    audio.evaluate('(a) => {a.currentTime=0.2; a.play();}')
    for _ in range(3):
        page.wait_for_timeout(150)
        frame.get_by_role('button', name='Marcar linha (Enter)').click()
    frame.get_by_role('button', name='Concluir', exact=True).click()
    expect(frame.locator('#lyricsSync')).to_be_hidden()
    assert _wait(audio, "tracks[index].lyrics && tracks[index].lyrics.lines.length===3 && tracks[index].lyrics.lines[2].time < 20"), "Synced lyrics were not saved"


def check_bpm(audio):
    # Pulsos a 120 BPM gerados no navegador: a estimativa deve ficar perto de 120.
    bpm = audio.evaluate('''() => {
        const rate=22050, samples=new Float32Array(rate*20);
        for(let beat=0; beat<40; beat++){
            const start=Math.floor(beat*rate*0.5);
            for(let i=0;i<800;i++) samples[start+i]=Math.sin(i/3)*Math.exp(-i/200);
        }
        return tempoEstimate.estimate(samples, rate);
    }''')
    assert bpm and abs(bpm - 120) <= 2, bpm


def check_karaoke(frame, audio):
    frame.get_by_role('button', name='🎤 Karaokê').click()
    expect(frame.locator('#karaoke')).to_be_visible()
    audio.evaluate('(a) => {a.currentTime=1.6;}')
    expect(frame.locator('#kCurrent')).not_to_be_empty()
    frame.locator('#kClose').press('Escape')
    expect(frame.locator('#karaoke')).to_be_hidden()
