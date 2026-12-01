# Podcasts por RSS

Data: 2026-11-28
Pedido: Podcasts por RSS — nova aba, assinar, baixar, retomar e marcar como ouvido

## Escopo
- Nova aba **🎙️ Podcasts**. Assinaturas por conta em `podcasts.json`.
- Assinar pela URL HTTPS do feed RSS 2.0 (com `itunes:*` opcional) ou Atom com `enclosure`.
- Busca do feed no servidor com proteção contra SSRF: só HTTPS, porta 443, hosts que
  resolvem apenas para endereços públicos, até 3 redirecionamentos (todos revalidados),
  timeout de 10 s, feed até 5 MB. XML com `DOCTYPE`/`ENTITY` é recusado.
- Episódios: título, data, duração (`itunes:duration` em s, mm:ss ou hh:mm:ss), descrição
  em texto puro (HTML removido), URL do áudio e GUID. Até 500 por feed.
- **Atualizar** busca o feed de novo e preserva o progresso dos episódios conhecidos.
- **Baixar** grava o áudio (MP3, M4A/AAC ou OGG; até 300 MB) em `podcasts/<feed>/`. Só
  episódios baixados tocam no player; a fila aceita episódios como itens locais.
- **Retomar**: o player informa a posição; ela é guardada por episódio (a cada 5 s de
  diferença, na pausa e na troca). Tocar de novo começa da posição salva.
- **Ouvido**: automático a partir de 95% da duração ou nos últimos 30 s; também manual
  (marcar/desmarcar). Filtro Novos / Em andamento / Ouvidos / Todos.
- Remover assinatura apaga arquivos baixados com confirmação.

## Fora de escopo
- Diretório de busca de podcasts, atualização automática em segundo plano, capítulos.

## Critérios de aceite
- Testes do parser (RSS, Atom, durações, HTML, limites, XML perigoso).
- Testes da validação de URL/IP, redirecionamentos e limite de tamanho com rede simulada.
- Testes de progresso, conclusão automática e manual, e da aba (AppTest).
