# Reprodutor Media Play

Aplicação de reprodução e gerenciamento de músicas desenvolvida em Python com Streamlit.

O sistema permite importar músicas, organizar uma biblioteca, criar playlists, visualizar capas de álbuns e controlar a reprodução de áudio.

## Links de plataformas musicais

A biblioteca também pode guardar links HTTPS de músicas, com título informado
manualmente (artista e álbum são opcionais). O app reconhece Spotify, YouTube,
YouTube Music, Apple Music, Deezer, SoundCloud, Tidal e Amazon Music pelos hosts
listados em `core/sources.py`. Por exemplo, `https://open.spotify.com/track/123`
é Spotify e `https://music.youtube.com/watch?v=123` é YouTube Music.
Outros hosts HTTPS válidos aparecem como **Link externo**, por exemplo
`https://example.org/music/123`. Não há consulta de disponibilidade ou metadados,
login, download nem streaming integrado desses serviços.

São recusados links sem HTTPS, com credenciais, espaços internos, controles ou
hostname inválido. A validação não garante que um site seja seguro: confira o
hostname exibido antes de abrir. Hosts parecidos, como
`open.spotify.com.example.org`, não recebem a identificação Spotify.

URLs equivalentes não criam duplicatas: espaços externos, caixa do hostname,
porta 443 e fragmento são ignorados. Caminho e query são preservados; links
diferentes para a mesma música podem continuar sendo registros distintos.

### Compatibilidade e backup

Antes de usar esta versão, faça backup do diretório de dados das contas
(`storage/private` por padrão, ou `MEDIA_PLAY_DATA`). Preserve também os JSONs
legados `storage/library.json` e `storage/playlists.json`, se existirem.
Faixas antigas sem origem são tratadas como locais;
seus IDs e referências de playlists não mudam. O carregamento não reescreve
os arquivos: os campos adicionais são persistidos no próximo salvamento normal.
Importações locais preservam os links já cadastrados. Metadados de links são
editados apenas no JSON; nenhum arquivo de áudio é acessado para escrever tags.

Para voltar à versão anterior, restaure **o código e o backup de dados juntos**.
A versão antiga não entende registros externos. Não há migração destrutiva nem
remoção automática dos links para permitir downgrade. Contas autenticadas têm
biblioteca, links, capas e playlists separados. O mesmo link pode ter metadados
diferentes em contas diferentes. As escritas usam os locks e JSON atômico do
projeto; no hosting, a persistência ainda depende do disco disponível.

### Reprodução

Biblioteca e playlists podem misturar origens, mas **Reproduzir Áudios Locais**
monta uma fila apenas com MP3, WAV e FLAC locais e informa quantos links foram excluídos.
Os links são abertos manualmente no serviço, nunca automaticamente ao avançar
a fila. Uma coleção só de links não interrompe a reprodução local atual.

O modo web usa o componente de áudio do navegador implementado pelo colega:
play, pausa, seek e avanço usam eventos reais do elemento HTML5, sem tocar áudio
via Pygame no servidor. O modo local Pygame permanece disponível no código.
Links externos nunca são enviados ao componente de áudio. Isso não permite
streaming protegido nem garante persistência dos arquivos no Streamlit Cloud.

### Exemplo: uma playlist com três origens

1. Entre ou crie uma conta. Em **Importar Áudios → Link de Plataforma**, adicione
   `https://open.spotify.com/track/123` com um título.
2. Adicione `https://example.org/music/456` como link genérico.
3. Na aba de arquivos, importe um MP3, WAV ou FLAC seu.
4. Crie uma playlist em **Playlists** e use **+ Playlist** para os três itens
   na biblioteca. Eles permanecem juntos após recarregar.
5. Use **Abrir no serviço** para cada link ou **Reproduzir Áudios Locais da Playlist**
   para o arquivo local. Remover um item da playlist mantém a biblioteca.

Esses URLs ilustram o formato; não garantem músicas disponíveis nos destinos.
O fluxo foi verificado com MP3 silencioso e serviços interceptados, sem acesso
à biblioteca real. Comandos dos testes e limitações estão em `tests/README.md`.

### Origem e plataformas nas playlists inteligentes

Use os filtros **Origem** e **Plataforma** da biblioteca junto aos filtros de
favoritas, formato, artista e álbum. Nas playlists inteligentes, os novos campos
**Origem** e **Plataforma** aceitam comparações igual/diferente; por exemplo,
Origem = Link externo e Plataforma = Spotify.

Novos links compatíveis aparecem na próxima consulta, sem alterar a fila já
tocando. A seleção mostra ações para abrir os links. Reprodução inteligente
também exclui links com aviso; uma seleção só externa não interrompe o áudio.
Links não têm formato de áudio nem duração conhecida: não correspondem a
regras numéricas de duração. Plataforma é derivada da URL validada, não de um
rótulo salvo arbitrariamente. Integração documentada em
`SPEC/2026-11-16-platform-links-integration.md`.

## 🔗 URL

Site: https://media-play-desktop-fxudwyu8pcp2zsjafpha6n.streamlit.app/

## 👥 Dupla

- Adan Alexey
- Luiz Nicollas

## 🛠️ Stack

- **Python** — linguagem principal
- **Streamlit** — interface da aplicação
- **Pygame** — reprodução e controle de áudio
- **Mutagen** — leitura e edição de metadados ID3 dos arquivos MP3
- **Pillow** — processamento das capas dos álbuns
- **JSON** — armazenamento local da biblioteca e das playlists
- **Tkinter** — seleção de diretórios e arquivos

## ▶️ Como rodar

### 1. Clone o repositório

```bash
git clone https://github.com/lnicollas/dsai_ap1-Reprodutor-Media-Play.git
cd dsai_ap1-Reprodutor-Media-Play
```

### 2. Crie um ambiente virtual

No Windows:

```bash
python -m venv .venv
```

Ative o ambiente:

```bash
.venv\Scripts\activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Execute a aplicação

```bash
streamlit run app.py
```

Após a execução, o Streamlit disponibilizará a aplicação no navegador.

## 🤖 Ferramentas

O desenvolvimento foi realizado com auxílio do **Google Antigravity**, utilizado como agente de IA durante a implementação, análise de problemas e evolução do projeto.

Para organizar o desenvolvimento assistido por IA, foi utilizado o **OpenSpec**, framework utilizado para especificação, planejamento e organização das alterações antes da implementação.

O projeto possui o registro dos prompts utilizados em `prompts.md` e as especificações do OpenSpec estão disponíveis na pasta `openspec/`.

## 🧠  IA

A IA utilizada durante o desenvolvimento foi através do agente Google Antigravity.

O modelo foi utilizado como apoio para:

- criação da estrutura inicial do projeto;
- implementação das funcionalidades;
- identificação e correção de erros;
- organização da arquitetura;
- desenvolvimento da interface;
- implementação do sistema de reprodução de áudio;
- gerenciamento da biblioteca e playlists;
- resolução de problemas durante o desenvolvimento.

## 📁 Estrutura principal

```text
├── app.py                  # Aplicação principal
├── core/
│   ├── library.py          # Biblioteca e metadados das músicas
│   ├── player.py           # Reprodução e controles de áudio
│   └── playlist.py         # Gerenciamento de playlists
├── ui/
│   └── components.py       # Componentes da interface
├── assets/
│   └── style.css           # Estilos da aplicação
├── storage/
│   ├── media/              # Arquivos de áudio
│   ├── covers/             # Capas dos álbuns
│   ├── library.json        # Dados da biblioteca
│   └── playlists.json      # Dados das playlists
├── openspec/               # Especificações do projeto
├── prompts.md              # Registro dos prompts utilizados
├── requirements.txt        # Dependências Python
└── packages.txt            # Dependências de sistema
```


## Formatos de áudio (AP2)

Importação por upload ou pasta: MP3, WAV e FLAC. Tags de MP3/WAV são ID3;
FLAC usa comentários Vorbis e suas imagens incorporadas. Sem tags, o nome do
arquivo é usado como título; não há identificação automática pela internet.
O navegador recebe o MIME de cada formato. A reprodução depende do suporte do
navegador ao codec do arquivo. A seleção de pasta nativa é destinada ao uso local.

Para executar os testes com áudio sintético (incluindo decodificação local):

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Especificação: [WAV e FLAC](SPEC/2026-11-13-wav-flac.md).


## AP2: contas e reprodução no navegador

O app continua em Python/Streamlit. Crie uma conta na tela inicial (usuário com
3 a 40 caracteres: letras sem acento, números, `_` ou `-`; senha de pelo menos
12 caracteres). Cada conta começa com biblioteca vazia e tem mídia, capas,
favoritos e playlists separados. Os arquivos originais de `storage/` são preservados.
Use upload na versão web; acesso a pastas do servidor fica desabilitado.

**Dados temporários no Streamlit Community Cloud:** por decisão da dupla, não há
armazenamento externo. Contas, uploads e playlists podem desaparecer em reinícios
ou redeploys. Mantenha os arquivos originais. O app exibe esse aviso no login e sidebar.
Localmente, `MEDIA_PLAY_DATA` permite escolher um diretório; o padrão é `storage/private`.
O SQLite contém somente contas; biblioteca e playlists continuam em JSON.

### Navidrome (opcional)

Uma conexão por conta pode ser salva em **Configurações → Segurança**. Ela exige
`MEDIA_PLAY_CREDENTIAL_KEY` (mínimo de 16 caracteres) no servidor; sem essa chave nada é
gravado e a troca de chave não sobrescreve a conexão anterior. O catálogo é somente leitura
e a importação cria referências locais estáveis, sem escrever no servidor remoto.

Para reproduzir pelo gateway da API opcional, defina `MEDIA_PLAY_API_BASE_URL` no
Streamlit (`http://127.0.0.1:8000` localmente ou uma origem HTTPS pública). A API pode
usar `MEDIA_PLAY_CORS_ORIGINS` para limitar origens; o padrão é permitir qualquer origem
sem credenciais. Sem API, o player faz download direto limitado a 30 MB e avisa na tela.
O SQLite também guarda apenas índices opacos de tokens de reprodução, nunca senhas,
URLs autenticadas ou tokens do Subsonic.

O áudio toca exclusivamente no navegador no modo web. Use os controles nativos
para play, pausa, posição e volume; os botões abaixo controlam anterior, próxima,
parada, aleatório e repetição. Se o navegador bloquear autoplay, clique em Play.
Filtros e favoritos estão na aba Biblioteca de Mídias.

### Testes e CI

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium
python tests/browser_check.py
```

O teste de navegador cria dados e servidor temporários, encerrando-os ao terminar.
Opcionalmente, `BROWSER_EXECUTABLE` aponta para Chrome/Edge já instalado.
GitHub Actions roda testes Python em Windows/Ubuntu e navegador em Ubuntu a cada
push/PR. O workflow precisa ser enviado ao GitHub para aparecer em Actions.

### Publicação no Streamlit Community Cloud

1. Envie as alterações para o fork que pertence à dupla, preservando o histórico.
2. Configure o app do Community Cloud para esse fork, branch e `app.py`.
3. Aguarde instalar requirements e confirme o workflow verde no GitHub.
4. Abra a URL em duas sessões distintas; crie contas de teste e importe os três formatos.
5. Verifique play/pausa, seek, próxima, avanço automático, favoritos e isolamento.

Não reutilize a URL dos autores como evidência de deploy das alterações do fork.
A nova versão ainda precisa ser validada na URL pública. Não há dependência de Vercel.
Especificação: [Web, contas, biblioteca e CI](SPEC/2026-11-13-web-users-library.md).


## Playlists inteligentes

Na aba **Playlists**, abra **Criar playlist inteligente**, informe um nome e monte
as regras. Por exemplo: Favorita = Sim + Formato = FLAC, combinando **Todas (E)**.
Também é possível combinar artistas/gêneros por **Qualquer uma (OU)** e impor limites
de duração, ordenação e quantidade. Use **Pré-visualizar seleção** antes de salvar.

As regras ficam salvas na conta. Os resultados são recalculados a partir da biblioteca
atual; importar músicas ou mudar favoritas/metadados pode alterar a seleção seguinte.
Use **Reproduzir seleção inteligente** para iniciar a fila. A fila em execução não é
alterada automaticamente. Para modificar integrantes, edite as regras; playlists manuais
continuam com adição/remoção individual na seção separada da mesma aba.

Especificação: [Playlists inteligentes](SPEC/2026-11-16-smart-playlists.md).


## Fila editável

Na Biblioteca, abra **Adicionar à fila** e escolha **Tocar depois** ou **Adicionar ao
final**. É possível enfileirar a mesma música mais de uma vez. Na aba **Tocando Agora**,
use **Subir**, **Descer** e **Remover da fila** nas próximas faixas. **Limpar próximas**
mantém a atual e o histórico. Essas ações não excluem músicas nem alteram playlists.

A atual e as anteriores ficam protegidas. Uma edição mantém posição, pausa e volume;
se a fila estiver vazia, adicionar seleciona a primeira faixa sem autoplay. Uma edição
explícita desativa aleatório e preserva a ordem visível como nova base. O tempo restante
é estimado, não inclui ciclos de repetição e usa zero para durações inválidas.
A fila fica somente na sessão. Reproduzir uma playlist inteira substitui a fila.

Especificação: [Fila editável](SPEC/2026-11-18-editable-queue.md).


## Histórico e estatísticas

A aba **Histórico** mostra reproduções confirmadas da conta e ranking das mais ouvidas.
Uma reprodução conta após 5 segundos efetivos, ou metade de uma faixa mais curta.
Pausa, seek e atualizações da interface não contam como novas reproduções. Reproduzir
novamente ou um ciclo de repetição gera outra tentativa, que precisa atingir o mínimo.
Abrir links de Spotify/YouTube e outros serviços não gera registro de reprodução.

Filtre por **Hoje**, **Últimos 7 dias** ou **Todo o histórico**; horários usam São Paulo.
Há ações para tocar novamente e adicionar ao final da fila. Arquivos indisponíveis
continuam no histórico, com os botões desabilitados. **Limpar meu histórico** pede
confirmação e remove os registros da conta, preservando biblioteca, playlists e áudio.

O histórico também é temporário no Community Cloud. As estatísticas contam reproduções
confirmadas; não afirmam audição humana nem estimam tempo ouvido pela duração das faixas.
Especificação: [Histórico por usuário](SPEC/2026-11-19-listening-history.md).

## Letras sincronizadas

Na aba **Tocando Agora**, **📝 Letra desta música** aceita um `.lrc` ou `.txt` (até
256 KB). O player destaca e rola a linha atual. Sem envio, o app usa um `.lrc` com o
mesmo nome do áudio na mesma pasta ou a letra embutida (`SYLT`/`USLT` no ID3,
`LYRICS` no FLAC). Especificação: [Letras LRC](SPEC/2026-11-28-letras-lrc.md).

## Equalizador e volume

**🎚️ Equalizador e volume** tem 5 bandas (60 Hz a 14 kHz, ±12 dB) com predefinições,
normalização entre faixas (ReplayGain da tag ou medição no navegador) e transição suave
de até 12 s. Cada faixa pode ter ganho próprio. A transição abaixa o volume no fim e
sobe no início da próxima, sem sobrepor as faixas. Com os ajustes padrão o Web Audio não
é usado. Especificação: [Equalizador](SPEC/2026-11-28-equalizador-normalizacao.md).

## Descobrir e Retrospectiva

**✨ Descobrir** lista as mais tocadas, as esquecidas (sem tocar há N dias), as nunca
tocadas e as parecidas com uma faixa, com o motivo de cada sugestão (artista, álbum,
gênero, duração, playlists em comum e sequências do histórico).
**🎁 Retrospectiva** resume um mês ou ano: reproduções, minutos, tops, dia mais ativo,
maior sequência, descoberta e gráficos por dia, dia da semana e hora.
Especificações: [Recomendações](SPEC/2026-11-28-recomendacoes.md) e
[Retrospectiva](SPEC/2026-11-28-retrospectiva.md).

## Importar e exportar playlists

Cada playlist (manual ou inteligente) baixa como **M3U**, **PLS** ou **JSON**. Em
**📥 Importar playlist**, envie um desses arquivos e, se precisar, um mapeamento de
caminhos (`C:\Musicas => /home/eu/Musicas`). As faixas são encontradas por URL,
caminho, nome do arquivo ou título + artista; caminhos nunca são abertos. Nas contas web
a exportação traz só o nome do arquivo.
Especificação: [Playlists](SPEC/2026-11-28-playlists-importar-exportar.md).

## Edição de tags

**✏️ Editar** grava título, artista, álbum, artista do álbum, ano, gênero, número da
faixa e capa no próprio arquivo (MP3, WAV e FLAC). O arquivo é relido para conferir e
restaurado se algo falhar. **🏷️ Editar tags em lote** altera várias faixas de uma vez e
**🔄 Reler tags do arquivo** traz de volta o que está gravado.
Especificação: [Edição de tags](SPEC/2026-11-28-edicao-tags.md).

## Podcasts

A aba **🎙️ Podcasts** assina feeds RSS/Atom por HTTPS (o servidor só acessa hosts
públicos), baixa episódios MP3/M4A/OGG, retoma de onde você parou e marca como ouvido
perto do fim ou manualmente. Especificação: [Podcasts](SPEC/2026-11-28-podcasts-rss.md).

## Idiomas

A interface está em 43 idiomas: português, inglês, espanhol, francês, italiano, alemão,
holandês, polonês, russo, turco, japonês, chinês simplificado, coreano, ucraniano, tcheco,
sueco, dinamarquês, norueguês, finlandês, grego, húngaro, romeno, búlgaro, croata, sérvio,
esloveno, eslovaco, lituano, letão, estoniano, catalão, indonésio, malaio, vietnamita,
tailandês, filipino, suaíli, hindi, bengali, árabe, hebraico, persa e urdu. Em árabe,
hebraico, persa e urdu a página passa a ser lida da direita para a esquerda. O seletor fica
na barra lateral; o padrão segue o navegador e pode ser salvo nas Configurações. Os
catálogos estão em `locales/`; `python scripts/i18n_extract.py --missing` mostra o que falta
traduzir. Especificações: [Idiomas](SPEC/2026-11-28-idiomas.md) e
[Idiomas adicionais](SPEC/2026-11-28-idiomas-adicionais.md).

## Temas, avaliações, karaokê e importação

Em **⚙️ Configurações** escolha o tema (clássico, escuro, claro, alto contraste ou sépia), o
tamanho do texto e a redução de animações. Cada faixa recebe de 0 a 5 estrelas, usadas em
filtros, ordenação, busca (`nota:4`) e playlists inteligentes. A fila ganhou embaralhamento
inteligente (evita o mesmo artista em sequência) e ordenação por BPM, medido no navegador.
O modo karaokê mostra a letra sincronizada em tela cheia (Esc sai). A aba
**🗂️ iTunes / Rhythmbox** traz notas, favoritas, contagens e playlists de outro player para
faixas já importadas. Há ainda a central **❓ Ajuda**, o registro de atividades da conta e
mapas de calor na Retrospectiva. Especificações:
[Temas](SPEC/2026-11-28-temas-acessibilidade.md), [Avaliações](SPEC/2026-11-28-avaliacoes.md),
[BPM](SPEC/2026-11-28-embaralhamento-bpm.md), [Karaokê](SPEC/2026-11-28-karaoke.md),
[Importar](SPEC/2026-11-28-importar-bibliotecas.md), [Ajuda](SPEC/2026-11-28-ajuda.md),
[Atividades](SPEC/2026-11-28-atividades.md) e [Mapa de calor](SPEC/2026-11-28-mapa-calor.md).

## Player: visualizador, controles e letras

Em **🎚️ Equalizador e volume** escolha o visualizador (espectro, osciloscópio ou ambos);
a forma de onda da faixa é clicável. O player tem marcadores, loop A-B, velocidade de
0,5× a 2×, timer para dormir e atalhos de teclado (`?` mostra a lista). Em **✍️ Editar e
sincronizar letra**, edite os tempos ou use **🎯 Sincronizar no player** para marcar cada
verso tocando a música. Especificações: [Visualizador](SPEC/2026-11-28-visualizador.md),
[Controles](SPEC/2026-11-28-controles-player.md) e
[Sincronizador](SPEC/2026-11-28-sincronizador-letras.md).

## Biblioteca: navegação, busca e organização

A Biblioteca exibe Lista, Artistas, Álbuns ou Gêneros com grade de capas. A busca aceita
sintaxe avançada (`artist:"pink floyd" year:1970..1979 -genre:jazz OR fav:sim`). A aba
**🧹 Organizar** encontra duplicatas, limpa registros e arquivos órfãos e renomeia arquivos
pelas tags com prévia. Rádios online entram como origem própria, com player separado.
Especificações: [Navegação](SPEC/2026-11-28-navegacao-biblioteca.md),
[Busca](SPEC/2026-11-28-busca-avancada.md), [Duplicatas](SPEC/2026-11-28-duplicatas-limpeza.md),
[Organizar](SPEC/2026-11-28-organizar-arquivos.md) e [Rádios](SPEC/2026-11-28-radios-online.md).

## Playlists, fila, histórico e conta

Playlists inteligentes aceitam subgrupos E/OU e regras pelo histórico (reproduções,
última reprodução, nunca tocada). A fila pode virar playlist e é restaurada pausada no
próximo login. O Histórico exporta CSV, CSV para importadores do Last.fm e JSON do
ListenBrainz; a Retrospectiva mostra conquistas e metas semanais. Em **⚙️ Configurações**
há preferências, troca de senha, exclusão da conta, uso de espaço e backup/restauração em
zip. Especificações: [v2](SPEC/2026-11-28-playlists-inteligentes-v2.md),
[Fila](SPEC/2026-11-28-fila-v2.md), [Exportar](SPEC/2026-11-28-exportar-historico.md),
[Conquistas](SPEC/2026-11-28-conquistas-metas.md),
[Configurações](SPEC/2026-11-28-configuracoes-conta.md) e [Backup](SPEC/2026-11-28-backup-conta.md).

## Testes

```bash
python -m unittest discover -s tests          # unitários, AppTest e Hypothesis
python tests/browser_check.py                 # player no navegador (Playwright)
python tests/browser_flow.py                  # fluxo de contas, links e playlists
python tests/browser_pages.py                 # páginas novas e troca de idioma
```

## Documentação do núcleo (para desenvolvimento)

O produto é o app Streamlit. A pasta `api/` não faz parte dele: é uma referência técnica
de como as funções de `core/` (biblioteca, playlists, fila e histórico) são usadas fora
da interface, com as mesmas regras de conta e validação, coberta por testes. Não é
implantada nem divulgada aos usuários.

Para explorar localmente as funções do núcleo pela documentação interativa:

```bash
pip install -r requirements-api.txt
uvicorn api.main:app --port 8000      # http://localhost:8000/docs
```

Detalhes: [SPEC/2026-11-28-api-rest.md](SPEC/2026-11-28-api-rest.md).
