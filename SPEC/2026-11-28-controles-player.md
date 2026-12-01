# Marcadores, loop A-B, velocidade, timer e atalhos

Data: 2026-11-28
Pedido: Marcadores, loop A-B, velocidade, timer para dormir e atalhos de teclado no player

## Escopo
- **Marcadores** por faixa (`bookmarks.json`, até 50 por faixa, com nome opcional):
  criados pelo botão no player ou pela tecla B; listados na aba Tocando Agora com Ir,
  Renomear e Excluir.
- **Loop A-B**: marcar A, marcar B (B > A + 0,5 s) e limpar; ao passar de B volta a A.
- **Velocidade**: 0,5× a 2× (passo 0,25), mantendo o tom; vale para a sessão do player.
- **Timer para dormir**: 5, 10, 15, 30, 45, 60, 90 min ou "fim da faixa"; reduz o volume
  nos últimos 10 s e pausa. Mostra o tempo restante e pode ser cancelado.
- **Atalhos** (com o foco no player ou na página, fora de campos de texto): espaço
  play/pausa, ←/→ ±5 s, Shift+←/→ ±30 s, ↑/↓ volume, N próxima, P anterior, M mudo,
  B marcador, A/S marcar A/B, L limpar loop, `[`/`]` velocidade, `?` ajuda.
- Contagem de escuta do histórico usa tempo real (não conta 2× mais rápido).

## Critérios de aceite
- Testes de marcadores (limites, nomes, isolamento por conta) e do evento do componente.
- Teste no navegador de loop A-B, velocidade e atalhos.
