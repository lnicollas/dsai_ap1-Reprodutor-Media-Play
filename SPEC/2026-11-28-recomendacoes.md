# Recomendações pelo histórico

Data: 2026-11-28
Pedido: Recomendações pelo histórico — "Mais tocadas", "esquecidas há 30 dias" e
"parecidas com", com base no histórico e nas playlists inteligentes

## Escopo
`core/recommendations.py`, funções puras sobre eventos do histórico e biblioteca:
- **Mais tocadas**: contagem por faixa local ainda na biblioteca, desempate pela última
  reprodução mais recente e depois pelo título.
- **Esquecidas**: tocadas antes, mas sem reprodução nos últimos 30 dias (configurável de
  7 a 365), ordenadas pelo total de reproduções. Uma lista separada mostra faixas locais
  **nunca tocadas**.
- **Parecidas com** uma faixa: pontuação explicável
  - mesmo artista +3, mesmo álbum +2, mesmo gênero +2 (valores "Desconhecido" não contam);
  - duração com diferença de até 20% +1;
  - cada playlist manual em comum +1 (máximo 3);
  - cada playlist inteligente em que ambas entram +1 (máximo 3);
  - tocadas em sequência no histórico (até 30 min de intervalo) +1 por ocorrência
    (máximo 3).
  Cada sugestão traz os motivos ("mesmo artista", "na playlist X"…). Pontuação zero não
  é sugerida.
- Página **✨ Descobrir** com as três seções, botões Tocar e Adicionar à fila, e filtro
  de limite.

## Fora de escopo
- Serviços externos, aprendizado de máquina, links externos (não têm áudio local).

## Critérios de aceite
- Testes de cada lista, desempates, janela de dias, motivos e limites de pontuação.
- Teste de interface da página Descobrir (AppTest).
