# Exportar o histórico

Data: 2026-11-28
Pedido: Exportar o histórico (CSV, Last.fm, ListenBrainz)

## Escopo
Na aba Histórico, **Exportar** com período (Hoje, 7 dias, tudo ou intervalo de datas):
- **CSV** (UTF-8 com BOM, separador `,`): data/hora local, data/hora UTC, título, artista,
  álbum, duração, id da faixa.
- **Last.fm**: o Last.fm não importa arquivos oficialmente. O app gera o CSV aceito por
  importadores de scrobbles (`Artist,Track,Album,Timestamp,Album Artist,Duration`, horário
  UTC), sem login nem envio.
- **ListenBrainz**: JSON no formato de importação (`listened_at` em epoch e
  `track_metadata` com `artist_name`, `track_name`, `release_name` e
  `additional_info.duration_ms`, `submission_client`).
- Nada é enviado a serviços externos.

## Critérios de aceite
- Testes de cada formato (cabeçalhos, fuso, escape de vírgulas e aspas, período) e
  AppTest dos botões.
