# Organizar arquivos pelas tags

Data: 2026-11-28
Pedido: Organizar arquivos pelas tags, com prévia

## Escopo
Guia **Organizar arquivos** na aba 🧹 Organizar (`core/file_organizer.py`):
- Padrão com campos `{artist}`, `{album_artist}`, `{album}`, `{year}`, `{genre}`,
  `{track}` (2 dígitos), `{title}`, `{format}`; `/` cria pastas. Padrão inicial:
  `{album_artist}/{album}/{track} - {title}`. Campo vazio vira "Desconhecido"
  (`{album_artist}` cai para `{artist}`).
- Nomes limpos: sem caracteres proibidos no Windows, sem nomes reservados (`CON`, `NUL`…),
  sem `.`/`..`, até 120 caracteres por parte; a extensão original é mantida.
- Prévia: antigo → novo, com status (mover, já organizado, conflito, fora da pasta).
  Conflitos recebem sufixo ` (2)`, ` (3)`.
- Aplicar move só arquivos dentro da pasta de mídia da conta, atualiza o caminho na
  biblioteca (id preservado), leva junto o `.lrc` ao lado e remove pastas vazias. Falha num
  arquivo não interrompe os demais; o resultado lista cada um.

## Critérios de aceite
- Testes de renderização do padrão, limpeza de nomes, conflitos, movimento real em pasta
  temporária, atualização da biblioteca e arquivos fora da pasta.
