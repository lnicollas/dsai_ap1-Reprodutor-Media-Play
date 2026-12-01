# track-matching Specification

## Purpose

Comparar músicas entre arquivos e links da conta com evidências visíveis, sem confundir uma sugestão de identidade com prova de gravação equivalente.

## Requirements

### Requirement: Candidatos explicáveis
O sistema SHALL apresentar até cinco candidatos por faixa, com pontuação de 0 a 100, motivo, origem e estado de correspondência; a pontuação SHALL ser descrita como heurística, não probabilidade.

#### Scenario: Variação textual
- **WHEN** título e artista diferem apenas por caixa, acentos ou pontuação
- **THEN** o app apresenta candidatos normalizados e informa as evidências utilizadas sem alterar os registros originais

### Requirement: Conflitos de gravação
O sistema SHALL destacar diferenças de versão como ao vivo, remix e acústico, identificadores incompatíveis e duração conhecida divergente, impedindo confirmação automática desses casos.

#### Scenario: Versão ao vivo
- **WHEN** a faixa de origem é uma gravação de estúdio e o candidato é identificado como versão ao vivo
- **THEN** a diferença aparece no resultado e a seleção exige decisão explícita

### Requirement: Ausência e ambiguidade
O sistema SHALL distinguir correspondência forte, revisão necessária, ambiguidade e ausência; empates e metadados insuficientes SHALL impedir seleção automática.

#### Scenario: Homônimos
- **WHEN** dois candidatos apresentam a mesma melhor evidência ou a origem tem apenas um título comum sem artista
- **THEN** nenhum candidato é escolhido silenciosamente

### Requirement: Decisões revisadas por conta
O sistema SHALL permitir confirmar, rejeitar e limpar uma decisão de correspondência, associando-a aos registros e evidências da conta sem mesclar IDs, playlists ou arquivos.

#### Scenario: Alteração posterior
- **WHEN** metadados relevantes de uma faixa confirmada mudam
- **THEN** a decisão anterior é sinalizada como desatualizada e exige revisão antes de ser reutilizada

#### Scenario: Isolamento
- **WHEN** outra conta consulta IDs ou decisões pertencentes à primeira
- **THEN** não recebe os dados daquela decisão nem pode modificá-la

### Requirement: Análise sem reprodução ou rede
O sistema SHALL comparar somente os metadados disponibilizados pela conta, sem abrir caminhos importados, enviar áudio, consultar provedores ou iniciar reprodução.

#### Scenario: Arquivo de playlist externo
- **WHEN** uma entrada menciona um caminho fora da biblioteca ou uma URL de plataforma
- **THEN** o caminho ou URL serve apenas como evidência e não é acessado pela análise
