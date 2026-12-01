# Playlists

## Manuais
Crie em **🎵 Playlists**, adicione faixas pela Biblioteca e reordene ou remova quando quiser.

## Inteligentes
Regras escolhem as faixas automaticamente:
- texto (título, artista, álbum, gênero), formato, duração, favorita, metadados incompletos,
  origem e plataforma;
- **nota**, **reproduções**, **última reprodução** e **nunca tocada**.

Combine as regras com **Todas (E)** ou **Qualquer uma (OU)** e use **subgrupos** para misturar
as duas coisas, por exemplo: favoritas **OU** (rock **E** mais de 5 minutos).

## Importar e exportar
Cada playlist baixa como M3U, PLS ou JSON. Para importar, envie um desses arquivos; o
**mapeamento de caminhos** (`C:\Musicas => /home/eu/Musicas`) ajuda quando a playlist veio de
outro computador. Os caminhos só são comparados com a biblioteca, nunca abertos.

## Transferir entre origens
Em **🎵 Playlists → Transferir playlist**, escolha uma playlist manual/inteligente ou envie
um M3U/PLS/JSON e selecione o destino. A prévia usa apenas faixas e links que **já estão
na sua biblioteca**; não acessa nem altera Spotify, YouTube ou outros provedores.
Revise cada posição: escolha um candidato ou **Ignorar** explicitamente. Uma faixa
sem candidato permanece no relatório. Depois de revisar todas, **Aplicar transferência**
cria uma nova playlist nesta conta, sem sobrescrever a original.
O relatório CSV/JSON mantém posições repetidas; a playlist criada consolida repetições
do mesmo ID. Exporte o relatório ou a playlist resultante em M3U, PLS e JSON.
Planos guardados no Community Cloud podem desaparecer após reinício; exporte o relatório
e remova planos antigos quando atingir o limite de 50.

## Navidrome
O painel **🔌 Playlists Navidrome** aparece em **🎵 Playlists** quando há conexão salva.
Ele lista as playlists remotas por página. **Importar playlist** cria uma playlist local
somente com faixas já importadas desta instância, preservando a ordem remota. Posições
cuja faixa ainda não foi importada ficam registradas como pendentes; o app nunca inventa
substituto. Importar a mesma playlist novamente reaproveita a criada antes.

## Fila
- **Tocar depois** e **Adicionar ao final** não interrompem a música atual.
- Só as próximas faixas podem ser movidas ou removidas.
- **🔀 Embaralhar inteligente** evita o mesmo artista em sequência e prioriza as menos tocadas.
- **BPM crescente/decrescente** ordena pelo andamento medido no navegador.
- **💾 Salvar fila como playlist** guarda a ordem atual.
- A última fila volta pausada no próximo login (pode desligar nas Configurações).
