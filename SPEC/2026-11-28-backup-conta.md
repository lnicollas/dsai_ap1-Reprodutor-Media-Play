# Backup e restauração da conta

Data: 2026-11-28
Pedido: Backup e restauração da conta em zip

## Escopo
- Em Configurações: **Baixar backup** gera um zip com `manifest.json` (versão, data,
  contagens e SHA-256 de cada arquivo), dados JSON da conta, letras, capas e, opcional,
  os áudios e podcasts baixados.
- **Restaurar**: modos Substituir (apaga os dados atuais antes) ou Mesclar (biblioteca e
  playlists por id, histórico por `attempt_id`, sem duplicar).
- Segurança: até 2 GB descompactados, razão de compressão até 100, 10.000 arquivos, só
  nomes da lista permitida (sem `..`, absolutos ou links), conferência do SHA-256, JSON
  validado. Caminhos de áudio são reescritos para o diretório da conta de destino.
- Falha no meio da restauração mantém os dados anteriores (restauração em diretório
  temporário e troca no fim).

## Critérios de aceite
- Ida e volta completa, mesclagem sem duplicatas e testes de cada proteção.
