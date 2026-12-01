# Tasks

## 1. Base compartilhada

- [x] 1.1 Criar `core/secret_key.py` com `KEY_ENV`, `MIN_KEY_LENGTH`, `key_material()`, `fernet()` e `key_fingerprint()`; refatorar `core/navidrome_config.py` para delegar sem alterar mensagens, formato de arquivo ou comportamento. Verificar com os testes existentes do Navidrome, testes de chave ausente/curta/trocada e uma varredura que confirme que a chave nunca Ã© gravada em disco.
- [x] 1.2 Criar `core/providers/errors.py` com `ProviderError` e subclasses (`ConfigError`, `AuthError`, `ForbiddenError`, `NotFoundError`, `RateLimited`, `UnavailableError`, `ProtocolError`, `LimitError`, `UnsupportedCapability`, `ReauthRequired`), campos `code`, `message`, `retryable`, `http_status` e construtor que nunca inclui corpo bruto ou URL autenticada. Verificar com testes de mensagem, `repr`, status e retry para cada subclasse.
- [x] 1.3 Criar `core/providers/normalize.py` com limpeza de texto/HTML/controles, artistas, duraÃ§Ã£o em ms, datas parciais, IDs remotos e URLs pÃºblicas de mÃ­dia. Verificar com testes de tabela e property tests de idempotÃªncia, limites e entradas malformadas.

## 2. Contratos e registry

- [x] 2.1 Criar `core/providers/base.py` com `Capability`, `AuthMode`, `SupportLevel`, `AccessStatus`, `RemoteTrack`, `RemoteAlbum`, `RemoteArtist`, `RemotePlaylist`, `RemotePage` e `ProviderDescriptor`; validar invariantes no construtor e usar `frozen=True`. Verificar com testes de imutabilidade, campos opcionais, pÃ¡gina vazia e descritor invÃ¡lido.
- [x] 2.2 Criar `ProviderAdapter` (ABC) com mÃ©todos de leitura e implementaÃ§Ã£o padrÃ£o que consulta o descritor e lanÃ§a `UnsupportedCapability` para capacidade ausente. Verificar com um adaptador falso que cobre todos os mÃ©todos declarados e recusa os nÃ£o declarados sem tocar no transporte.
- [x] 2.3 Criar `core/providers/registry.py` com os oito descritores, hosts de API/auth, taxas conservadoras, tamanhos de pÃ¡gina, status de acesso e documentaÃ§Ã£o. Verificar com testes de IDs Ãºnicos, hosts sem esquema/porta/caminho, invariantes de suporte x capacidade e ausÃªncia de playback protegido.
- [x] 2.4 Criar `core/providers/pagination.py` com iterador de pÃ¡ginas por cursor/offset, dedupe por `(provider, remote_id)`, limites de pÃ¡ginas/itens e detecÃ§Ã£o de cursor repetido. Verificar com testes de tÃ©rmino, pÃ¡gina cheia sem total, cursor repetido, item duplicado e limite excedido.
- [x] 2.5 Criar `core/providers/mapping.py` com `as_library_record(RemoteTrack)` usando ID `ext_<sha256(provider:remote_id)>`, `source_type="external"`, plataforma do descritor, duraÃ§Ã£o em segundos e fallback de Ã¡lbum/artista. Verificar com testes de determinismo, campos ausentes, URL invÃ¡lida e ausÃªncia de escrita.

## 3. Credenciais e OAuth

- [ ] 3.1 Criar `core/providers/credentials.py` com `ProviderCredential`, `save_credential`, `load_credential`, `delete_credential`, `mark_reauth_required` e listagem pÃºblica; gravar `providers/credentials/<provider>.json` com nonce, fingerprint e ciphertext, usando escrita atÃ´mica e `scoped_path`. Verificar com testes de round-trip, isolamento entre contas/provedores, chave ausente/trocada, `repr` redigido, escrita atÃ´mica e ausÃªncia de tokens no arquivo.
- [ ] 3.2 Criar `core/providers/oauth.py` com `PkcePair`, `create_pkce()`, `authorization_url()`, `save_state()`, `consume_state()`, `exchange_code()`, `refresh_token()` e `revoke_token()`, com endpoints allowlisted, `redirect_uri` vindo de `MEDIA_PLAY_PROVIDER_REDIRECT_URI`, state com hash/TTL e transporte injetado. Verificar com testes de S256, state de uso Ãºnico/expirado/outra conta, redirect adulterado, escopos normalizados e URL de autorizaÃ§Ã£o sem segredo.
- [ ] 3.3 Implementar troca/refresh/revoke com parsing tolerante de token response, rotaÃ§Ã£o de refresh, margem de expiraÃ§Ã£o de 60 s e marcaÃ§Ã£o `reauth_required` em falha. Verificar com testes de rotaÃ§Ã£o, refresh sem novo token, resposta invÃ¡lida, 401, timeout e ausÃªncia de retry em POST.
- [ ] 3.4 Integrar credenciais ao fluxo OAuth: apÃ³s exchange/refresh vÃ¡lido, salvar atomicamente; ao desconectar, apagar localmente mesmo se revoke falhar. Verificar com testes de falha de revogaÃ§Ã£o, credencial preservada em falha de refresh e remoÃ§Ã£o completa na desconexÃ£o.

## 4. Transporte e resiliÃªncia

- [ ] 4.1 Criar `core/providers/transport.py` com `HttpRequest`, `HttpResponse`, `HttpTransport` e validaÃ§Ã£o de HTTPS/porta/host/allowlist/DNS pÃºblico; usar `urllib` com SSL padrÃ£o e `opener`/`resolver`/`clock`/`sleep`/`random` injetÃ¡veis. Verificar com testes de host nÃ£o permitido, IP privado, userinfo, fragmento, HTTP, timeout e resposta vÃ¡lida.
- [ ] 4.2 Implementar redirects manuais (mÃ¡ximo 3), headers permitidos, limite de corpo/resposta, leitura em chunks e fechamento garantido. Verificar com testes de redirect seguro, redirect para host externo, cadeia longa, corpo gigante e conexÃ£o interrompida.
- [ ] 4.3 Implementar retry somente para GET em rede/timeout/429/5xx, backoff exponencial com jitter, `Retry-After` em segundos/data limitado a 60 s e contador de tentativas. Verificar com relÃ³gio falso: sucesso apÃ³s falha, esgotamento, 429, 500, 400 sem retry e POST sem retry.
- [ ] 4.4 Criar `core/providers/ratelimit.py` com token bucket, `acquire()` com espera mÃ¡xima de 2 s e `RateLimited.retry_after`, e orÃ§amento diÃ¡rio SQLite atÃ´mico opcional. Verificar com testes de rajada, reposiÃ§Ã£o, concorrÃªncia, espera mÃ¡xima, orÃ§amento esgotado e virada do dia.
- [ ] 4.5 Criar `core/providers/cache.py` com SQLite por conta, chave SHA-256, ETag/Last-Modified, TTL, `no-store`, 304, limite por entrada (1 MB), total (50 MB) e eviction LRU. Verificar com testes de hit/miss, revalidaÃ§Ã£o, isolamento entre contas, no-store, entrada grande, eviction e corrupÃ§Ã£o do banco.
- [ ] 4.6 Adicionar ao transporte o uso opcional de cache/rate limit sem acoplamento: o adaptador fornece `provider`, `account` e polÃ­tica; o transporte devolve `HttpResponse` e metadados de cache. Verificar com testes de composiÃ§Ã£o e de falha do cache sem derrubar a requisiÃ§Ã£o.

## 5. Contrato, seguranÃ§a e fechamento

- [ ] 5.1 Criar `tests/providers/contract.py` com `assert_provider_contract(adapter)` e um adaptador falso de referÃªncia que cobre busca, pÃ¡gina, dedupe, capacidade ausente, normalizaÃ§Ã£o e erros. Verificar que o adaptador falso passa e que adaptadores deliberadamente quebrados falham com mensagens claras.
- [ ] 5.2 Criar fixtures sanitizadas em `tests/providers/fixtures/` para os oito descritores e respostas representativas, sem Authorization, cookies, tokens, IDs privados ou query strings assinadas. Verificar com um teste que varre as fixtures e recusa padrÃµes de segredo.
- [ ] 5.3 Adicionar testes de seguranÃ§a: tokens fora de `repr`/`str`/logs, state de uso Ãºnico, cache sem cruzar contas, redirect bloqueado, backup sem `providers/`, chave trocada sem sobrescrita e nenhuma chamada de rede real na suÃ­te. Verificar com execuÃ§Ã£o isolada e inspeÃ§Ã£o de arquivos temporÃ¡rios.
- [ ] 5.4 Documentar no `README.md` a arquitetura do nÃºcleo, a configuraÃ§Ã£o de `MEDIA_PLAY_CREDENTIAL_KEY`/`MEDIA_PLAY_PROVIDER_REDIRECT_URI`, os limites e o fato de que nenhum provedor real estÃ¡ conectado nesta fase. Verificar que o texto nÃ£o promete playback ou escrita remota.
- [ ] 5.5 Executar `python -m unittest discover -s tests`, `python -m compileall app.py core ui api tests`, `python scripts/i18n_extract.py` (ou comando equivalente do projeto), `git diff --check`, varredura de segredos e `npx --yes @fission-ai/openspec validate platform-provider-core --strict`. Verificar que a suÃ­te passa sem rede e que nenhum dado real foi alterado.

## Workflow follow-up

- Revisar o diff e a cobertura do contrato antes de solicitar arquivamento.
- Arquivar somente apÃ³s todas as tarefas verificadas e o change validado.
- Commitar localmente; push somente sob pedido explÃ­cito.
