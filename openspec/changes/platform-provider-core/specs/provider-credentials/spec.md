# Spec Delta

## Purpose

Proteger credenciais de provedores por conta, com criptografia obrigatória,
OAuth PKCE, state de uso único e ciclo de vida explícito de tokens.

## ADDED Requirements

### Requirement: Credenciais cifradas em repouso

O sistema SHALL persistir access tokens, refresh tokens e metadados sensíveis
somente cifrados e autenticados com chave configurada no servidor, e SHALL
recusar gravar sem essa chave.

#### Scenario: Chave ausente
- **WHEN** `MEDIA_PLAY_CREDENTIAL_KEY` não está configurada ou é curta demais
- **THEN** nenhum token é gravado e a operação falha com mensagem segura

#### Scenario: Chave trocada
- **WHEN** a chave muda e o registro anterior não pode ser decifrado
- **THEN** a leitura falha sem apagar nem sobrescrever o registro antigo

### Requirement: Isolamento por conta e provedor

O sistema SHALL manter uma credencial por conta e provedor, em arquivo dentro do
namespace da conta, sem que outra conta consiga ler, sobrescrever ou inferir
tokens.

#### Scenario: Outra conta
- **WHEN** outra conta tenta carregar ou desconectar o provedor da primeira
- **THEN** a operação não encontra a credencial e não revela rótulo, escopos ou
  tokens

#### Scenario: Provedores distintos
- **WHEN** a mesma conta conecta dois provedores
- **THEN** cada credencial é gravada e removida independentemente

### Requirement: OAuth PKCE e state de uso único

O sistema SHALL gerar PKCE S256, state aleatório, URL de autorização com
endpoints fixos e callback configurado no servidor, e SHALL consumir o state uma
única vez antes de trocar o código.

#### Scenario: Callback válido
- **WHEN** o callback apresenta state não expirado e ainda não consumido
- **THEN** o state é removido e o verifier correspondente é usado na troca

#### Scenario: State reutilizado ou expirado
- **WHEN** o state já foi consumido, expirou ou pertence a outra conta/provider
- **THEN** a troca é recusada sem chamar o endpoint de token

#### Scenario: Redirect URI adulterado
- **WHEN** a entrada tenta fornecer um `redirect_uri` diferente do configurado
- **THEN** a URL de autorização não é gerada

### Requirement: Ciclo de vida de tokens

O sistema SHALL renovar tokens expirados com margem de segurança, aceitar
rotação de refresh token, manter o refresh anterior quando a resposta não trouxer
um novo e marcar a credencial como reautenticação necessária quando a renovação
falhar.

#### Scenario: Refresh com rotação
- **WHEN** a resposta de refresh inclui novo refresh token
- **THEN** o novo conjunto é gravado atomicamente e o anterior deixa de ser usado

#### Scenario: Refresh sem rotação
- **WHEN** a resposta inclui apenas novo access token
- **THEN** o refresh token anterior é preservado

#### Scenario: Refresh recusado
- **WHEN** o provedor recusa a renovação
- **THEN** a credencial permanece para diagnóstico, marcada como reautenticação
  necessária, sem expor o token

### Requirement: Desconexão e revogação

O sistema SHALL permitir desconectar um provedor, apagar a credencial local e,
quando o provedor oferecer revogação, solicitar a revogação do token sem tornar
a desconexão dependente do sucesso remoto.

#### Scenario: Desconectar
- **WHEN** a conta confirma a desconexão
- **THEN** a credencial local é apagada mesmo se a revogação remota falhar

#### Scenario: Falha de revogação
- **WHEN** o endpoint de revogação está indisponível
- **THEN** a UI informa que a credencial local foi removida e que a revogação
  remota pode ser refeita no provedor

### Requirement: Segredos fora de logs, erros e backups

O sistema SHALL omitir tokens, códigos de autorização, verifiers e headers de
autorização de `repr`, mensagens de erro, logs, respostas ao navegador e backups
comuns.

#### Scenario: Representação de credencial
- **WHEN** uma credencial ou token é convertido para texto
- **THEN** somente provedor, modo, rótulo, expiração e fingerprint aparecem

#### Scenario: Backup da conta
- **WHEN** um backup comum é criado
- **THEN** nenhum arquivo de `providers/` ou token é incluído

### Requirement: Escrita atômica

O sistema SHALL gravar credenciais e states com escrita atômica, sem deixar
arquivo parcial ou misturar dados de duas operações concorrentes.

#### Scenario: Falha durante a gravação
- **WHEN** a escrita é interrompida
- **THEN** o registro anterior permanece íntegro e nenhum token fica em arquivo
  temporário legível
