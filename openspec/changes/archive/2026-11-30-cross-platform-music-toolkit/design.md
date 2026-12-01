# Design

## Context

Base investigada: `bb5ad6d`. Ver motivação e limites em `proposal.md`.

- `core/playlist_io.py` já interpreta M3U/PLS/JSON, limita arquivos a 1 MB/5.000 entradas e exporta nomes em vez de caminhos privados. Seu `match_entries` usa `setdefault` e escolhe o primeiro ID para nomes iguais; não substituir silenciosamente esse contrato, pois `core/library_import.py` e testes existentes dependem dele.
- `core/library_cleanup.py` encontra duplicatas por conteúdo, URL e metadados locais. O novo comparador trata equivalência entre origens, não elimina registros nem substitui aquela ferramenta.
- `core/library.py` guarda faixas em JSON da conta; IDs dependem de caminho ou URL. `core/playlist.py` preserva IDs únicos nas playlists manuais. Não reidentificar faixas nem alterar esse formato para suportar repetições.
- `core/tag_editor.py` já tem validação e escrita verificada de tags, mas sua cópia anterior é temporária e não oferece desfazer depois de uma aplicação bem-sucedida.
- `core/user_storage.py` oferece namespace de conta, `ContextVar`, `RLock` reentrante e JSON atômico. Não há trabalhador de tarefas ou garantia de disco durável.
- `core/backup.py` restaura uma lista estrita de arquivos. Não inserir automaticamente tarefas ativas ou cópias temporárias no backup.
- `tests/test_i18n.py` exige cobertura de todas as chaves em todos os catálogos e preservação dos placeholders. Apenas marcar textos com `t()` não basta.

## Goals / Non-Goals

**Goals:**
- Quatro funcionalidades completas e separáveis, com UI Streamlit real e testes de isolamento.
- Reusar contratos existentes sem introduzir dependências de OAuth, banco externo ou frontend novo.
- Separar cálculo, revisão e aplicação para que cancelamento ou ambiguidade não causem alterações silenciosas.

**Non-Goals:**
- Provar identidade acústica por fingerprint, acessar áudio de plataformas ou executar escrita remota.
- Reescrever importadores anteriores, player, API REST de referência ou todo o armazenamento.
- Executar indefinidamente em segundo plano após queda do servidor ou perda do disco.

## Decisions

### 1. Sequência e fronteiras de commits

1. `feat: compara músicas entre origens com revisão de correspondências`
2. `feat: adiciona prévia e exportação de transferências de playlists`
3. `feat: acompanha importações e análises em tarefas por conta`
4. `feat: sugere metadados MusicBrainz com revisão e desfazer`

Cada commit inclui código, testes, documentação, catálogos afetados e registro da sessão. O primeiro também carrega este planejamento; não criar commit separado apenas para inflar a quantidade. Não usar um commit de funcionalidade incompleta ou somente mocks. A autorização cobre commits locais, não um novo push automático. Os itens 5–7 da conversa serão mudanças futuras: dependem de servidor/provedor real e decisões de armazenamento.

### 2. Comparador puro e evidências versionadas

Criar `core/track_matching.py` e `core/match_store.py`. Normalizar Unicode, acentos, caixa, pontuação e espaços sem modificar valores originais; extrair qualificadores de versão antes da normalização. Tratar valores padrão como desconhecidos, não como evidência positiva.

Aceitar identificadores opcionais validados em `identifiers`: ISRC e MusicBrainz recording UUID. Nunca substituir `id`. URL canônica igual é evidência de mesmo item; ISRC/MBID iguais são evidências fortes de gravação, não licença para ignorar conflitos. Identificadores contraditórios, versões ao vivo/remix/acústica/remasterizada diferentes ou diferença de duração superior a `max(10 s, 5%)` bloqueiam sugestão forte.

Ranking determinístico, com desempate por ID apenas para apresentação:
- URL igual: 100; identificador de gravação igual: 98, salvo conflito.
- Sem ID: similaridade de título 55%, artista 30%, álbum 5% e duração 10%, com ausência contribuindo zero. Usar `difflib.SequenceMatcher(autojunk=False)` em textos limitados, sem modelo remoto.
- Forte: pelo menos 92, margem de 10 pontos e identidade exata ou título/artista exatos com duração conhecida dentro de 2 s, sem conflitos.
- Empate ou margem menor que 10: ambíguo; entre 60 e o limiar forte: revisão; abaixo de 60: não encontrado. Um título sem artista/ID nunca é forte.

Indexar IDs, URLs, títulos normalizados e tokens de artista; limitar o conjunto fuzzy a 200 candidatos por entrada, retornar cinco. Limitar a análise a 5.000 entradas e 50.000 destinos, sem produto cartesiano irrestrito. Mostrar quando o conjunto foi limitado; não declarar ausência exaustiva por corte de candidatos.

Decisões confirmadas/rejeitadas ficam em `matching.json` da conta, com versão, fingerprints dos metadados relevantes, origem e ID candidato. Sem agrupamentos transitivos implícitos. Se o fingerprint mudar, invalidar a reutilização. UI em `ui/track_matching.py`, acessível na Biblioteca, útil independentemente de transferência.

Alternativa rejeitada: reutilizar o primeiro resultado do importador ou agrupar automaticamente por nome; isso esconderia homônimos e diferenças de gravação.

### 3. Transferência é um plano revisado, não uma operação em provedor

Criar `core/transfer_plan.py`, `core/transfer_store.py` e `ui/transfer.py`, acessíveis em Playlists. Reusar parsers e exportadores existentes sem alterar o importador legado. Origens: playlist manual, resultado atual de uma inteligente ou arquivo aceito. Destino: arquivos locais ou uma plataforma com registros existentes na conta. Rádio não é uma gravação transferível nesta etapa.

Salvar `transfers/<uuid>.json`: versão, nome, destino, entradas por posição, evidências, candidatos, seleção/ignoradas, fingerprints e recibo de aplicação. Limites: 50 planos por conta, 5.000 entradas por plano e os limites do parser; informar como remover planos antes de aceitar mais.

Preservar posições repetidas no plano e no relatório. Ao aplicar, consolidar IDs repetidos pela primeira ocorrência e avisar; manter a regra atual de playlists manuais. Entradas não encontradas precisam de confirmação explícita de omissão. Relatórios JSON/CSV incluem motivo e origem, mas não caminhos internos; escapar células CSV iniciadas por caracteres de fórmula.

Criar a playlist em uma única gravação de `playlists.json`, com campo aditivo `transfer_plan_id`. Sob lock da conta, revalidar decisões e procurar esse recibo antes da escrita. Se o processo cair entre a gravação da playlist e a atualização do plano, a próxima tentativa encontra a playlist por esse campo e reconcilia o recibo, sem duplicar. Não sobrescrever playlists por nome.

Alternativa rejeitada: criar uma playlist vazia e acrescentar itens em várias escritas, pois uma falha deixaria um resultado parcial sem recibo.

### 4. Tarefas limitadas ao processo, estado persistido na conta

Criar `core/jobs.py`, `core/job_handlers.py` e `ui/jobs.py`. Executor compartilhado do processo com no máximo dois trabalhadores e uma tarefa ativa por conta. Handlers fixos: importar lote de áudio, preparar plano de transferência e, no quarto incremento, consulta de enriquecimento. Não aceitar funções, código ou caminhos arbitrários enviados pelo cliente.

Modelo: `queued`, `running`, `cancel_requested`, `cancelled`, `succeeded`, `completed_with_errors`, `failed`, `interrupted`. Guardar metadados e recibos em `jobs/<uuid>/job.json`, entradas em subdiretório da mesma tarefa e relatórios por item. UUIDs e nomes de arquivos são validados; todo acesso começa pela conta autenticada atual.

O trabalhador captura a identidade autenticada no envio, estabelece seu próprio `select_user` e limpa o contexto ao terminar. Nunca usar APIs Streamlit no trabalhador. Recusar novas operações se a conta tiver sido excluída. Lock da conta protege transições e efeitos locais; não manter lock durante espera de rede. UI usa fragmento de atualização apenas no painel de tarefas, sem envolver ou remontar o player.

Uploads em tarefas são opcionais, com até 200 arquivos e 200 MB somados por tarefa; staging total limitado a 1 GB por conta. Preservar o caminho síncrono já existente e seus contratos. Reutilizar `import_uploaded_files` por item e hashes de conteúdo. Recibos guardam identificadores/fingerprints dos efeitos; em retomada, reconciliar o registro existente antes de reexecutar uma importação.

Cancelamento é cooperativo entre itens, não encerramento de thread. Um arquivo já sendo gravado termina antes da próxima verificação. Itens confirmados não são revertidos. Preparação de planos escreve um resultado final atômico; cancelá-la antes da finalização não publica um plano parcial.

Usar identificador de processo/execução no registro do trabalho. Ao detectar ausência de trabalhador após reinício, marcar interrompido; retomada explícita verifica entradas e recibos. Remover uma tarefa encerrada só remove staging/relatórios. Tarefas ativas não entram no backup/restauração de conta nesta etapa; informar isso na ajuda.

Alternativa rejeitada: uma fila externa ou execução durável em outro serviço, incompatível com o limite atual de infraestrutura.

### 5. Enriquecimento opcional e limitado

Criar `core/musicbrainz.py`, `core/metadata_enrichment.py` e `ui/metadata_enrichment.py`, integrados ao editor/Biblioteca e às tarefas. Fazer busca de gravações por título/artista ou identificador, com consulta escapada e até dez candidatos; álbum/ano/capa dependem do lançamento escolhido.

Campos propostos iniciais: título, artista, álbum, artista do álbum e ano, mais identificadores/procedência aditivos no JSON. Não inventar gênero ou número de faixa quando a fonte não fornece evidência. Usuário escolhe cada campo; não aplicar valores ausentes sobre dados preenchidos.

Rede: endpoints HTTPS fixos de MusicBrainz e Cover Art Archive; imagens somente de URLs da resposta para o lançamento selecionado, em hosts aprovados do arquivo de capas/Internet Archive. Revalidar HTTPS, credenciais ausentes, portas, hosts e IPs públicos a cada redirect; máximo três redirects, timeout de 10 s, JSON de até 2 MB, imagem de até 10 MB e limites de pixels do Pillow. Nenhuma URL arbitrária fornecida no formulário.

Rate limiter compartilhado do processo com intervalo mínimo de 1,1 s para MusicBrainz, incluindo tentativas. Até três tentativas para erros transitórios/429/503, respeitando `Retry-After` limitado a 30 s e cancelamento; demais erros não entram em loop. Isso não substitui um limitador coordenado caso futuramente existam vários processos/IPs compartilhados.

User-Agent informativo, por exemplo `MediaPlay/<versao> (https://github.com/IcsPingu/dsai_ap2-Reprodutor-Media-Play)`, sem identidade privada do usuário. Cache de 24 h por conta, com no máximo 200 buscas e limpeza explícita; não repetir consultas periodicamente. Mostrar MusicBrainz como fonte e link da entidade; respeitar ausência ou indisponibilidade de capas.

Referência consultada: https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting — um request/s por IP em média e User-Agent com versão e contato. Não apresentar uma resposta simulada como validação ao vivo.

### 6. Aplicação e desfazer precisam de journal próprio

Reusar `validate_tags`, `write_verified` e utilitários de imagem existentes, acrescentando `core/metadata_revisions.py`. Uma revisão em `metadata_revisions/<uuid>/` guarda estado anterior dos campos afetados, capa anterior ou sua ausência, identificadores/procedência e cópia exata do arquivo local quando necessário.

Guardar fingerprints antes/depois do arquivo, campos alterados e capa. Sob lock, revalidar que o alvo pertence à conta e ainda corresponde à prévia. Estados do journal: prepared/applied/failed/undone. Antes de iniciar escrita, garantir espaço/cópia anterior; no máximo dez revisões e 1 GB de cópias por conta. Ao atingir o limite, pedir limpeza explícita, não descartar silenciosamente a capacidade de desfazer.

Se qualquer fase da aplicação falhar, restaurar os componentes alterados e registrar a falha. Reconciliação de journal incompleto não pode inferir sucesso nem sobrescrever edições novas; expor recuperação explícita. Desfazer revalida o fingerprint posterior, restaura os bytes e presença/ausência exata dos campos afetados, sem restaurar toda a biblioteca sobre outras faixas/favoritos. Para links, não tocar em arquivo de áudio. Repetir desfazer de revisão concluída é operação sem novo efeito.

Alternativa rejeitada: desfazer com uma atualização de texto vazia usando `edit_track`, pois a função existente ignora valores vazios e não restaura ausência de tags.

### 7. Compatibilidade, idiomas e evidências

Não mudar IDs, filas, histórico de escuta, backups antigos ou o formato dos arquivos de playlist. Novos dados são criados somente por ações explícitas; não executar migração destrutiva ao abrir o app. Dados temporários novos são removíveis por sua UI e continuam sob a pasta da conta, portanto a exclusão de conta os remove.

Todos os textos novos usam `t()`/`N_()` e os catálogos suportados recebem somente as chaves novas, com traduções reais e placeholders preservados. Reusar textos existentes quando apropriado, sem enfraquecer `test_i18n` ou copiar português para fingir cobertura.

Cada incremento entrega testes unitários, propriedade quando útil, AppTest e fluxo Chromium com conta/storages temporários. Cobrir correção, isolamento, stale-state, limites, cancelamento e falhas injetadas, não apenas renderização. Preservar testes/CI do colega, cobertura nova de 70% e duplicação máxima de 5%. Testes de rede são simulados deterministicamente; uma consulta real, se executada, é relatada separadamente e nunca requisito para CI.

## Risks / Trade-offs

- [Metadados não provam equivalência de gravação] → Explicações, margem de confiança e decisão explícita para versões conflitantes.
- [Comparação grande custa CPU] → Índices, limites, corte visível de candidatos e execução por itens no terceiro incremento.
- [Resultados ficam desatualizados] → Fingerprints e revalidação antes de confirmar, aplicar ou desfazer.
- [Queda entre dois arquivos JSON] → Recibo dentro do efeito principal e reconciliação, em vez de confiar só no status da tarefa.
- [Disco temporário e cópias para desfazer] → Limites, limpeza explícita e aviso de ausência de durabilidade.
- [Cotas compartilhadas de MusicBrainz] → Rate limiter do processo e aviso de limite em instalações multiprocesso.
- [Muitos idiomas aumentam o trabalho] → Traduções por incremento com os testes existentes; não declarar todos os idiomas completos sem verificar.

## Migration Plan

1. A base local foi atualizada por fast-forward para `bb5ad6d`, sem alterar dados reais.
2. Antes de cada implementação, atualizar a baseline de testes com dependências do projeto e registrar falhas preexistentes separadamente.
3. Acrescentar dados/identificadores apenas quando a funcionalidade for utilizada; manter compatibilidade dos registros legados.
4. Verificar cada commit completo antes de iniciar o próximo; não fazer push automaticamente.
5. Em rollback, restaurar código e backup de dados como conjunto se a versão anterior não entender dados novos. Não apagar planos, revisões ou mídia como efeito colateral de downgrade.
