# playlist-transfer Specification

## Purpose

Preparar transferências de playlists usando músicas já presentes na conta, com revisão dos resultados e exportação honesta de itens encontrados e pendentes.

## Requirements

### Requirement: Prévia sem efeitos
O sistema SHALL gerar um plano a partir de uma playlist da conta ou de arquivo M3U, PLS ou JSON aceito, restringindo candidatos à origem/plataforma de destino escolhida e sem criar playlist durante a prévia.

#### Scenario: Destino Spotify
- **WHEN** o usuário escolhe Spotify como destino e existem arquivos locais e links de várias plataformas
- **THEN** os candidatos do plano são somente os registros Spotify da própria biblioteca, sem pesquisa ou escrita remota

### Requirement: Revisão de cada entrada
O sistema SHALL mostrar o resultado e candidatos por posição da origem, permitir escolher ou ignorar cada item e impedir aplicação enquanto restarem casos ambíguos ou desatualizados sem decisão.

#### Scenario: Faixa indisponível
- **WHEN** uma faixa não tem candidato no destino
- **THEN** ela permanece no relatório como não encontrada e não desaparece silenciosamente do plano

### Requirement: Ordem e repetições
O sistema SHALL preservar a ordem da origem no relatório e na seleção resultante; repetições de IDs SHALL ser contabilizadas e explicitamente consolidadas ao criar playlist manual, conforme o formato existente.

#### Scenario: Música repetida
- **WHEN** duas posições da origem correspondem ao mesmo ID de destino
- **THEN** o relatório conserva ambas as posições e informa que a playlist manual incluirá somente a primeira ocorrência

### Requirement: Aplicação segura e idempotente
O sistema SHALL criar uma nova playlist manual somente após confirmação e revalidação, sem sobrescrever playlists existentes; reaplicar o mesmo plano concluído SHALL devolver a playlist já criada, sem duplicá-la.

#### Scenario: Duplo clique ou recarga
- **WHEN** a mesma aplicação é solicitada duas vezes
- **THEN** existe apenas uma nova playlist para aquele plano

#### Scenario: Destino removido
- **WHEN** um candidato confirmado é removido da biblioteca antes da aplicação
- **THEN** a aplicação é recusada sem criar uma playlist parcial e o plano indica a decisão inválida

### Requirement: Relatórios e formatos existentes
O sistema SHALL exportar o resultado revisado nos formatos de playlist existentes e um relatório JSON/CSV com posições, estados e motivos, sem caminhos privados do servidor nem fórmulas executáveis em CSV.

#### Scenario: Texto malicioso no título
- **WHEN** um título começa com uma expressão de planilha ou contém HTML
- **THEN** o relatório é seguro para abrir e a interface trata o valor como texto

### Requirement: Planos privados e persistentes enquanto houver disco
O sistema SHALL salvar planos e decisões na conta, permitir reabri-los após recarga e avisar que o Community Cloud não garante sua preservação após reinício.

#### Scenario: Outra conta
- **WHEN** outra conta tenta abrir ou aplicar um plano pelo seu identificador
- **THEN** o sistema não retorna seu conteúdo nem cria playlists a partir dele
