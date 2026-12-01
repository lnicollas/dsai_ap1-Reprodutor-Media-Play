# Playlists inteligentes v2

Data: 2026-11-28
Pedido: Playlists inteligentes v2 — grupos E/OU e regras pelo histórico

## Escopo
- Definição versão 2: `{"version": 2, "group": {"match": "all|any", "items": [...]}}`,
  em que cada item é uma regra ou outro grupo. Até 3 níveis e 40 regras no total.
- Versão 1 continua válida e é avaliada como um único grupo.
- Novas regras pelo histórico:
  - `plays` (no mínimo / no máximo N reproduções confirmadas);
  - `last_played_days` (tocada nos últimos N dias / sem tocar há pelo menos N dias);
  - `never_played` (Sim/Não).
- `evaluate(definition, library, events)` recebe os eventos do histórico da conta.
- Editor: grupo principal + subgrupos (até 5, cada um com E/OU e suas regras).

## Critérios de aceite
- Testes de validação (profundidade, limites), compatibilidade v1, cada regra nova e
  combinações aninhadas; AppTest do editor com subgrupo.
