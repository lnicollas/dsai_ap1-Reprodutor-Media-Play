# Proposal

## Why

O app reúne arquivos locais e links, mas ainda não conecta uma biblioteca musical
autohospedada. Navidrome, compatível com a API Subsonic, pode trazer catálogo e
playlists do próprio usuário sem depender de OAuth dos grandes provedores.

## What Changes

- Permitir cadastrar, testar, atualizar e remover uma conexão por conta com servidor
  Navidrome em domínio HTTPS público. Nunca contatar servidores arbitrários antes
  da confirmação; bloquear destinos privados, redirects inseguros e URLs com credenciais.
- Salvar credenciais criptografadas por conta **somente** quando
  `MEDIA_PLAY_CREDENTIAL_KEY` estiver configurada no servidor; sem a chave, recusar
  persistência. Excluir a conta remove a conexão; backups comuns não exportam segredos.
- Navegar e importar metadados do catálogo e playlists, com paginação e deduplicação,
  distinguindo registros Navidrome de arquivos enviados e de links manuais.
- Oferecer reprodução de músicas autorizadas pelo próprio servidor via proxy controlado,
  com resposta em fluxo e suporte a range, sem expor senha/token/URL autenticada ao
  navegador; respeitar permissões e limites do servidor.
- Sincronização manual incremental com prévia e conflitos visíveis; ações remotas
  de escrita (criar/editar playlists no servidor) ficam fora do escopo inicial.
- Testes de segurança, compatibilidade de protocolo, UI, falhas e isolamento;
  documentação e traduções nas línguas suportadas.
- Meta do projeto: medir progresso rumo a **100 mil linhas de código funcional
  (aplicação e testes)**, sem contar docs/traduções e sem código duplicado ou morto.
  Essa meta não substitui os critérios de aceite da integração.

## Capabilities

### New Capabilities

- `navidrome-connection`: configuração e proteção de credenciais, validação de rede
  e gerenciamento de uma conexão por conta.
- `subsonic-library`: navegação, sincronização manual e associação de músicas e
  playlists da instância remota à biblioteca local.
- `subsonic-playback`: autorização e reprodução sob demanda de áudio remoto no app,
  sem vazamento de credenciais ao navegador.

### Modified Capabilities

Nenhuma especificação principal publicada em `openspec/specs/`. Preservar
as capacidades em andamento de `cross-platform-music-toolkit` sem modificar
seu planejamento.

## Impact

- Novos módulos de cliente Subsonic, armazenamento de conexão, sincronização e
  gateway de streaming; UI na Biblioteca/Playlists/Configurações.
- Reuso de `core/user_storage.py`, `core/library.py`, `core/playlist.py` e
  `core/sources.py`; os registros existentes e IDs não serão migrados em massa.
- Uma dependência de criptografia autenticada deverá ser adicionada de modo explícito;
  nenhuma chave ou senha é incluída no repositório ou nos logs.
- A implantação requer `MEDIA_PLAY_CREDENTIAL_KEY` persistente e servidor Navidrome
  acessível por HTTPS público; endpoints privados e HTTP não são suportados.
