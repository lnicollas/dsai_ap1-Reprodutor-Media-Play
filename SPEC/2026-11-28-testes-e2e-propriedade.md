# Testes ponta a ponta das páginas novas e testes de propriedade

Data: 2026-11-28
Pedido: Testes ponta a ponta das páginas novas e testes de propriedade

## Escopo
- `tests/browser_pages.py` (Playwright, roda no job browser do CI): percorre Descobrir,
  Retrospectiva, Podcasts (assinatura e episódio pré-carregados na conta, porque a proteção
  contra SSRF recusa servidores locais), Organizar, Configurações (troca de
  idioma), navegação por álbuns e busca avançada, sem exceções na página.
- Testes de propriedade com Hypothesis (`hypothesis` em requirements-dev):
  - LRC: `parse_lrc(build_lrc(linhas))` preserva tempos e textos;
  - busca: o analisador só termina com resultado ou `SearchSyntaxError`;
  - playlists: exportar → importar preserva as faixas em M3U, PLS e JSON;
  - organizar: nomes gerados são sempre válidos e nunca saem da pasta base;
  - i18n: `t()` nunca falha com qualquer idioma e valores.
- Perfil de CI com número de exemplos fixo e `derandomize` para resultados estáveis.

## Critérios de aceite
- Novo script E2E no CI e testes de propriedade na suíte unitária.
