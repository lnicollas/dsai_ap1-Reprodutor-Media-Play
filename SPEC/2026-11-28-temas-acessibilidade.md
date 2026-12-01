# Temas e acessibilidade

Data: 2026-11-28
Pedido: chegar a 50 mil linhas com funcionalidades reais no app atual

## Escopo
- Preferência `theme`: Clássico (atual), Escuro, Claro, Alto contraste e Sépia. Cada tema é
  um CSS em `assets/themes/` aplicado depois do `style.css`.
- Preferência `font_scale` (90%, 100%, 115%, 130%) e `reduce_motion` (desliga animações do
  equalizador do painel e transições).
- Alto contraste cumpre WCAG AA (contraste ≥ 4,5:1) nos textos principais; teste calcula o
  contraste das cores declaradas.
- O componente do player recebe o tema e ajusta as próprias cores.

## Critérios de aceite
- Validação das preferências, CSS de cada tema presente, contraste calculado e AppTest.
