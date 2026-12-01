# Proposal

## Why

O app já organiza arquivos e links de diversas plataformas, mas o importador atual escolhe a primeira correspondência por nome e não permite revisar ambiguidades ou planejar transferências. Um fluxo de correspondência explicável, transferência revisada, tarefas acompanháveis e enriquecimento opcional aproxima o produto de um hub musical sem depender inicialmente de contas de serviços pagos.

## What Changes

- Entregar quatro incrementos, nesta ordem, com um commit completo por funcionalidade: correspondência entre origens; prévia/exportação de transferências; painel de tarefas; sugestões MusicBrainz com revisão e desfazer.
- Comparar faixas locais e links da conta, mostrar candidatos, confiança, diferenças de versão e decisões manuais, sem mesclar ou apagar arquivos automaticamente.
- Planejar transferências de playlists para registros da biblioteca em uma origem/plataforma escolhida, resolver ambiguidades, criar playlist local revisada e exportar resultados e pendências.
- Executar importações de áudio e preparação de planos em tarefas acompanháveis com progresso, cancelamento cooperativo, relatórios, retomada explícita e isolamento por conta.
- Buscar metadados e capas somente por solicitação, com limites de rede, prévia por campo, aplicação confirmada e desfazer protegido contra alterações posteriores.
- Reutilizar os formatos de playlist, editor de tags verificado, autenticação, traduções, histórico e player existentes.
- Fora desta etapa: OAuth de plataformas, escrita em playlists remotas, Navidrome/Subsonic, colaboração, novo frontend, armazenamento externo e garantia de execução após reinício do Community Cloud.
- Não adotar contagem de linhas como critério de aceite nem acrescentar código morto, traduções artificiais ou cópias para atingir 100k.

## Capabilities

### New Capabilities

- `track-matching`: candidatos explicáveis, confiança, conflitos de identidade e decisões revisadas entre origens.
- `playlist-transfer`: planejamento, revisão, exportação e aplicação idempotente de transferências para a biblioteca da conta.
- `account-jobs`: execução e acompanhamento seguro de tarefas de importação e análise, com cancelamento, erros e retomada.
- `metadata-enrichment`: busca MusicBrainz/arte de capa, propostas revisadas, aplicação e desfazer.

### Modified Capabilities

Nenhuma especificação principal publicada existe em `openspec/specs/`. Contratos anteriores estão em `SPEC/` e nas mudanças concluídas; preservar seus comportamentos e acrescentar os novos fluxos sem reescrever aquele histórico.

## Impact

- Módulos novos em `core/` e `ui/`, integrados a `app.py`; extensão aditiva de registros com identificadores opcionais, sem substituir IDs locais.
- Reuso de `core/playlist_io.py`, `core/playlist.py`, `core/tag_editor.py`, `core/user_storage.py` e testes de conta existentes.
- Dados novos por conta para decisões, planos, tarefas e revisões; nenhuma migração automática de arquivos reais.
- MusicBrainz e Cover Art Archive como consultas opcionais; sem envio de áudio, credenciais de plataformas ou agendamento periódico.
- Especificações complementares em `SPEC/`, documentação de ajuda, catálogos de idiomas, testes unitários/propriedade/AppTest/Chromium e registros em `prompts.md` e `prompts/sessoes/`.
- CI existente continua obrigatório. A API REST de referência não passa a ser um backend público nesta etapa.
