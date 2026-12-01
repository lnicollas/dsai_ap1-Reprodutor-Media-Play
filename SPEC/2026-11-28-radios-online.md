# Rádios online

Data: 2026-11-28
Pedido: Rádios online como origem na biblioteca

## Escopo
- Nova origem `radio` na biblioteca: nome, URL do stream (HTTPS), gênero e país
  opcionais. Cadastro na aba Importar (guia **📻 Rádio online**), um por vez ou importando
  M3U/PLS de rádios.
- A URL é validada como os links externos (HTTPS, sem credenciais, host válido) e também
  recusa IPs privados e locais. O servidor nunca acessa o stream: quem toca é o navegador.
- Na Biblioteca, rádios aparecem com o filtro Origem = Rádio e o botão **Ouvir rádio**,
  que pausa a fila e abre um player de rádio separado acima do player principal (o stream
  não passa pelo Web Audio, para funcionar sem CORS). Parar rádio fecha esse player.
- Rádios não entram na fila, no histórico nem nas estatísticas; podem estar em playlists
  manuais, inteligentes (Origem = Rádio) e na busca (`source:radio`).

## Critérios de aceite
- Testes de cadastro, validação (http, IP privado, duplicata), filtros e playlists;
  AppTest do botão Ouvir rádio.
