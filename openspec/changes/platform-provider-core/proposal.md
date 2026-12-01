# Proposal

## Why

O app reconhece links de oito serviços, mas não possui uma base comum para
integrar catálogos, contas e bibliotecas. Sem esse núcleo, cada adaptador
repetiria HTTP, OAuth, cache, limites e tratamento de erros, aumentando o risco
de vazamento de tokens e de comportamento inconsistente.

Esta mudança cria somente a fundação reutilizável. Nenhum provedor real é
conectado ainda; os adaptadores concretos entram em changes posteriores.

## What Changes

- Criar `core/providers/` com contratos imutáveis, enums de capacidade,
  descritores e ABC de adaptador.
- Registrar as oito plataformas com nível de suporte honesto: catálogo,
  biblioteca, prévia, widget ou somente link.
- Implementar transporte HTTPS estrito com allowlist, redirects manuais,
  timeouts, limite de resposta, retry com backoff e `Retry-After`.
- Implementar token bucket por provedor/conta e orçamento diário opcional.
- Implementar cache SQLite por conta com ETag/Last-Modified, TTL e eviction.
- Implementar OAuth PKCE, state de uso único, exchange, refresh com rotação e
  revoke, sempre com transporte injetável.
- Persistir credenciais cifradas por conta/provedor com a chave já usada pelo
  Navidrome, sem texto puro, sem segredo em `repr`, logs ou backups.
- Normalizar texto, datas, durações, URLs e mídia; mapear faixas remotas para o
  formato da biblioteca local.
- Criar harness de contrato reutilizável e fixtures determinísticas.
- Fora do escopo: adaptadores reais, UI de conexão, callback HTTP, importação,
  sincronização, reprodução de prévias e qualquer escrita remota.

## Capabilities

### New Capabilities

- `provider-framework`: registry, descritores, capacidades e contrato de
  adaptador.
- `provider-credentials`: armazenamento cifrado e ciclo de vida OAuth por conta.
- `provider-transport`: HTTP, retry, rate limit, cache, normalização e erros
  seguros.

### Modified Capabilities

Nenhuma. A mudança é aditiva e não altera as capacidades existentes de links,
biblioteca, playlists, Navidrome ou reprodução local.

## Impact

- Novo pacote `core/providers/` e novo `core/secret_key.py` compartilhado.
- `core/navidrome_config.py` passa a delegar a derivação da chave, preservando
  o formato e o comportamento existentes.
- Nenhuma dependência de produção nova: `urllib`, `sqlite3`, `hashlib`,
  `hmac`, `secrets`, `json` e `cryptography` já disponível.
- Nenhuma rota, tela ou job novo nesta fase.
- Testes novos em `tests/providers/` e fixtures sanitizadas.
- Backups continuam excluindo diretórios de credenciais por allowlist.
- Documentação do plano em `docs/planejamento/integracao-plataformas.md`.
