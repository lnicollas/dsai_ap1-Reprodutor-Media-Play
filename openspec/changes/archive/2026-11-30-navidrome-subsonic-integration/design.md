# Design

## Context

Ver `proposal.md` para motivação. A base atual já possui namespaces por conta em
`core/user_storage.py`, biblioteca/playlists em JSON (`core/library.py`,
`core/playlist.py`) e validação de URLs externas em `core/sources.py`. Esses
contratos devem ser preservados: nenhum ID existente é reescrito e nenhum arquivo
local é removido ao desconectar.

O app roda em Streamlit e também possui uma API FastAPI opcional (`api/main.py`).
A conexão Navidrome é feita pelo servidor da aplicação, nunca pelo navegador:
credenciais, URL autenticada e token do Subsonic não podem aparecer em HTML,
 logs ou histórico do browser.

O servidor alvo é sempre HTTPS público, escolhido pelo usuário. Isso permite
um validador de rede estrito sem exigir configuração administrativa para
localhost ou IPs privados.

## Goals / Non-Goals

**Goals:**

- Uma conexão Navidrome por conta, com segredo criptografado e recuperável
  somente com chave configurada no ambiente.
- Cliente Subsonic determinístico, com limites de rede, paginação e erros
  seguros, usável tanto pela UI quanto por tarefas.
- Importação explícita de metadados e playlists, com deduplicação e prévia de
  sincronização; nenhuma escrita remota.
- Reprodução autorizada por gateway opaco, com suporte a intervalos de bytes
  quando a API FastAPI estiver disponível.

**Non-Goals:**

- OAuth dos grandes provedores, fingerprint acústico ou transferência automática
  entre plataformas.
- Criar, editar ou excluir playlists/arquivos no servidor Navidrome.
- Aceitar HTTP, domínios privados, IPs literais, redirects inseguros ou URLs com
  usuário/senha embutidos.
- Persistir segredos em backups comuns ou incluí-los em mensagens de erro.

## Decisions

### 1. Credenciais com chave de ambiente e nonce por conta

Adicionar `cryptography` e usar Fernet (AES-CBC + HMAC-SHA256) com chave derivada
de `MEDIA_PLAY_CREDENTIAL_KEY` (`base64.urlsafe_b64encode(sha256(chave).digest())`).
O registro da conexão fica em `navidrome/connection.json` dentro do diretório da
conta e guarda apenas domínio, usuário, nonce, identificador da chave e o segredo
cifrado. A chave nunca é gravada; um fingerprint curto da chave permite detectar
troca sem revelar seu valor.

Sem `MEDIA_PLAY_CREDENTIAL_KEY`, `save_connection` lança erro específico e a UI
explica a configuração necessária. Alterar a chave invalida a leitura: a conexão
falha com erro recuperável e o registro antigo permanece até o usuário removê-lo.
Excluir a conta já remove todo o diretório, portanto remove a conexão. Backups
não incluem `navidrome/`.

Alternativa rejeitada: senha em texto puro ou hash reversível próprio. Fernet é
autenticado, evita alteração silenciosa do ciphertext e não exige serviço externo.

### 2. Validação de rede antes de qualquer credencial

`core/subsonic_client.py` normaliza a URL informada com `urlsplit`, exige
`https`, hostname sem credenciais, porta padrão ou 443, sem fragmento e com
domínio permitido por `core/sources.normalize_external_url`. Antes de abrir a
conexão, `socket.getaddrinfo` resolve o host e todos os endereços devem ser
públicos (`ipaddress.ip_address(...).is_global`). `http.client.HTTPSConnection`
ou `urllib` com `ssl.create_default_context()` validam o certificado.

Redirects são desabilitados; cada `Location` passa pela mesma validação e pelo
mesmo limite máximo de três saltos. Todas as requisições incluem timeout, limite
de bytes lidos e sanitização de mensagens: somente método, caminho lógico e
código HTTP aparecem em erros. O cliente tem funções injetáveis de `opener`
e `resolver` para testes determinísticos.

Alternativa rejeitada: confiar no navegador ou em `requests` com redirects
automáticos; isso permitiria SSRF e vazamento do cabeçalho de autenticação.

### 3. Autenticação Subsonic em parâmetros, nunca em logs

A API Subsonic 1.16.1 usa `u`, `t` (token = `senha + salt`), `s`, `v`, `c`, `f=json`.
O cliente gera salt com `secrets.token_hex(8)`, calcula MD5 exigido pelo protocolo
e monta a URL em memória. O `repr` de qualquer objeto de requisição é oculto e
os testes garantem que senha, token, salt e URL completa não aparecem em erros.
A resposta JSON é limitada a 2 MB e validada antes de virar modelo interno.

Alternativa considerada: Basic Auth. Subsonic aceita, mas Navidrome e clientes
compatíveis usam mais comumente token/salt; manter apenas um caminho reduz
superfície de erro.

### 4. Catálogo imutável na leitura; efeitos locais explícitos

`core/subsonic_catalog.py` converte respostas `getArtists`, `getAlbum`,
`getSearch3`, `getPlaylists` e `getPlaylist` em registros pequenos e normais
(`remote_id`, título, artista, álbum, duração, capa relativa). Paginação usa
`offset`/`size`, com limites de 100 por página e 20 páginas por navegação.

`core/navidrome_library.py` transforma a seleção do usuário em faixas locais com
`id` estável derivado de `navidrome:<connection_fingerprint>:<remote_id>` e
`external_url` vazia; `source` passa a identificar Navidrome sem confundir com
links manuais. Antes de cada inserção, procura o mesmo `remote_id` e reusa o ID
local. A sincronização gera uma prévia com `added`, `changed`, `removed` e
`conflict`; somente itens confirmados são aplicados, sob `serialized` da conta.
Nenhuma chamada de escrita da API Subsonic é implementada.

Alternativa rejeitada: substituir a biblioteca inteira a cada sincronização,
pois apagaria anotações locais e quebraria playlists existentes.

### 5. Stream por token opaco no gateway

`api/routes_navidrome.py` expõe `GET /navidrome/stream/{opaque_token}` com
autenticação Bearer da própria API ou, quando o elemento `<audio>` não pode enviar
cabeçalhos, somente o token opaco. O token contém identificador aleatório de 32 hex,
`exp` de cinco minutos, o `id` local da faixa e scopes derivados da conta/conexão;
ele é assinado com HMAC-SHA256 usando a mesma chave de ambiente e não inclui URL,
usuário nem senha. Um índice opaco no SQLite associa o `jti` à conta e ao fingerprint,
sem gravar segredos, para que a rota restaure o contexto apenas durante a leitura.

O endpoint resolve a conexão da conta autenticada, chama `stream` do Subsonic com
`Range` e devolve uma `Response` limitada filtrando `content-type`,
`content-length`, `accept-ranges`, `content-range` e `etag`. Qualquer redirect é
seguido manualmente pelo cliente e revalidado. A resposta é encerrada se o servidor
devolver tipo diferente de áudio ou exceder 30 MB. `MEDIA_PLAY_CORS_ORIGINS` permite
restringir origens sem credenciais de browser.

`core/navidrome_browser.py` integra as faixas na fila do componente Streamlit. Com
`MEDIA_PLAY_API_BASE_URL` válido (HTTPS de host público com DNS revalidado ou
`http://localhost`/`127.0.0.1`), uma checagem `/health` em cache escolhe o gateway e
o navegador recebe apenas a URL com o token. Sem API, o player busca os bytes
diretamente, limita a 30 MB e exibe um aviso fixo; o seek parcial depende da API.
Nenhuma das duas rotas devolve URL autenticada, usuário, senha, salt ou token do
Subsonic ao browser.

Alternativa rejeitada: devolver a URL autenticada do Navidrome ao componente de
áudio ou exigir Bearer no `<audio>`; o primeiro expõe segredos no histórico e o
segundo impediria a reprodução sem cookies.

### 6. Limites, falhas e observabilidade

Limites por conexão: 10 s de timeout, 2 MB para JSON, 30 MB para prévia de
áudio, 100 itens por página, 200 itens por importação e 20 páginas por sessão.
Erros são categorizados em `config`, `rede`, `autenticacao`, `protocolo` e
`limite`, todos com mensagem traduzível e sem detalhes privados. Testes injetam
respostas e falhas para cobrir cada categoria.

A UI mantém estado em `session_state` somente para paginação e seleção; o
segredo nunca entra em widget, callback ou log. A conexão é testada com `ping`
antes de salvar e novamente antes de cada navegação.

## Risks / Trade-offs

- [Servidor Navidrome em rede privada] → Fora de escopo por decisão do usuário;
  erro explica que apenas HTTPS público é aceito.
- [Chave de ambiente perdida] → Segredo não pode ser lido; UI oferece removê-lo e
  cadastrar nova conexão, sem gravar sobre o registro antigo.
- [DNS rebinding entre validação e conexão] → Revalidar endereço no opener e
  usar o endereço resolvido, não apenas o hostname, antes de enviar credenciais.
- [Catálogo muito grande] → Paginação, limite de páginas e importação só da
  seleção explícita.
- [Faixas grandes travando memória] → Gateway com `Range`; fallback Streamlit
  limitado a 30 MB com aviso.
- [Navidrome não ser compatível com algum campo] → Mapeador tolerante a campos
  ausentes e testes com respostas mínimas da API.
- [Traduções adicionais] → Cada incremento atualiza os 42 catálogos e roda
  `test_i18n.py` antes do commit.

## Migration Plan

1. Adicionar `cryptography` a `requirements.txt`; ambientes sem a chave continuam
   funcionando normalmente, apenas sem conexão persistida.
2. Criar `navidrome/` dentro da conta na primeira vez em que o usuário salvar uma
   conexão; nenhuma migração de library.json/playlists.json é necessária.
3. Registrar faixas importadas com novos IDs prefixados; playlists antigas
   permanecem válidas porque não há reidentificação.
4. Rollback: remover a conexão pela UI apaga somente `navidrome/`; desinstalar a
   dependência após revert do código não deixa dados legados legíveis sem a chave.
