# Navegação por artista, álbum e gênero

Data: 2026-11-28
Pedido: Navegação por artista, álbum e gênero na Biblioteca, com grade de capas

## Escopo
- Biblioteca ganha o modo de exibição: Lista (atual), Artistas, Álbuns e Gêneros.
- `core/library_browse.py` agrupa faixas (sem diferenciar maiúsculas/acentos; valores
  "Desconhecido" vão para um grupo próprio no fim), com contagem, duração total, capa
  (primeira faixa com capa) e, para álbuns, artista do álbum e ano.
- Grade de capas responsiva (4 colunas), paginada (24 por página), com ordenação por
  nome ou quantidade de faixas.
- Ao abrir um grupo: lista das faixas, Tocar tudo, Adicionar tudo à fila e voltar.
  Artista mostra seus álbuns; gênero mostra artistas.

## Critérios de aceite
- Testes de agrupamento, ordenação, capas e grupos desconhecidos; AppTest da grade.
