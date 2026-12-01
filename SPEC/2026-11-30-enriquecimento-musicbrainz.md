# Enriquecimento de metadados com MusicBrainz

Data: 2026-11-30

## Escopo
- Busca explícita na Biblioteca por título, artista ou identificador MusicBrainz. Nenhuma
  requisição acontece sem autorização da faixa selecionada.
- Somente título, artista e identificadores são enviados. Áudio, caminhos locais,
  senhas e tokens nunca saem da conta.
- Candidatos de gravação mostram pontuação heurística e procedência. Álbum, ano e capa
  dependem do lançamento escolhido, não do primeiro resultado.
- O diff é por campo: título, artista, álbum, artista do álbum, ano e capa. O usuário
  marca cada campo que deseja aplicar; identificadores e procedência são aditivos.
- Identificador informativo `MediaPlay/1.0 (https://github.com/IcsPingu/dsai_ap2-Reprodutor-Media-Play)`,
  endpoint HTTPS fixo, redirecionamentos revalidados, host/IP público, no máximo três
  redirects, timeout de 10 s, JSON até 2 MB, imagem até 10 MB e até três tentativas com
  `Retry-After` limitado a 30 s.
- Um limitador compartilhado no processo espaça requisições em pelo menos 1,1 s,
  incluindo tentativas. Cancelamento é verificado antes de cada espera e leitura.
- Cache de 24 horas, no máximo 200 buscas por conta e limpeza explícita. Ausência de
  capa é informada sem inventar imagem.

## Revisões
- Cada aplicação cria uma revisão `prepared` com cópia exata do arquivo local, capa
  anterior ou sua ausência, identificadores e fingerprints antes/depois.
- A aplicação revalida o alvo sob lock da conta, grava tags verificadas e só então
  registra o estado `applied`. Qualquer falha restaura os componentes alterados e
  registra `failed` com mensagem sem caminhos privados.
- `undone` restaura somente os campos daquela revisão e seus bytes, preservando
  favoritos, notas, histórico, playlists e alterações feitas depois. Se o fingerprint
  posterior mudou, o desfazer é recusado.
- Limites: dez revisões e 1 GB de cópias por conta. Ao atingi-los, a UI pede limpeza
  explícita. Revisões incompletas são marcadas como falhas; nunca viram sucesso por
  inferência.

## Aceite
- Testes determinísticos de cliente sem rede cobrem User-Agent, escape de consulta,
  rate limit, três tentativas, `Retry-After` limitado, redirects inseguros, IP privado,
  tamanho, JSON inválido, capa e cancelamento.
- Testes de sugestões cobrem cache por conta, busca por identificador, escolha de
  lançamento, diff por campo, identificação aditiva e recusa de escolhas inválidas.
- Testes de revisão cobrem aplicação/undo com restauro de bytes e capa, conflito após
  edição posterior, falha injetada, link externo, limites e limpeza.
- AppTest cobre consentimento, busca, revisão, aplicação parcial, desfazer e falha de
  capa sem alterar a biblioteca.
- 65 chaves novas traduzidas nos 42 catálogos e validação OpenSpec estrita.
