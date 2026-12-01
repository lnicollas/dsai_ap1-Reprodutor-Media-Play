# Spec Delta

## Purpose

Fornecer transporte HTTP seguro, previsível e testável para APIs de provedores,
com limites, retry, rate limit, cache e normalização de dados.

## ADDED Requirements

### Requirement: Destino de rede validado

O sistema SHALL aceitar somente HTTPS na porta 443, hostname exatamente na
allowlist do provedor, sem credenciais embutidas, fragmento, controles ou host
vazio, e SHALL recusar endereços DNS não globais.

#### Scenario: Host não permitido
- **WHEN** uma requisição tenta acessar host fora da allowlist
- **THEN** a requisição é recusada antes de abrir conexão

#### Scenario: DNS privado ou rebinding
- **WHEN** o hostname resolve para loopback, link-local, rede privada ou
  meta-endereço
- **THEN** a requisição é recusada sem enviar headers de autenticação

### Requirement: Redirects manuais e limitados

O sistema SHALL seguir no máximo três redirects, revalidando cada destino contra
HTTPS, allowlist e DNS público.

#### Scenario: Redirect para host externo
- **WHEN** a API responde com `Location` para host não permitido
- **THEN** o redirect é recusado e a credencial não é enviada ao novo destino

#### Scenario: Redirect acima do limite
- **WHEN** a cadeia excede três saltos
- **THEN** a operação falha com erro de protocolo, sem loop infinito

### Requirement: Limites de tempo, tamanho e resposta

O sistema SHALL impor timeout por requisição, limite de headers, limite de corpo
enviado e limite de bytes lidos, recusando respostas que excedam os valores
configurados.

#### Scenario: Resposta gigante
- **WHEN** o corpo ultrapassa o limite do adaptador
- **THEN** a leitura é interrompida e nenhum JSON parcial é aceito

#### Scenario: Servidor lento
- **WHEN** a conexão ou leitura excede o timeout
- **THEN** a operação termina com erro recuperável, sem bloquear a UI

### Requirement: Retry e respeito a limites do servidor

O sistema SHALL repetir somente requisições GET idempotentes em falhas de rede,
timeout, 429, 500, 502, 503 e 504, com backoff exponencial, jitter e respeito ao
`Retry-After`, até três tentativas.

#### Scenario: 429 com Retry-After
- **WHEN** o servidor responde 429 com `Retry-After` em segundos ou data
- **THEN** a próxima tentativa espera o intervalo indicado, limitado a 60 s

#### Scenario: POST de token
- **WHEN** a troca de código OAuth falha por timeout
- **THEN** ela não é repetida automaticamente

### Requirement: Rate limit e orçamento por conta

O sistema SHALL aplicar token bucket por provedor e conta, com taxa e burst do
descritor, e SHALL permitir orçamento diário opcional persistido de forma atômica.

#### Scenario: Rajada acima do limite
- **WHEN** a conta excede a taxa configurada
- **THEN** a chamada espera no máximo 2 s ou falha com `RateLimited` e
  `retry_after`, sem ultrapassar o limite

#### Scenario: Orçamento diário esgotado
- **WHEN** o consumo do dia atinge o limite configurado
- **THEN** novas chamadas falham com erro recuperável e a UI pode mostrar quando
  o orçamento reinicia

### Requirement: Cache isolado por conta

O sistema SHALL cachear somente GET em SQLite dentro do namespace da conta, com
chave derivada de método, URL e headers relevantes, TTL, ETag, Last-Modified,
limite por entrada, limite total e eviction LRU.

#### Scenario: Revalidação com ETag
- **WHEN** uma entrada expira e o servidor responde 304
- **THEN** o corpo anterior é reaproveitado e o TTL é renovado

#### Scenario: Isolamento entre contas
- **WHEN** duas contas consultam a mesma URL
- **THEN** cada uma usa seu próprio cache e nenhuma lê a resposta da outra

#### Scenario: Resposta não cacheável
- **WHEN** a resposta contém `Cache-Control: no-store`
- **THEN** o corpo não é gravado

### Requirement: Erros seguros e classificáveis

O sistema SHALL converter falhas de rede, HTTP, protocolo, autenticação, limite e
configuração em `ProviderError` com código, mensagem traduzível, indicador de
retry e status HTTP, sem incluir token, URL autenticada, corpo bruto ou detalhe
interno.

#### Scenario: Erro de autenticação
- **WHEN** a API responde 401 ou 403
- **THEN** o erro indica reautenticação ou permissão sem revelar o token ou a
  resposta completa

#### Scenario: JSON inválido
- **WHEN** a resposta não é JSON válido ou tem tipo inesperado
- **THEN** o erro é `ProtocolError`, sem propagar conteúdo arbitrário

### Requirement: Normalização de dados remotos

O sistema SHALL normalizar texto Unicode, artistas, datas, durações, IDs e URLs
de mídia antes de expor dados ao restante do app.

#### Scenario: Texto com HTML e controles
- **WHEN** a API devolve título com entidades HTML, controles ou espaços
  repetidos
- **THEN** o valor exposto é texto limpo, truncado e sem markup executável

#### Scenario: URL de mídia insegura
- **WHEN** artwork ou prévia aponta para HTTP, host privado ou credenciais
- **THEN** o campo é tratado como indisponível, sem ser reproduzido ou exibido
