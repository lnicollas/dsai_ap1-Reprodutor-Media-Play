# Tasks

## 1. Conexão segura por conta

- [x] 1.1 Adicionar `cryptography` a `requirements.txt` e criar `core/navidrome_config.py` com conexão por conta, cifra Fernet derivada de `MEDIA_PLAY_CREDENTIAL_KEY`, recusa sem chave, fingerprint da chave e remoção; verificar com testes de isolamento, chave ausente/trocada e segredo nunca em texto puro.
- [x] 1.2 Criar `core/subsonic_client.py` com validação HTTPS pública, resolução DNS de IPs globais, sem redirects automáticos, headers `u/t/s/v/c/f`, timeout, limites de resposta e erros sem segredos; verificar com testes de SSRF, redirect, payload inválido e sanitização.
- [x] 1.3 Criar `ui/navidrome_settings.py` e integrar em Configurações com testar/salvar/atualizar/remover conexão; documentar PT/EN e chaves de i18n; verificar com AppTest e `test_i18n.py`.

## 2. Catálogo e playlists Subsonic

- [x] 2.1 Criar `core/subsonic_catalog.py` com navegação paginada de artistas, álbuns, faixas e playlists, normalização tolerante de respostas e limites de página; verificar com testes determinísticos de paginação e campos ausentes.
- [x] 2.2 Criar `core/navidrome_library.py` com importação explícita, IDs locais estáveis, deduplicação por `remote_id`, prévia de sincronização com conflitos e sem escrita remota; verificar com testes de repetição, conflito, remoção e isolamento por conta.
- [x] 2.3 Expor navegação, importação e sincronização em `ui/navidrome_library.py` na Biblioteca/Playlists, com documentação PT/EN e i18n; verificar com AppTest e `test_i18n.py`.

## 3. Reprodução autorizada

- [x] 3.1 Criar `core/navidrome_playback.py` com token opaco assinado, escopo por conta/faixa, expiração curta e validação de tipo/tamanho de áudio; verificar com testes de token forjado, expirado e outra conta.
- [x] 3.2 Adicionar `api/routes_navidrome.py` com proxy `Range`, cabeçalhos filtrados e redirecionamentos revalidados; registrar rota em `api/main.py`; verificar com testes FastAPI de seek, conta diversa e falha de streaming.
- [x] 3.3 Integrar o player Streamlit ao gateway com fallback limitado a 30 MB e aviso quando a API não estiver disponível; documentar PT/EN e i18n; verificar com AppTest e teste de browser.

## 4. Integração e fechamento

- [x] 4.1 Rodar suíte completa com dependências de dev, `compileall`, validação OpenSpec estrita dos dois changes e checagem de segredos; verificar com comandos e saída limpa.
- [x] 4.2 Registrar sessão em `prompts.md` e `prompts/sessoes/`, atualizar README/help e medir linhas funcionais sem contar traduções; verificar com `git diff --check` e commit completo.

## Workflow follow-up

- Archive `navidrome-subsonic-integration` após revisão e validação.
- Verificar o resultado arquivado.
