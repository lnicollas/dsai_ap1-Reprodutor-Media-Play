# subsonic-library Specification

## Purpose

Permitir navegar, pesquisar e incorporar músicas e playlists de uma instância
Navidrome autorizada à biblioteca da própria conta, sem duplicações silenciosas.

## Requirements

### Requirement: Navegação e busca paginadas
O sistema SHALL mostrar artistas, álbuns, faixas e playlists disponíveis à
conta remota com paginação, estado de carregamento e erros recuperáveis.

#### Scenario: Catálogo grande
- **WHEN** o servidor apresenta mais faixas que o limite de uma página
- **THEN** o usuário pode avançar sem carregar toda a biblioteca em memória

### Requirement: Importação explícita de metadados
O sistema SHALL importar somente registros selecionados pelo usuário,
mantendo IDs locais estáveis e identificando sua origem Navidrome.

#### Scenario: Repetir importação
- **WHEN** a mesma faixa remota já foi importada dessa instância
- **THEN** o app reutiliza a referência e não cria uma faixa duplicada

### Requirement: Prévia de sincronização manual
O sistema SHALL comparar alterações e remoções do servidor com os registros
da conta, mostrar conflitos e aplicar apenas alterações confirmadas.

#### Scenario: Faixa alterada localmente
- **WHEN** título ou artista foram ajustados no app desde a última sincronização
- **THEN** a prévia informa o conflito e não sobrescreve os dados sem decisão

### Requirement: Playlists remotas como origens
O sistema SHALL permitir visualizar e importar playlists do servidor preservando
ordem e identificando entradas indisponíveis, sem escrever no servidor.

#### Scenario: Faixa de playlist não acessível
- **WHEN** uma posição da playlist remota não pode ser resolvida
- **THEN** a importação registra essa posição como pendente sem escolher outra faixa

### Requirement: Isolamento e exclusão
O sistema SHALL limitar catálogo e associações à conta dona da conexão e
permitir remover a conexão sem apagar arquivos locais ou playlists criadas.

#### Scenario: Remover conexão
- **WHEN** o usuário desconecta Navidrome
- **THEN** nenhum arquivo MP3/WAV/FLAC local é removido
