# Tarefas acompanháveis por conta

Data: 2026-11-30

## Escopo
- Importação em lote e preparação de planos de transferência executadas em tarefas
  identificadas, com estado, progresso, falhas e resumo visíveis no painel **📋 Tarefas**.
- Executor limitado a dois trabalhadores no processo e uma tarefa ativa por conta.
  Handlers fixos: não aceitar funções, código ou caminhos arbitrários do cliente.
- Uploads são copiados para staging da própria conta antes do início; limites de 200
  itens, 200 MB por arquivo e 1 GB de staging por conta.
- Cancelamento cooperativo entre itens: o arquivo atual termina de forma consistente,
  os seguintes não começam e os já concluídos permanecem registrados.
- Recibos por item evitam reimportar ou reaplicar efeitos confirmados na retomada;
  apenas itens falhos, interrompidos ou pendentes voltam ao processamento.
- Execução sem trabalhador vivo é marcada como interrompida; entradas ausentes são
  avisadas, sem reinício silencioso de operações de escrita.
- Acesso, cancelamento, retomada, limpeza e arquivos temporários restritos à conta
  dona da tarefa. Mensagens de erro não expõem credenciais ou caminhos internos.

## Aceite
Testes de estado, serialização, staging, cancelamento, retry sem duplicação,
interrupção, isolamento por conta e limites; AppTest do painel em **📁 Importar Áudios**;
31 chaves novas nos 42 catálogos e validação OpenSpec estrita.
