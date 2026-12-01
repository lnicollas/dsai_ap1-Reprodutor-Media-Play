# Correspondência entre plataformas e decisões de match

Data: 2026-11-29
Pedido: Comparar músicas locais com links e faixas da conta, com candidatos explicáveis, confiança, conflitos de versão, decisões revisadas e prévia/exportação de transferência.

## Situação anterior
O importador de playlists escolhia o primeiro `setdefault` por nome, URL ou caminho e
não permitia revisar ambiguidades; não havia comparação entre uma faixa local e os
links da própria conta.

## Escopo
`core/track_matching.py`, `core/match_store.py` e `ui/track_matching.py`:
- Comparador puro com normalização Unicode/acentos/caixa/pontuação, pontuação
  ponderada (título 55, artista 30, álbum 5, duração 10; ausência contribui zero),
  `SequenceMatcher(autojunk=False)`, versão (live/remix/acústico/remaster) e
  identificadores (ISRC/MusicBrainz) opcionais.
- Estados: forte, revisão necessária, ambígua ou ausente; forte exige pontuação >= 92,
  margem >= 10 sobre o segundo candidato, identidade comprovada e duração conhecida
  (URL igual, mesmo registro, mesmo identificador ou título/artista exatos).
- Conflitos (versões divergentes, identificadores incompatíveis, duração conhecida
  divergente) bloqueiam seleção automática.
- Decisões confirmadas/rejeitadas persistidas por conta em `matching.json`, com
  fingerprint de metadados que invalida decisões desatualizadas.
- Análise pura: sem rede, sem áudio, sem reprodução.

## Critérios de aceite
- Comparador puro com testes de similaridade, confiança, conflito, ausência e ambiguidade.
- Decisões isoladas por conta e com limpeza explícita.
- Painel na Biblioteca com candidatos, confiança, conflito, decisão e estado.
- i18n completo nos 35 catálogos, OpenSpec válido e suíte verde.
