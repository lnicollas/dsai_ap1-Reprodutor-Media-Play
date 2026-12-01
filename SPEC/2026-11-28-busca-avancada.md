# Busca avançada

Data: 2026-11-28
Pedido: Busca avançada com sintaxe na Biblioteca

## Sintaxe (`core/search_query.py`)
- Texto solto procura em título, artista e álbum; `"entre aspas"` busca a frase.
- Campos: `title:`, `artist:`, `album:`, `genre:`, `year:`, `dur:`, `format:`, `fav:`,
  `source:` (local, link, radio), `platform:`, `plays:` (histórico), `lyrics:` (sim/não).
  Também em inglês e português: `artista:`, `album:`, `genero:`, `ano:`, `duracao:`.
- Comparações em números: `year:>2000`, `year:1990..1999`, `dur:<3:30`, `plays:>=5`.
- `-` nega um termo (`-genre:rock`); `OR` entre termos cria alternativas
  (`artist:a OR artist:b`). Termos lado a lado são E.
- Erros de sintaxe mostram a posição e a dica, sem quebrar a página.
- Na Biblioteca, a busca usa o modo avançado quando o texto tem `campo:`, aspas, `-` ou
  `OR`; há uma ajuda com exemplos.

## Critérios de aceite
- Testes do analisador (tokens, aspas, negação, OR, intervalos, duração mm:ss, erros) e
  da avaliação; testes de propriedade (Hypothesis) de que o analisador nunca lança erro
  inesperado.
