# Custo automático das sessões do agente

Data: 2026-11-27
Pedido: pegue o custo automatico

## Contexto
A rubrica exige tokens ou custo registrados em 100% das sessões de `prompts/sessoes/`.
Preencher à mão (copiando o `/cost`) é fácil de esquecer.

## Escopo e decisões
- Script `scripts/session_cost.py` lê as transcrições do Claude Code
  (`~/.claude/projects/<caminho do projeto com não alfanuméricos trocados por ->/**/*.jsonl`,
  incluindo subagentes) e soma o uso de tokens das respostas de um dia.
- Cada resposta aparece em várias linhas (uma por bloco de conteúdo): deduplicar por
  `message.id`, com `requestId` como alternativa.
- O dia é calculado no fuso de São Paulo, o mesmo do histórico de reprodução.
- Tokens separados em entrada, saída, escrita de cache de 5 min, escrita de cache de 1 h e
  leitura de cache. Escrita sem detalhamento de TTL conta como 5 min.
- Custo em US$ pela tabela de preços por milhão de tokens da Anthropic (API direta):

  | Modelo | Entrada | Saída | Cache 5 min | Cache 1 h | Leitura |
  |---|---|---|---|---|---|
  | claude-opus-5-5 | 4 | 20 | 5 | 8 | 0,20 |
  | claude-sonnet-5-5 | 2 | 10 | 2,50 | 4 | 0,10 |
  | claude-haiku-5-5 | 0,10 | 0,50 | 0,125 | 0,20 | 0,01 |
  | claude-fable-5-2 | 8 | 40 | 10 | 16 | 0,20 |

  Modelos fora da tabela aparecem com tokens e custo "n/d", sem inventar preço.
- `--write` substitui a seção `## Custo` de `prompts/sessoes/AAAA-MM-DD.md` (cria o arquivo
  com cabeçalho mínimo se não existir), sem tocar no restante do texto.
- Hook `Stop` do Claude Code em `.claude/settings.json` roda o script ao fim de cada
  resposta, mantendo o custo do dia sempre atualizado.

## Limitações
- O valor é uma estimativa pelo preço de tabela da API; assinaturas e planos podem cobrar
  de outra forma.
- Só lê transcrições do Claude Code; sessões de outros agentes (ex.: Codex) seguem
  registradas à mão.

## Critérios de aceite
- Testes unitários cobrem deduplicação, filtro por dia, cálculo de custo, modelo sem preço
  e substituição da seção `## Custo`.
- `python scripts/session_cost.py --date 2026-11-27 --write` atualiza a sessão do dia.
