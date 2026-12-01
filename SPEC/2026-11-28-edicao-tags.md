# Edição de tags no arquivo de áudio

Data: 2026-11-28
Pedido: Edição de tags — editar título, artista, álbum e capa no arquivo de áudio (mutagen)

## Situação anterior
`update_track_metadata` já gravava título, artista, álbum, ano e gênero, mas engolia
erros com `print`. A capa personalizada ficava só em `storage/covers`.

## Escopo
`core/tag_editor.py` e `core/audio_formats.py`:
- Campos: título, artista, álbum, artista do álbum, ano, gênero, número da faixa e capa.
- MP3/WAV: frames ID3 (`TIT2`, `TPE1`, `TALB`, `TPE2`, `TDRC`, `TCON`, `TRCK`, `APIC`
  tipo 3). FLAC: Vorbis comments e `Picture` tipo 3 (substitui a capa frontal).
- Capa embutida como JPEG de até 1000 px (PNG/JPG/WEBP aceitos), também usada como capa
  no app.
- Validação: título obrigatório, textos de até 200 caracteres, ano `AAAA`, faixa `N` ou
  `N/M`.
- Gravação verificada: o arquivo é relido e os valores conferidos; em falha, o arquivo
  original é restaurado de uma cópia e o erro aparece para o usuário.
- Só arquivos dentro da biblioteca da conta (`accessible_path`).
- **Edição em lote** na Biblioteca: artista, álbum, artista do álbum, ano e gênero para
  as faixas selecionadas; resultado por faixa.
- **Reler tags do arquivo** atualiza a biblioteca com o que está no arquivo.

## Critérios de aceite
- Testes de ida e volta nos três formatos (texto e capa), validação, restauração em
  falha e edição em lote.
