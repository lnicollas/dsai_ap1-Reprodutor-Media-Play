# Letras sincronizadas (LRC)

Data: 2026-11-28
Pedido: Letras sincronizadas (LRC) — lê arquivo .lrc ao lado da faixa e destaca a linha no player

## Escopo
- `core/lyrics.py` interpreta LRC: `[mm:ss]`, `[mm:ss.xx]`, `[mm:ss.xxx]`, vários
  carimbos na mesma linha, tag `[offset:±ms]` e tags de metadados (`ar`, `ti`, `al`,
  `by`, `length`) ignoradas. Linhas sem carimbo viram letra não sincronizada.
- Fontes, em ordem de prioridade:
  1. Letra enviada pelo usuário na conta (`lyrics/<track_id>.lrc` no diretório da conta).
  2. Arquivo `.lrc` com o mesmo nome do áudio, na mesma pasta (modo local/pasta).
  3. Letra embutida no arquivo: `SYLT`/`USLT` (ID3) ou `LYRICS`/`UNSYNCEDLYRICS` (FLAC).
- Upload na aba Tocando Agora: arquivo `.lrc`/`.txt` de até 256 KB, UTF-8 (com ou sem
  BOM) ou Latin-1. Também é possível remover a letra enviada.
- O player recebe as linhas de cada faixa da fila e destaca a linha atual em
  `timeupdate`, com rolagem automática e `aria-current`. Letra sem tempo é exibida sem
  destaque.
- Limites: 2.000 linhas e 500 caracteres por linha; o restante é descartado.

## Fora de escopo
- Busca de letras na internet; edição de letra dentro do app.

## Critérios de aceite
- Testes do parser (formatos, offset, ordenação, limites, linhas vazias).
- Testes de prioridade das fontes e de upload/remoção na conta.
- O componente recebe `lyrics` por faixa e destaca a linha certa (teste no navegador).
