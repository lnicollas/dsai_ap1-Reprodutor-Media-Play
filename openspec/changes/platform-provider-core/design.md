# Design

## Context

O app já possui contas com namespace em `core/user_storage.py`, criptografia
Fernet derivada de `MEDIA_PLAY_CREDENTIAL_KEY` em `core/navidrome_config.py`,
validação de URLs externas em `core/sources.py` e uma API FastAPI opcional. Esta
mudança cria a fundação dos provedores sem conectar nenhum serviço real.

O objetivo é permitir que os próximos changes implementem adaptadores pequenos,
com comportamento consistente e sem repetir decisões de segurança. A fundação
precisa ser testável sem rede, sem credenciais e sem UI.

As plataformas têm capacidades desiguais. O registry deve declarar somente o que
é realmente possível: catálogo público, biblioteca autenticada, prévia oficial,
widget oficial ou deep link. Reprodução de áudio protegido continua fora do
escopo.

## Goals / Non-Goals

**Goals:**

- Contratos imutáveis e um ABC que recuse capacidades não implementadas.
- Registry com as oito plataformas e status de acesso honesto.
- Transporte HTTPS com allowlist, redirects manuais, limites, retry e backoff.
- Rate limit e orçamento por provedor/conta, com relógio injetável.
- Cache SQLite por conta com validadores HTTP, TTL e eviction.
- OAuth PKCE com state de uso único, refresh com rotação e revoke.
- Credenciais cifradas por conta/provedor, sem segredo em `repr`, logs ou backups.
- Normalização e mapeamento para o formato de faixa externa da biblioteca.
- Harness de contrato reutilizável e fixtures determinísticas.

**Non-Goals:**

- Implementar Spotify, Deezer, YouTube, Apple Music, SoundCloud, Tidal ou Amazon.
- Criar telas, rotas de callback, jobs, importação ou sincronização.
- Reproduzir áudio de plataformas, contornar DRM ou baixar streams.
- Escrever playlists, curtidas ou qualquer dado no serviço remoto.
- Adicionar dependências de produção além das já existentes.
- Fazer chamadas de rede na suíte automatizada.

## Decisions

### 1. Pacote `core/providers/` com contratos explícitos

Criar um pacote isolado, sem importar Streamlit, Pygame ou API. O núcleo expõe:

- `base.py`: `Capability`, `AuthMode`, `SupportLevel`, `AccessStatus`,
  `RemoteTrack`, `RemoteAlbum`, `RemoteArtist`, `RemotePlaylist`, `RemotePage`,
  `ProviderDescriptor` e `ProviderAdapter`.
- `registry.py`: instâncias imutáveis dos oito descritores.
- `errors.py`: `ProviderError` e subclasses com código, mensagem traduzível,
  `retryable` e `http_status`.
- Módulos de transporte, credenciais, OAuth, cache, rate limit e normalização.

`ProviderAdapter` declara métodos de leitura. A implementação padrão de cada
método verifica se a capacidade está no descritor; se não estiver, lança
`UnsupportedCapability`. Assim, nenhum adaptador pode devolver dados inventados
para uma capacidade não anunciada.

Dataclasses são `frozen=True` e usam `tuple` para listas, evitando mutação
acidental entre cache, UI e biblioteca. Campos opcionais usam `None`, nunca
strings vazias ambíguas.

Alternativa rejeitada: um dicionário flexível por provedor. Ele facilitaria
adaptadores, mas impediria testes de contrato e espalharia validação.

### 2. Registry honesto, sem promessa de playback

Cada descritor contém:

```python
ProviderDescriptor(
    id="spotify",
    name="Spotify",
    support=SupportLevel.USER_LIBRARY,
    access=AccessStatus.APP_REGISTRATION,
    auth_modes=(AuthMode.OAUTH_PKCE,),
    capabilities=(Capability.CATALOG_SEARCH, ...),
    api_hosts=("api.spotify.com",),
    auth_hosts=("accounts.spotify.com",),
    rate_per_minute=60,
    page_size=50,
    docs_url="https://developer.spotify.com/documentation/web-api",
)
```

`support` descreve o nível máximo que a plataforma permite; `capabilities`
descreve somente o que um adaptador realmente implementa. Nesta mudança nenhum
adaptador é conectado, então todos os descritores começam com
`capabilities=()` e `enabled == False`. As capacidades máximas planejadas
ficam registradas no roadmap, não no descritor, para que a UI nunca anuncie
leitura, biblioteca ou reprodução antes de existir código verificado.

| Provedor | Suporte máximo | Acesso | Capacidades habilitadas |
|---|---|---|---|
| Spotify | `USER_LIBRARY` | `APP_REGISTRATION` | nenhuma |
| YouTube | `USER_LIBRARY` | `APP_REGISTRATION` | nenhuma |
| YouTube Music | `LINK_ONLY` | `NO_PUBLIC_API` | nenhuma |
| Apple Music | `USER_LIBRARY` | `APP_REGISTRATION` | nenhuma |
| Deezer | `USER_LIBRARY` | `APP_REGISTRATION` | nenhuma |
| SoundCloud | `CATALOG` | `APP_REGISTRATION` | nenhuma |
| Tidal | `LINK_ONLY` | `PARTNER_APPROVAL` | nenhuma |
| Amazon Music | `LINK_ONLY` | `NO_PUBLIC_API` | nenhuma |

O registry valida invariantes: `LINK_ONLY` só pode declarar `DEEP_LINK`;
`NO_PUBLIC_API` e `PARTNER_APPROVAL` exigem `LINK_ONLY`; somente `USER_LIBRARY`
pode declarar `USER_LIBRARY_READ`; hosts são domínios DNS minúsculos, sem
esquema, porta ou caminho; ids são únicos. Capacidades vazias são válidas
enquanto o adaptador correspondente não existe.

Um change de adaptador habilita capacidades apenas depois de implementar e
validar o método; Tidal e SoundCloud continuam sem capacidades até aprovação
comercial explícita. Isso evita que a UI ofereça uma conexão que falhará por
falta de contrato ou de código.

### 3. Transporte estrito e determinístico

`transport.py` usa `urllib` com `ssl.create_default_context()`. Antes de cada
requisição:

- exigir HTTPS, porta 443 e ausência de userinfo, fragmento ou host vazio;
- exigir hostname exatamente na allowlist do descritor;
- resolver DNS e recusar qualquer endereço não global;
- limitar URL, headers, corpo e resposta;
- usar timeout por requisição e limite total de redirects.

Redirects são manuais (`HTTPRedirectHandler` que devolve `None`): cada
`Location` passa pela mesma validação e pela allowlist. Isso impede que uma API
autenticada redirecione para um host arbitrário.

Retry aplica-se somente a `GET` idempotente e a falhas de rede/timeout. Códigos
429, 500, 502, 503 e 504 são tentados até três vezes, com backoff exponencial e
jitter. `Retry-After` em segundos ou HTTP date é respeitado e limitado a 60 s.
`POST` de OAuth não é repetido automaticamente.

O transporte recebe `opener`, `resolver`, `clock`, `sleep` e `random` injetáveis.
Testes usam um opener falso; produção usa o opener real. Nenhum teste acessa a
internet.

Alternativa rejeitada: `requests`/`httpx` como dependência de produção. O
`urllib` já cobre HTTPS, headers, timeout e streaming; adicionar dependência não
traria benefício proporcional nesta fase.

### 4. Rate limit e cache separados por conta

`ratelimit.py` implementa token bucket em memória com taxa e burst do descritor.
`acquire()` espera no máximo 2 s; acima disso lança `RateLimited` com
`retry_after`. O relógio e o sleep são injetáveis.

O orçamento diário opcional fica em `providers/cache.sqlite`, tabela
`budgets(provider, day, used)`. A operação é atômica (`INSERT ... ON CONFLICT DO
UPDATE ... RETURNING`) e o limite é configurável por ambiente. Sem configuração,
o orçamento fica desativado e somente o token bucket age.

`cache.py` usa SQLite no diretório da conta (`scoped_path`), com tabela
`http_cache(key, provider, etag, last_modified, status, body, expires_at,
created_at, accessed_at, size)`. A chave é SHA-256 de método, URL e headers
relevantes. Somente `GET` é cacheável. O namespace é o arquivo da conta; nenhum
cache cruza contas.

TTL padrão: 300 s para catálogo, 60 s para listas de biblioteca. Entrada máxima:
1 MB; total máximo: 50 MB; eviction LRU por `accessed_at`. Respostas com
`Cache-Control: no-store` não são gravadas. `ETag` e `Last-Modified` são enviados
em revalidação; `304` reaproveita o corpo.

### 5. OAuth PKCE com state de uso único

`oauth.py` implementa funções puras e um store de state:

- `create_pkce()` gera verifier de 64 caracteres URL-safe e challenge S256.
- `authorization_url()` usa endpoints fixos do descritor, `client_id` público,
  `redirect_uri` configurado no servidor, escopos normalizados e `state`.
- `save_state()` grava em `providers/oauth_state.json`, dentro do namespace da
  conta, somente o hash SHA-256 do state, o provider, o verifier cifrado e
  `expires_at` (10 min).
- `consume_state()` valida com `hmac.compare_digest`, remove o registro antes de
  devolver o verifier e recusa reutilização, expiração ou outra conta.
- `exchange_code()`, `refresh_token()` e `revoke_token()` usam o transporte
  injetado e endpoints allowlisted.

Refresh com rotação: se a resposta trouxer novo `refresh_token`, ele substitui o
anterior atomicamente; se não trouxer, o anterior é mantido. Tokens expirados são
renovados com margem de 60 s. Falha de refresh marca a credencial como
`reauth_required` e não apaga o registro silenciosamente.

`redirect_uri` vem de `MEDIA_PLAY_PROVIDER_REDIRECT_URI` e precisa ser HTTPS
pública ou `http://localhost`/`127.0.0.1` em desenvolvimento. Nunca é aceita da
query string ou do formulário.

### 6. Credenciais cifradas e redigidas

Criar `core/secret_key.py` como fonte única da chave:

```python
KEY_ENV = "MEDIA_PLAY_CREDENTIAL_KEY"
MIN_KEY_LENGTH = 16

def key_material() -> str: ...
def fernet() -> Fernet: ...
def key_fingerprint() -> str: ...
```

`core/navidrome_config.py` passa a delegar a derivação, mantendo as mensagens e o
formato atuais. Testes existentes do Navidrome precisam continuar passando sem
alteração de comportamento.

`credentials.py` grava `providers/credentials/<provider>.json` com:

```json
{
  "provider": "spotify",
  "auth_mode": "oauth_pkce",
  "account_label": "user@example.com",
  "key_fingerprint": "....",
  "nonce": "....",
  "ciphertext": "....",
  "updated_at": "...."
}
```

O payload cifrado contém access token, refresh token, expiração, escopos e
metadados públicos. O arquivo externo nunca contém tokens em texto. `repr` e
`__str__` mostram apenas provedor, modo, rótulo e fingerprint.

Sem `MEDIA_PLAY_CREDENTIAL_KEY`, salvar e ler falham com erro seguro. Chave
trocada falha sem sobrescrever o registro. Desconectar apaga o arquivo. Backups
continuam usando allowlist e, portanto, não incluem `providers/`.

### 7. Normalização e mapeamento para a biblioteca

`normalize.py` centraliza:

- NFC, `html.unescape`, remoção de controles, colapso de espaços e truncamento;
- artistas como `tuple[str, ...]`, aceitando string, lista ou dicionário;
- duração em milissegundos, aceitando segundos, string `mm:ss` e floats;
- datas `YYYY`, `YYYY-MM` e `YYYY-MM-DD`, sem inventar dia/mês;
- URLs de mídia HTTPS públicas, sem userinfo, IP privado ou host local;
- ids remotos como string não vazia, sem espaços ou controles.

`mapping.py` converte `RemoteTrack` em um registro compatível com
`core/library.add_external_track`, usando ID estável
`ext_<sha256(provider:remote_id)>`, `source_type="external"`, `platform` do
descritor, `external_url` web, duração em segundos e capa padrão quando não
houver arte. O mapeamento é puro e não grava nada.

Alternativa rejeitada: gravar direto na biblioteca nesta fase. Isso acoplaria o
núcleo a `user_storage` e impediria testar adaptadores sem conta.

### 8. Contrato reutilizável e fixtures

`tests/providers/contract.py` oferece `assert_provider_contract(adapter)` e um
adaptador falso de referência. O contrato verifica:

- `adapter.descriptor` é o mesmo objeto do registry;
- toda capacidade declarada tem método utilizável;
- capacidade não declarada lança `UnsupportedCapability`;
- busca respeita `limit`, página e dedupe;
- campos remotos são normalizados e URLs são seguras;
- erros são `ProviderError`, com mensagem sem token/URL autenticada;
- `repr` de credenciais e tokens não contém segredo.

Cada adaptador futuro reutiliza o mesmo contrato. Fixtures ficam em
`tests/providers/fixtures/<provider>/` e são JSON sanitizados, sem headers de
autorização, cookies ou query strings assinadas.

## Risks / Trade-offs

| Risco | Mitigação |
|---|---|
| Allowlist bloquear CDN legítima | URLs de mídia passam por validação pública separada; hosts de API ficam estritos |
| Cache servir dado de outra conta | Arquivo SQLite dentro do diretório da conta; teste de isolamento |
| Refresh token perdido em falha | Escrita atômica e rotação somente após resposta válida |
| OAuth state reutilizado | Hash, TTL, consumo único e vínculo com conta/provider |
| Retry duplicar operação | Somente GET; POST OAuth não é repetido |
| Registry prometer demais | Invariantes + contrato + status de acesso explícito |
| Refatoração da chave quebrar Navidrome | Testes existentes e delegação com mensagens idênticas |

## Migration Plan

1. Criar `core/secret_key.py` e refatorar `core/navidrome_config.py` para delegar.
2. Rodar os testes existentes do Navidrome antes de seguir.
3. Adicionar o pacote `core/providers/` sem alterar rotas ou telas.
4. Adicionar testes e fixtures.
5. Validar suíte completa, `compileall`, i18n, segredos e OpenSpec estrito.

Não há migração de dados: nenhum arquivo existente é reescrito e nenhum diretório
`providers/` é criado até a primeira conexão real.

## Open Questions

Nenhuma bloqueante. Limites exatos de quota por provedor serão definidos nos
changes dos adaptadores, com valores conservadores e configuráveis.
