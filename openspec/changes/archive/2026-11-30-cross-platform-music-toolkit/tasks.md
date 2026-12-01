# Tasks

## 1. Comparação entre origens (track-matching)

- [x] 1.1 Criar comparador puro em `core/track_matching.py` com normalização Unicode/acentos/caixa/pontuação, extração de qualificadores de versão, pontuação 0–100 e classificação forte/revisão/ambíguo/não encontrado; verificar com testes unitários de similaridade e confiança.
- [x] 1.2 Criar o armazenamento de decisões em `core/match_store.py` com fingerprints, origem, candidato, estado confirmado/rejeitado e invalidação por mudança de metadados; verificar com testes de isolamento por conta.
- [x] 1.3 Expor na Biblioteca a revisão de correspondências via `ui/track_matching.py`: candidatos, confiança, conflitos de versão, confirmar/rejeitar/limpar, sem alterar registros originais; verificar com AppTest.
- [x] 1.4 Atualizar idiomas, help, prompts, `SPEC/` e registrar o incremento 1; verificar com testes de i18n e `openspec validate cross-platform-music-toolkit --strict`.

## 2. Prévia e exportação de transferências (playlist-transfer)

- [x] 2.1 Criar o modelo e a geração de planos em `core/transfer_plan.py` restrita à origem/plataforma de destino escolhida, sem criar playlist durante a prévia; verificar com testes de restrição de destino e ausência de efeitos.
- [x] 2.2 Criar o armazenamento de planos e decisões em `core/transfer_store.py` com limites (50 planos, 5.000 entradas) e idempotência por recibo; verificar com testes de limites e reexecução.
- [x] 2.3 Implementar aplicação segura e idempotente em `core/transfer_plan.py`/`core/playlist.py`, com novo campo aditivo `transfer_plan_id`, sem sobrescrever playlists existentes; verificar com testes de duplo clique e destino removido.
- [x] 2.4 Exportar relatórios JSON/CSV e formatos de playlist existentes com posições, estados e motivos seguros para CSV; verificar com testes de escape e formatos.
- [x] 2.5 Expor na aba Playlists a UI de prévia, revisão por posição, aplicação e exportação; verificar com AppTest.
- [x] 2.6 Atualizar idiomas, help, prompts, `SPEC/` e registrar o incremento 2; verificar com testes de i18n e `openspec validate cross-platform-music-toolkit --strict`.

## 3. Tarefas por conta (account-jobs)

- [x] 3.1 Criar o modelo de tarefas em `core/jobs.py` com estados, recibos, staging e relatórios por item; verificar com testes de estado e serialização.
- [x] 3.2 Implementar o executor cooperativo com cancelamento entre itens, sem lock durante espera de rede; verificar com testes de cancelamento e retry sem duplicação.
- [x] 3.3 Implementar retomada após reinício com marcação de interrompida e verificação de entradas; verificar com testes de interrupção.
- [x] 3.4 Expor no painel de tarefas a UI com progresso, falhas, cancelamento e limpeza; verificar com AppTest.
- [x] 3.5 Atualizar idiomas, help, prompts, `SPEC/` e registrar o incremento 3; verificar com testes de i18n e `openspec validate cross-platform-music-toolkit --strict`.

## 4. Enriquecimento com MusicBrainz (metadata-enrichment)

- [x] 4.1 Criar o cliente `core/musicbrainz.py` com User-Agent informativo, rate limiter (mínimo 1,1 s), até três tentativas, Retry-After limitado e cancelamento; verificar com testes de rate limit e erros simulados.
- [x] 4.2 Criar `core/metadata_enrichment.py` com busca de gravações/candidatos por título/artista/ID, seleção de gravação e lançamento, e diff por campo; verificar com testes determinísticos sem rede.
- [x] 4.3 Criar o journal de revisões em `core/metadata_revisions.py` com estado prepared/applied/failed/undone, fingerprints antes/depois e restauro sem sobrescrever edições novas; verificar com testes de undo e conflito.
- [x] 4.4 Implementar UI de busca, propostas, aplicação revisada, undo e falhas em `ui/metadata_enrichment.py`; verificar com AppTest.
- [x] 4.5 Atualizar idiomas, help, prompts, `SPEC/` e registrar o incremento 4; verificar com testes de i18n e `openspec validate cross-platform-music-toolkit --strict`.

## 5. Integração e validação do conjunto

- [x] 5.1 Rodar a suíte de testes completa com a baseline atual e registrar falhas preexistentes separadamente; verificar com comando de teste.
- [x] 5.2 Rodar `compileall`, testes de browser e validação OpenSpec estrita antes de cada commit de incremento; verificar com comandos de build/teste.
- [x] 5.3 Executar os quatro incrementos na ordem com commit completo por funcionalidade (código, testes, docs, i18n, prompts), sem push automático; verificar com `git log` e CI local.
- [x] 5.4 Ao final, validar o change, registrar sessão em `prompts/sessoes/` e seguir o fluxo de archive.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
