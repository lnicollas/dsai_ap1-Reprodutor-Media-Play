# metadata-enrichment Specification

## Purpose

Sugerir metadados e capas de fontes identificadas, mantendo o usuário no controle de consultas externas, aplicação e reversão de alterações em sua biblioteca.

## Requirements

### Requirement: Consulta externa explícita
O sistema SHALL consultar MusicBrainz somente por ação do usuário, informando que título, artista e identificadores serão enviados, sem transmitir áudio, caminhos locais, senhas ou tokens.

#### Scenario: Recusa de consulta
- **WHEN** o usuário não solicita a busca ou cancela a confirmação
- **THEN** o app não realiza requisição externa nem altera dados

### Requirement: Sugestões e procedência
O sistema SHALL mostrar candidatos e identificadores da fonte, permitir escolher gravação e lançamento e apresentar diferenças por campo, sem substituir metadados automaticamente.

#### Scenario: Lançamentos diferentes
- **WHEN** a gravação aparece em vários álbuns ou anos
- **THEN** álbum, ano e capa dependem do lançamento selecionado, sem assumir que o primeiro resultado é correto

### Requirement: Aplicação revisada
O sistema SHALL aplicar somente os campos e a capa confirmados, preservar IDs, favoritos, notas, histórico e playlists, e verificar a escrita dos formatos locais suportados.

#### Scenario: Confirmar apenas artista
- **WHEN** o usuário aprova somente a mudança do artista
- **THEN** título, álbum, capa e demais campos não escolhidos permanecem inalterados

#### Scenario: Registro externo
- **WHEN** a sugestão é aplicada a um link
- **THEN** apenas os metadados da biblioteca são modificados, sem abrir ou gravar áudio

### Requirement: Desfazer com proteção
O sistema SHALL guardar revisão anterior e permitir desfazer mudanças aplicadas; se os dados ou arquivo alvo tiverem mudado depois, SHALL recusar desfazer sem sobrescrever a alteração mais recente.

#### Scenario: Reverter capa e tags
- **WHEN** o usuário desfaz uma revisão ainda compatível
- **THEN** os metadados e capa anteriores são restaurados, inclusive ausência anterior de campos

#### Scenario: Edição posterior
- **WHEN** outro ajuste de tags ou modificação do arquivo ocorreu após a aplicação
- **THEN** o app explica o conflito e não restaura uma cópia antiga sobre a versão nova

### Requirement: Rede limitada e falhas visíveis
O sistema SHALL identificar a aplicação, respeitar o limite de requisições da fonte, limitar tamanho/tempo/tentativas e mostrar falhas ou ausência de resultados sem alterar a biblioteca.

#### Scenario: Serviço indisponível
- **WHEN** a fonte retorna limite de uso, erro transitório ou timeout
- **THEN** as tentativas são limitadas e o usuário recebe um resultado de falha ou retomada, sem loop infinito ou alteração parcial

### Requirement: Arte de capa segura
O sistema SHALL buscar arte somente para lançamentos selecionados, validar origem, redirects, tamanho e imagem, e informar ausência de capa sem inventar uma imagem.

#### Scenario: Resposta de capa inválida
- **WHEN** a resposta não é uma imagem aceita ou excede os limites
- **THEN** a imagem é recusada, a capa atual permanece e a falha é exibida

### Requirement: Privacidade de revisões
O sistema SHALL restringir propostas, caches de consulta, imagens e cópias para desfazer à conta proprietária, com limites e limpeza explícita.

#### Scenario: Limpeza sem perda de biblioteca
- **WHEN** o usuário remove uma proposta ou revisão encerrada
- **THEN** a biblioteca atual permanece e a interface informa quando a cópia removida deixa de permitir desfazer
