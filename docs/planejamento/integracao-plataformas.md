# Plano de integração das plataformas musicais

## 1. Objetivo

Levar o Media Play de "reconhecer links" para "integrar catálogos e bibliotecas
read-only" das plataformas que oferecem API, preservando as regras atuais:

- nenhuma reprodução de áudio protegido por DRM;
- nenhuma escrita remota em playlists ou bibliotecas;
- nenhum scraping, engenharia reversa ou token obtido fora do fluxo oficial;
- nenhuma credencial em browser, log, backup ou URL pública;
- testes de CI sempre determinísticos, com transporte falso.

O alvo de ~100k linhas funcionais deve vir de **comportamento real**: mais
provedores, mais capacidades, mais estados de erro, mais importação, mais testes
de contrato e mais integração com biblioteca, playlists e API. Não contar
documentação, traduções, wrappers duplicados, código morto ou arquivos gerados.

## 2. Realidade por plataforma

| Plataforma | Catálogo público | Conta/OAuth | Biblioteca do usuário | Playback no app | Nível viável |
|---|---|---|---|---|---|
| Spotify | Sim, Web API | Sim, Authorization Code + PKCE | Curtidas e playlists via API | Apenas SDK/Web Playback; áudio bruto bloqueado | Catálogo + biblioteca |
| YouTube | Sim, Data API v3 com API key | Sim, OAuth para dados privados | Playlists via OAuth | IFrame oficial; sem áudio bruto | Catálogo + biblioteca |
| YouTube Music | Sem API oficial separada | Não | Não | Link oficial | Apenas link |
| Apple Music | Sim, MusicKit/API | Developer token + Music User Token | Biblioteca e playlists | MusicKit; áudio protegido | Catálogo + biblioteca |
| Deezer | Sim, API pública | Sim, OAuth | Playlists e favoritos | Prévia oficial de 30 s; áudio completo exige parceria | Catálogo + biblioteca + prévia |
| SoundCloud | API com cadastro/aprovação de app | OAuth quando aprovado | Playlists e curtidas | Widget oficial; stream bruto protegido | Catálogo + biblioteca + widget |
| Tidal | Portal de desenvolvedores com aprovação | OAuth/parceria | Depende da aprovação | Áudio protegido | Catálogo se aprovado; senão link |
| Amazon Music | Sem API pública de catálogo | Não | Não | Link oficial | Apenas link |

Consequências:

- **Não é possível** integrar reprodução real das 8 plataformas no app. Isso
  exigiria SDKs proprietários, DRM e contratos comerciais.
- **É possível** integrar catálogo, metadados, bibliotecas e playlists read-only
  em Spotify, YouTube, Apple Music, Deezer e, com aprovação, SoundCloud/Tidal.
- YouTube Music, Amazon Music e Tidal sem aprovação permanecem como links
  inteligentes com metadados manuais e abertura oficial.
- Toda validação "live" depende de credenciais fornecidas pelo operador. Sem
  elas, a entrega é validada com fakes e declarada como tal.

## 3. Arquitetura alvo

Novo pacote `core/providers/`, sem dependências de produção novas:

```text
core/providers/
  __init__.py          exporta registry e contratos públicos
  base.py              enums, dataclasses e ProviderAdapter (ABC)
  errors.py            taxonomia de erros seguros e retryable
  normalize.py         texto, datas, durações, URLs e mídia
  registry.py          descritores estáticos das 8 plataformas
  transport.py         HTTP HTTPS, allowlist, redirects, limites, retry
  ratelimit.py         token bucket e orçamento por provedor/conta
  cache.py             cache SQLite com ETag/TTL/eviction
  oauth.py             PKCE, state, exchange, refresh, revoke
  credentials.py       credenciais cifradas por conta/provedor
  pagination.py        cursores, offsets, dedupe e limites
  mapping.py           RemoteTrack -> registro da biblioteca local
```

Cada adaptador concreto fica em `core/providers/<provider>.py` e implementa
somente as capacidades declaradas no descritor. O registry nunca anuncia uma
capacidade que o adaptador não implementa.

Contratos centrais:

```python
class Capability(str, Enum):
    CATALOG_SEARCH = "catalog_search"
    TRACK_LOOKUP = "track_lookup"
    ALBUM_LOOKUP = "album_lookup"
    ARTIST_LOOKUP = "artist_lookup"
    PLAYLIST_READ = "playlist_read"
    USER_LIBRARY_READ = "user_library_read"
    PREVIEW_PLAYBACK = "preview_playback"
    DEEP_LINK = "deep_link"

@dataclass(frozen=True)
class RemoteTrack:
    provider: str
    remote_id: str
    title: str
    artists: tuple[str, ...]
    album: str | None
    duration_ms: int | None
    isrc: str | None
    release_date: str | None
    artwork_url: str | None
    web_url: str
    preview_url: str | None
    explicit: bool | None
    disc_number: int | None
    track_number: int | None
```

O adaptador expõe métodos pequenos e testáveis:

```python
class ProviderAdapter(ABC):
    descriptor: ProviderDescriptor
    def search_tracks(self, query: str, limit: int = 20) -> RemotePage[RemoteTrack]: ...
    def get_track(self, remote_id: str) -> RemoteTrack: ...
    def list_album_tracks(self, remote_id: str) -> RemotePage[RemoteTrack]: ...
    def list_playlists(self) -> RemotePage[RemotePlaylist]: ...
    def get_playlist(self, remote_id: str) -> RemotePlaylist: ...
```

Métodos de capacidade ausente devem lançar `UnsupportedCapability`, nunca
devolver dados inventados.

## 4. Fases de implementação

Cada fase é um change OpenSpec independente, com proposal/design/specs/tasks
próprios. A ordem abaixo minimiza retrabalho: primeiro o núcleo reutilizável,
depois os adaptadores, depois os fluxos de produto.

| # | Change | Entrega principal | App (linhas) | Testes (linhas) | Total |
|---|---|---|---:|---:|---:|
| 1 | `platform-provider-core` | Contratos, registry, HTTP, OAuth, credenciais, cache, rate limit | 4.5k–6k | 6k–8k | 10.5k–14k |
| 2 | `provider-deezer` | Primeiro adaptador real, catálogo público e prévia oficial | 2.5k–3.5k | 3.5k–5k | 6k–8.5k |
| 3 | `provider-spotify` | Catálogo, PKCE, curtidas e playlists read-only | 3.5k–4.5k | 4.5k–6k | 8k–10.5k |
| 4 | `provider-youtube` | Data API, quota, playlists e deep links | 3k–4k | 4k–5.5k | 7k–9.5k |
| 5 | `provider-apple-music` | Developer token ES256, catálogo e biblioteca | 3k–4k | 4k–5.5k | 7k–9.5k |
| 6 | `provider-soundcloud-tidal` | Adaptadores condicionais, widget/link fallback | 4k–5.5k | 4.5k–6k | 8.5k–11.5k |
| 7 | `provider-import-hub` | Prévia, conflitos, merge, rollback e proveniência | 4k–5.5k | 5k–6.5k | 9k–12k |
| 8 | `provider-unified-search` | Busca federada, ranking, dedupe e facetas | 3k–4k | 3.5k–5k | 6.5k–9k |
| 9 | `provider-library-sync` | Sync read-only agendado, snapshots, diff e jobs | 3.5k–5k | 4.5k–6k | 8k–11k |
| 10 | `provider-api-sdk` | REST, OpenAPI, paginação, ETag e cliente | 3.5k–4.5k | 3.5k–5k | 7k–9.5k |
| 11 | `provider-observability` | Saúde, quota, auditoria e support bundle | 2.5k–3.5k | 2.5k–3.5k | 5k–7k |
| 12 | `provider-link-intelligence` | Tidal/Amazon/YouTube Music, oEmbed oficial e deep links | 2k–3k | 2k–3k | 4k–6k |

Total planejado: **84k–114k** linhas funcionais, somadas às ~18k atuais. A faixa
permite escolher seletivamente sem precisar de padding.

### Fase 1 — `platform-provider-core`

Escopo:

- Contratos imutáveis, enums e ABC dos adaptadores.
- Registry com descritores das 8 plataformas e nível de suporte honesto.
- HTTP estrito com allowlist de hosts, redirects manuais, timeout, limite de
  bytes, retry com backoff e respeito a `Retry-After`.
- Token bucket por provedor/conta e orçamento diário opcional.
- Cache SQLite por conta, com ETag/Last-Modified, TTL e eviction.
- OAuth PKCE, state de uso único, exchange, refresh com rotação e revoke.
- Credenciais cifradas por conta/provedor usando a chave já existente.
- Normalização de texto, datas, durações, URLs e mídia.
- Harness de contrato reutilizável por todos os adaptadores.

Gate: suíte completa verde, nenhum segredo em disco/teste, adapter falso passa
no contrato, registry recusa capacidade não implementada.

### Fase 2 — `provider-deezer`

Por que primeiro: API pública, sem credencial obrigatória, permite validar o
núcleo de ponta a ponta com o menor risco jurídico e operacional.

Escopo: busca de faixas/álbuns/artistas/playlists, paginação, normalização,
prévia oficial de 30 s quando retornada pela API, UI de busca e importação de
metadados, cache e testes com fixtures reais sanitizadas.

Gate: busca e importação funcionam sem conta; prévia só toca URL oficial HTTPS;
nenhum download ou persistência de áudio.

### Fase 3 — `provider-spotify`

Escopo: Client Credentials para catálogo, Authorization Code + PKCE para
curtidas/playlists, refresh/revoke, importação read-only, UI de conexão,
mapeamento para faixas locais e links. Playback permanece deep link/SDK oficial.

Gate: token nunca chega ao browser; desconectar apaga credenciais; importação
não escreve nada no Spotify.

### Fase 4 — `provider-youtube`

Escopo: Data API v3 com API key para busca, OAuth para playlists privadas,
contador de quota por operação, tratamento de `quotaExceeded`, dedupe de vídeos,
deep link e importação read-only. YouTube Music continua link-only.

Gate: quota esgotada degrada sem quebrar a UI; nenhum áudio bruto é baixado.

### Fase 5 — `provider-apple-music`

Escopo: developer token ES256 assinado localmente, Music User Token, catálogo,
biblioteca e playlists read-only, renovação e revogação. Playback via MusicKit
oficial ou deep link, nunca áudio bruto.

Gate: token de developer nunca é persistido; expiração é tratada; biblioteca de
outra conta não é acessível.

### Fase 6 — `provider-soundcloud-tidal`

Escopo: adaptadores condicionais. SoundCloud com OAuth quando o app for
aprovado; Tidal somente com aprovação de parceiro. Sem aprovação, o descritor
declara `LINK_ONLY` e a UI usa deep link/metadados manuais. Widget oficial do
SoundCloud quando permitido.

Gate: o app funciona integralmente sem essas credenciais; nenhuma capacidade é
anunciada sem aprovação verificada.

### Fase 7 — `provider-import-hub`

Escopo: prévia de importação, resolução de conflitos, dedupe por ISRC/URL/
fingerprint, merge de metadados, rollback, proveniência e idempotência. Uma
importação repetida não duplica faixas nem playlists.

Gate: prévia obrigatória, aplicação transacional, rollback testado e nenhuma
escrita remota.

### Fase 8 — `provider-unified-search`

Escopo: busca federada local + Navidrome + provedores conectados, ranking
explicável, dedupe entre origens, facetas por plataforma, paginação e limites
por provedor. Resultado parcial quando um provedor falha.

Gate: falha de um provedor não derruba a busca; ranking e dedupe têm testes
determinísticos; nenhum resultado é apresentado como reproduzível se não for.

### Fase 9 — `provider-library-sync`

Escopo: sincronização read-only agendada, snapshots, diff, tombstones,
resolução de conflitos e jobs com progresso/retry. Nunca apaga dados locais sem
confirmação.

Gate: sync repetido é idempotente; snapshot permite diff e restauração local;
falha de rede mantém o último estado bom.

### Fase 10 — `provider-api-sdk`

Escopo: endpoints REST para conexões, busca, importação e sync; OpenAPI completo;
paginação por cursor; ETag; idempotency key; cliente Python mínimo; testes
FastAPI.

Gate: OpenAPI válido, respostas paginadas, nenhum segredo em payload/log e
isolamento por conta.

### Fase 11 — `provider-observability`

Escopo: saúde por provedor, quota, latência, erros, auditoria de conexões,
support bundle sem segredos e feature flags de rollout.

Gate: bundle não contém tokens; métricas não identificam conteúdo privado;
auditoria é append-only.

### Fase 12 — `provider-link-intelligence`

Escopo: Tidal, Amazon Music e YouTube Music como links enriquecidos: canonical
URL, deep link, metadados manuais, oEmbed apenas quando oficial e permitido,
sem scraping. Reutiliza a biblioteca e as playlists existentes.

Gate: nenhuma requisição a host não oficial; links inválidos continuam
recusados; abertura é sempre no navegador do usuário.

## 5. Estratégia de testes

- **Fixtures sanitizadas** por provedor: respostas JSON reais sem tokens, IDs
  privados ou dados pessoais. Nunca incluir Authorization, cookies ou query
  strings assinadas.
- **Transporte falso** injetado em todos os testes; CI não acessa a internet.
- **Testes de contrato** reutilizados por todos os adaptadores: paginação,
  campos ausentes, tipos inesperados, limites, erro de autenticação, 429, 5xx,
  timeout, payload gigante e URL não permitida.
- **Testes de segurança**: token fora de `repr`, logs e HTML; redirect para host
  não permitido; cache não cruza contas; state OAuth é de uso único; backup não
  inclui `providers/`; chave trocada falha sem sobrescrever.
- **Property tests** com Hypothesis para normalização, PKCE, paginação e
  parsing de datas/durações.
- **Live smoke manual** somente com credenciais do operador e sempre registrado
  como manual; nunca como validação de CI.

## 6. Protocolo de execução com baixo custo de contexto

Para cada change, o agente implementador deve:

1. Ler apenas `proposal.md`, `design.md`, os specs do change, `tasks.md` e os
   arquivos listados em "Touch".
2. Implementar em lotes de um módulo + seus testes; rodar o teste alvo antes de
   seguir.
3. Não redescobrir arquitetura, não varrer o repositório inteiro e não criar
   módulos fora do plano sem registrar a decisão.
4. Usar os contratos e fixtures existentes; não duplicar helpers de teste.
5. Fechar o change somente com: testes alvo, suíte completa, `compileall`,
   `git diff --check`, i18n, varredura de segredos e OpenSpec estrito.
6. Arquivar e commitar um change por vez; push somente sob pedido explícito.

O `tasks.md` é a unidade de execução. Cada tarefa deve nomear arquivos, funções
públicas, casos de teste e comando de verificação. Se uma tarefa não puder ser
verificada sem rede ou credencial, ela deve dizer isso explicitamente.

Template de prompt para o agente implementador:

```text
Implemente o change OpenSpec <id>.
Leia somente: proposal.md, design.md, specs/, tasks.md e os arquivos citados
em cada tarefa. Não redescubra a arquitetura nem varra o repositório inteiro.
Execute uma tarefa por vez, começando pelos testes do módulo, e rode o teste
alvo antes de avançar. Não adicione dependências, playback protegido, escrita
remota, scraping ou padding. Ao final, rode os gates do tasks.md e relate
apenas resultados verificados.
```

## 7. Sequência recomendada

1. `platform-provider-core`
2. `provider-deezer`
3. `provider-spotify`
4. `provider-import-hub`
5. `provider-youtube`
6. `provider-apple-music`
7. `provider-unified-search`
8. `provider-library-sync`
9. `provider-api-sdk`
10. `provider-observability`
11. `provider-soundcloud-tidal`
12. `provider-link-intelligence`

A ordem coloca valor visível cedo (Deezer + Spotify + importação), consolida o
fluxo de produto antes de ampliar provedores e deixa os casos condicionais por
último, quando o núcleo já estiver estável.

## 8. Riscos e mitigação

| Risco | Mitigação |
|---|---|
| API muda ou fecha acesso | Descritor versionado, adapter isolado, fallback link-only |
| Credencial vaza | Cifra por conta, redaction, testes de segredo, backup sem `providers/` |
| Quota/rate limit derruba a UI | Token bucket, cache, circuit breaker, resultado parcial |
| Importação duplica dados | Prévia, idempotência, dedupe e rollback |
| Modelo implementador "inventa" capacidade | Registry declara suporte; contrato rejeita capacidade ausente |
| Testes viram padding | Contrato + comportamento observável; revisão de linhas por feature |
| Validação live impossível no CI | Fakes determinísticos; smoke manual separado e declarado |

## 9. Métricas de progresso

- Linhas funcionais de app e testes, excluindo docs/traduções.
- Número de capacidades reais por provedor (não apenas descritores).
- Cobertura dos testes de contrato por adaptador.
- Taxa de sucesso de importação/sync e idempotência.
- Zero segredos encontrados em varreduras e backups.
- Changes arquivados com todas as tarefas verificadas.
