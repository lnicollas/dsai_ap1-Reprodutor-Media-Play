# Conexão Navidrome por conta

Data: 2026-11-30

## Escopo
- Uma conexão por conta em `navidrome/connection.json`, dentro do namespace da conta.
  Nenhum arquivo local é alterado ao salvar, atualizar ou remover a conexão.
- `MEDIA_PLAY_CREDENTIAL_KEY` é obrigatória. A chave Fernet é derivada de
  `sha256(chave)`; o registro guarda apenas domínio, usuário, nonce, fingerprint e
  ciphertext. Sem chave, a gravação é recusada; com chave trocada, a leitura falha
  sem sobrescrever o registro antigo.
- A UI fica em **⚙️ Configurações → Segurança → 🔌 Navidrome**. Testar usa `ping`
  antes de qualquer gravação; salvar exige **Salvar nesta conta** e a confirmação
  **Sim, exigir chave de credenciais**. A senha nunca entra em `session_state`,
  widget com chave, log ou mensagem de erro.
- O cliente Subsonic usa apenas HTTPS público: host resolvido com `getaddrinfo` e
  todos os IPs globais, redirects manuais revalidados (máximo três), parâmetros
  `u/t/s/v/c/f` com salt aleatório, timeout de 10 s, JSON até 2 MB, áudio até
  30 MB e cabeçalhos filtrados na resposta.
- Erros são categorizados e traduzidos, sem URL completa, senha, token ou salt.
  Backups comuns não incluem `navidrome/`; excluir a conta remove a conexão.

## Aceite
- Testes de conexão cobrem isolamento entre contas, chave ausente/trocada,
  atualização sem perda de nonce, remoção, URL inválida e segredo nunca em texto puro.
- Testes de cliente cobrem SSRF (IP literal e DNS privado), porta não padrão,
  redirects para outro host/limite, payload inválido, limite de tamanho,
  autenticação recusada, range e filtragem de cabeçalhos.
- AppTest cobre teste sem gravação, duas confirmações obrigatórias, gravação
  cifrada, remoção e erro de autenticação sem vazar segredo.
- 35 chaves novas semeadas nos 41 catálogos; `test_i18n.py` e extração sem faltas.

## Catálogo, importação e sincronização

Data: 2026-11-30

## Escopo
- `core/subsonic_catalog.py` normaliza respostas tolerantes de `getArtists`,
  `getAlbumList2`, `getAlbum`, `getSearch3`, `getPlaylists` e `getPlaylist`, com
  páginas de no máximo 100 itens e até 20 páginas. Endpoints sem `total` avançam
  somente quando a página volta cheia; nenhum JSON bruto ou URL autenticada é
  guardado no estado da interface.
- `core/navidrome_library.py` importa só registros selecionados, cria ID local
  estável `navidrome:<fingerprint>:<remote_id>` e deduplica por `remote_id`. A
  prévia separa adições, alterações, remoções e conflitos; a aplicação exige
  aprovação por categoria e nunca sobrescreve edição local marcada como conflito.
- Faixas importadas passam a ser reconhecidas como origem e plataforma
  **Navidrome** em filtros, busca avançada e playlists inteligentes. A conexão
  remota nunca é usada para escrever; desconectar preserva faixas, playlists e
  arquivos locais.
- Playlists remotas preservam a ordem; posições sem faixa importada ficam
  pendentes e nunca recebem substituto. Reimportar a mesma playlist reaproveita
  a criada anteriormente.
- A interface expõe os painéis **🔌 Catálogo Navidrome** na Biblioteca e
  **🔌 Playlists Navidrome** em Playlists. Limites de 20 itens por página e
  200 registros por importação/sincronização.

## Aceite
- Testes determinísticos cobrem paginação, campos ausentes, IDs inválidos,
  importação repetida, isolamento por conta, conflito, remoção aprovada e
  playlist com posição pendente.
- AppTests cobrem busca/importação, aplicação de alteração aprovada, playlist
  remota e aviso sem conexão, sem tráfego de rede.
- 24 chaves novas semeadas nos 41 catálogos; help PT/EN atualizado; suíte
  completa com 394 testes OK, `compileall`, `git diff --check`, browser checks
  e validação OpenSpec estrita sem falhas.

## Token de reprodução

Data: 2026-11-30

## Escopo
- `core/navidrome_playback.py` emite tokens com ID aleatório de 32 hex, expiração
  de 5 minutos, ID local da faixa e escopo HMAC-SHA256 derivado de
  `MEDIA_PLAY_CREDENTIAL_KEY`, conta e fingerprint da conexão.
- A assinatura usa `hmac.compare_digest`; o payload é decodificado somente depois
  da validação da assinatura. URL, usuário, senha, salt e token Subsonic nunca
  entram no token entregue ao navegador.
- `validate_audio` aceita apenas `audio/*` ou `application/octet-stream`, respeita
  o limite de 30 MB e devolve somente `content-type`, `content-length`,
  `accept-ranges`, `content-range` e `etag`.

## Aceite
- Testes cobrem ida e volta do token, ausência de segredos/URL no texto, token
  forjado, malformado, expirado, de outra conta e de outra conexão, IDs inválidos,
  chave ausente e filtragem de cabeçalhos/tipo/tamanho de áudio.
- 4 chaves novas semeadas nos 41 catálogos; suíte completa com 399 testes OK.

## Gateway de reprodução

Data: 2026-11-30

## Escopo
- `api/routes_navidrome.py` expõe `POST /navidrome/playback-token` e
  `GET /navidrome/stream/{token}`, ambos com Bearer da conta. O token opaco é
  verificado antes de carregar a conexão, impedindo que outra conta descubra se
  existe vínculo remoto.
- A faixa local precisa ser Navidrome e pertencer à conta/fingerprint da conexão.
  O ID remoto é resolvido no servidor e o cliente Subsonic revalida HTTPS, host
  público, redirects e limites antes de cada requisição.
- `Range` é aceito apenas no formato `bytes=...`, com no máximo 64 caracteres.
  Cabeçalhos permitidos são filtrados novamente; `set-cookie` e detalhes de URL
  nunca chegam ao navegador. Respostas são limitadas a 30 MB.
- `scripts/i18n_extract.py` passou a varrer também `api/`.

## Aceite
- Testes FastAPI cobrem seek com `Range`, cabeçalhos filtrados, ID remoto correto,
  conta diversa, faixa desconhecida, token forjado, intervalo inválido, falha de
  streaming e conexão ausente, sempre com cliente falso determinístico.
- 2 chaves novas semeadas nos 41 catálogos; help PT/EN atualizado; extração com
  0 faltas e suíte focada com 28 testes OK.
