# Importar e exportar playlists (M3U, PLS e JSON)

Data: 2026-11-28
Pedido: Importar e exportar playlists — M3U, PLS e JSON, com mapeamento de caminhos

## Escopo
`core/playlist_io.py`:
- Exportar playlist manual ou inteligente (faixas resolvidas no momento):
  - **M3U** (`#EXTM3U`, `#EXTINF:duração,Artista - Título`, caminho ou URL), UTF-8.
  - **PLS** (`[playlist]`, `FileN`, `TitleN`, `LengthN`, `NumberOfEntries`, `Version=2`).
  - **JSON** (`format: media-play-playlist`, `version: 1`, nome e faixas com título,
    artista, álbum, duração, origem, URL externa e nome do arquivo).
  - Nas contas web, a exportação usa só o nome do arquivo, sem expor o caminho do servidor.
- Importar: detecta o formato pelo conteúdo/extensão; limite de 1 MB e 5.000 entradas.
- Correspondência com a biblioteca, nesta ordem:
  1. URL externa normalizada;
  2. caminho idêntico após aplicar o **mapeamento de caminhos** (linhas `origem => destino`,
     prefixo mais longo primeiro, barras `\` e `/` equivalentes);
  3. nome do arquivo (sem diferença de maiúsculas);
  4. título + artista (sem diferença de maiúsculas e acentos).
- Nenhum caminho importado é aberto ou lido do disco: só é comparado com a biblioteca.
- O resultado cria uma playlist manual com as faixas encontradas (sem repetir) e lista
  as entradas não encontradas.

## Critérios de aceite
- Ida e volta (exportar → importar) nos três formatos.
- Testes de mapeamento, cada regra de correspondência, limites e entradas inválidas.
- Botões de download e importação na aba Playlists (AppTest).
