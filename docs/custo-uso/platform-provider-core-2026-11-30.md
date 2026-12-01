# Custo de uso medido — `platform-provider-core` (2026-11-30)

## Escopo
- Repositório: `dsai_ap2-Reprodutor-Media-Play` (`origin https://github.com/IcsPingu/dsai_ap2-Reprodutor-Media-Play.git`)
- Branch de trabalho atual (no momento do relatório): `main`
- Commits de referência já publicados (histórico):
  - `29ef86f` Implementar contratos, registry, paginação e mapeamento de provedores
  - `6a24560` Adicionar núcleo de provedores e planejamento de integração
- Janela considerada para este relatório: trabalho realizado nesta sessão/fluxo em torno de `platform-provider-core` (inclui alterações locais não commitadas listadas em `git status` no momento da geração), com foco em:
  - Base OAuth/credenciais/transporte/cache/rate-limit/http client (`core/providers/*`)
  - Contrato de adaptadores (`tests/providers/contract.py`, `tests/providers/test_contract.py`)
  - Suites de teste adicionais em `tests/providers/*` e fixtures em `tests/providers/fixtures/*`
  - Ajustes em `openspec/changes/platform-provider-core/tasks.md`

> Observação: este relatório **não** inclui trabalho de terceiros (colega) até que seja entregue e integrado.

## Ambiente / modelo (do agente nesta sessão)
- Harness: OpenCode (agente)
- Modelo relatado no ambiente: **Big Pickle** (Provider: `opencode`, Model ID: `big-pickle`) — conforme contexto do sistema na sessão.
- Ferramentas: uso de shell, leitura/escrita/edição de arquivos, execução de testes via `.venv\Scripts\python.exe`.

## Método de medição
**Estado atual:** não há telemetria automática de tokens/custo versionada neste repositório (não foram encontrados arquivos dedicados de medição de custo no código, além de referências não relacionadas em `SPEC/2026-11-27-custo-automatico-sessoes.md` e docs de componentes Streamlit).

Por isso, este documento registra:
1. **Medição automática (se existir):** *não disponível* nesta árvore de trabalho no momento do relatório.
2. **Estimativa documentada (opcional):** pode ser preenchida abaixo caso o operador exporte métricas do cliente OpenCode (tokens de prompt/completion, contagem de chamadas, custo faturado), anexando fonte (screenshot/log exportado) em anexo fora do repo ou link interno.

### Template de preenchimento (quando houver dados)
| Item | Valor | Fonte |
|------|-------|-------|
| Período (início–fim) | — | — |
| Modelo(s) | Big Pickle (`opencode/big-pickle`) | env da sessão |
| Nº de interações / turnos (aprox.) | — | export do cliente |
| Tokens de entrada (prompt) | — | export do cliente |
| Tokens de saída (completion) | — | export do cliente |
| Tokens de reasoning (se aplicável) | — | export do cliente |
| Custo estimado (moeda) | — | tabela de preços do provedor / cliente |
| Observações | — | — |

## Custos indiretos (não-token, para contexto)
- Execução local de testes: `unittest` em `tests/providers/*` (tempo de CPU local; sem custo de API de provedores externos, pois suíte usa fakes/injeção). Não mensurado em valor monetário neste relatório.
- Uso de rede: apenas operações git remotas padrão (`fetch/status/log` na preparação) — desprezível para este escopo.

## Limitações
- Sem números de tokens/custo do provedor do modelo nesta medição automática.
- Trabalhos em paralelo de outro colaborador não estão incluídos.
- Alterações locais podem ainda ser reorganizadas antes do commit/PR final.

## Próximos passos sugeridos (para fechar o item “custo de uso medido”)
1. Exportar métricas da sessão OpenCode (se o cliente oferecer) e preencher a tabela acima.
2. Anexar o arquivo exportado (ou hash/resumo) como evidência no PR, referenciando este documento.
3. Se houver custo financeiro de APIs de terceiros no futuro, criar seção separada “Custos de APIs externas”.
