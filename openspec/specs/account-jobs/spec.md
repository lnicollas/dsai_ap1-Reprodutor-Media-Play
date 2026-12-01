# account-jobs Specification

## Purpose

Acompanhar importações e análises da conta sem bloquear toda a interface, tornando progresso, falhas e interrupções visíveis e recuperáveis quando os dados ainda existem.

## Requirements

### Requirement: Execução acompanhável
O sistema SHALL executar importação de lotes de áudio e preparação de planos em tarefas identificáveis, exibindo estado, itens concluídos, total, falhas e resumo sem bloquear navegação ou reprodução.

#### Scenario: Importação em andamento
- **WHEN** um lote de MP3, WAV e FLAC está sendo processado
- **THEN** o usuário pode consultar progresso, navegar para outra aba e voltar sem criar outra tarefa

### Requirement: Cancelamento cooperativo
O sistema SHALL permitir cancelar tarefas pendentes ou em execução nos limites seguros de processamento; itens já concluídos SHALL permanecer registrados, sem apagar músicas importadas.

#### Scenario: Cancelar durante um arquivo
- **WHEN** o cancelamento chega enquanto um arquivo está sendo importado
- **THEN** o item atual termina ou falha de forma consistente, nenhum item seguinte inicia e o relatório distingue concluídos, falhos e não processados

### Requirement: Tentativas sem duplicação
O sistema SHALL permitir tentar novamente itens falhos ou interrompidos, preservando recibos dos itens concluídos e evitando importar novamente ou aplicar duas vezes o mesmo efeito confirmado.

#### Scenario: Retomar lote parcial
- **WHEN** dois arquivos foram importados e o terceiro falhou antes de uma nova tentativa
- **THEN** os dois primeiros não geram novos registros e apenas itens pendentes ou falhos voltam ao processamento

### Requirement: Reinício honesto
O sistema SHALL marcar como interrompida uma execução que perdeu seu trabalhador, exigir retomada explícita e avisar quando entradas necessárias não estão mais disponíveis.

#### Scenario: Processo reiniciado
- **WHEN** o aplicativo reinicia com dados de uma tarefa que estava executando
- **THEN** ela não aparece como concluída e não reinicia silenciosamente operações de escrita

### Requirement: Conta e limites
O sistema SHALL restringir leitura, cancelamento, retomada e arquivos temporários à conta dona da tarefa, aplicar limites de tamanho/concorrência e rejeitar trabalhos inválidos antes de iniciá-los.

#### Scenario: Identificador de outra conta
- **WHEN** um usuário fornece o ID de uma tarefa pertencente a outro
- **THEN** não obtém progresso, entradas, arquivos ou permissão de cancelamento

### Requirement: Relatório por item
O sistema SHALL disponibilizar relatório de itens concluídos, falhos e ignorados com mensagens úteis, sem credenciais ou caminhos internos, e permitir remover dados temporários de tarefas encerradas.

#### Scenario: Limpeza da tarefa
- **WHEN** o usuário remove uma tarefa encerrada
- **THEN** são removidos seus arquivos temporários e relatório, sem excluir a mídia já importada ou playlists criadas
