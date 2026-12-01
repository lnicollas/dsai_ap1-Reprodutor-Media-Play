# Equalizador, normalização de volume e transição suave

Data: 2026-11-28
Pedido: Equalizador e normalização de volume — Web Audio API no componente: EQ de 5 bandas,
ganho por faixa, crossfade

## Escopo
- Configuração por conta em `audio_settings.json` (`core/audio_settings.py`):
  - `eq`: 5 ganhos em dB, de −12 a +12, para 60 Hz (low shelf), 230 Hz, 910 Hz,
    3,6 kHz (peaking) e 14 kHz (high shelf).
  - Predefinições: Plano, Graves, Vocal, Rock, Pop, Jazz e Clássica.
  - `normalize`: liga a normalização de volume.
  - `fade_seconds`: 0 a 12 s de transição suave entre faixas.
  - Valores inválidos são recusados; arquivo corrompido volta ao padrão sem ser apagado.
- Ganho por faixa (`gain_db`, −12 a +12 dB) salvo na biblioteca e editável na aba
  Tocando Agora.
- Normalização: usa ReplayGain da tag (`REPLAYGAIN_TRACK_GAIN` no FLAC,
  `TXXX:replaygain_track_gain` no ID3) quando existir. Sem tag, o navegador decodifica a
  faixa (`decodeAudioData`), mede o RMS e calcula o ganho para −18 dBFS, limitado a
  ±12 dB e a um pico de 0 dBFS. O ganho final é normalização + ganho manual.
- Componente: o grafo Web Audio (`MediaElementSource → 5 BiquadFilter → Gain → saída`)
  só é criado quando algum ajuste difere do padrão, para não alterar a reprodução padrão.
  O contexto é retomado a cada play.
- Transição: com `fade_seconds > 0`, o volume desce nos últimos N segundos da faixa e
  sobe nos primeiros N da próxima.

## Decisão sobre crossfade
O player usa um único elemento `<audio>` (identidade preservada entre reruns e verificada
nos testes E2E). Sobreposição real exigiria dois elementos alternados e reescreveria a
lógica de fila e de histórico. Implementamos fade-out/fade-in sequencial; a sobreposição
fica fora de escopo.

## Critérios de aceite
- Testes da validação, predefinições, persistência por conta e leitura de ReplayGain.
- O componente recebe `audio_settings` e o `gain_db` de cada faixa.
- Com ajustes padrão, nenhum `AudioContext` é criado (teste no navegador).
