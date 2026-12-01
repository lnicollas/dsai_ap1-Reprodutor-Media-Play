# Duplicatas e limpeza da biblioteca

Data: 2026-11-28
Pedido: Duplicatas e limpeza da biblioteca

## Escopo
Nova aba **🧹 Organizar**, guia Duplicatas e Limpeza (`core/library_cleanup.py`):
- Duplicatas em três níveis: conteúdo idêntico (SHA-256 do arquivo), mesma música
  (título + artista normalizados e duração com diferença de até 2 s) e mesmo link externo.
- Cada grupo sugere manter a faixa com mais metadados (favorita, capa, tags preenchidas,
  maior duração/formato sem perdas). O usuário escolhe qual manter.
- Mesclar: playlists manuais passam a apontar para a faixa mantida (sem repetir), favorita
  vira verdadeira se alguma era, ganho e letra enviada são preservados se a mantida não
  tiver. O histórico guarda o id antigo e continua contando para a faixa mantida.
  Opcionalmente apaga os arquivos das removidas (só dentro da pasta da conta).
- Limpeza: registros cujo arquivo sumiu, arquivos na pasta de mídia fora da biblioteca,
  capas órfãs e faixas fora de qualquer playlist; ações com confirmação.

## Critérios de aceite
- Testes dos três tipos de duplicata, escolha automática, mesclagem (playlists, favorita,
  histórico) e cada item da limpeza; AppTest da guia.
