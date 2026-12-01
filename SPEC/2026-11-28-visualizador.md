# Visualizador de áudio

Data: 2026-11-28
Pedido: Visualizador de áudio no player atual (espectro e forma de onda)

## Escopo
- Ajuste `visualizer` nas configurações de áudio: Desligado (padrão), Espectro,
  Osciloscópio ou Ambos.
- Canvas no componente do player, ligado a um `AnalyserNode` (FFT 2048) do grafo Web Audio
  existente; desenha em `requestAnimationFrame` só com áudio tocando e a aba visível.
- Espectro: 64 barras em escala logarítmica de frequência. Osciloscópio: forma de onda no
  tempo.
- **Forma de onda da faixa**: picos de toda a faixa (decodificada no navegador, 600
  colunas), desenhados como barra de progresso clicável para posicionar a reprodução.
- Respeita `prefers-reduced-motion` (atualiza a 4 quadros/s).
- Desligado, nenhum `AudioContext` é criado por causa do visualizador.

## Critérios de aceite
- Validação do novo ajuste nos testes de configurações.
- Teste no navegador: canvas desenha (pixels não vazios) e clique na forma de onda move a
  posição.
