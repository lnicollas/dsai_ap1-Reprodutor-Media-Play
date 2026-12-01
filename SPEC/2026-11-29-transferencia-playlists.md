# Prévia e aplicação de transferências de playlists

Data: 2026-11-29

## Escopo
- Na aba Playlists, escolher playlist manual/inteligente ou arquivo M3U/PLS/JSON,
  destino local/plataforma e gerar prévia sem criar playlist.
- Resultados por posição, candidatos e decisão explícita de escolher/ignorar.
  Metadados da origem e do candidato são revalidados antes da aplicação.
- Aplicar cria uma playlist nova, com IDs repetidos consolidados na primeira
  ocorrência; recuperação após queda usa `transfer_plan_id` já gravado.
- Exportar relatório JSON/CSV com estados/posições e playlist resultante em
  M3U/PLS/JSON, sem expor caminhos privados nem executar fórmulas CSV.
- Planos isolados por conta, limitados a 50, com até 5.000 posições por plano.
  Nenhuma escrita é feita nos serviços de música remotos.

## Aceite
AppTest do fluxo prévia → decisão → aplicação, testes de isolamento, item
removido/desatualizado, repetição, limites, exportação e catálogos i18n completos.
