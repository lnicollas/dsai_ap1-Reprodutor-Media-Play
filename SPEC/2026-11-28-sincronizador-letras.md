# Editor e sincronizador de letras

Data: 2026-11-28
Pedido: Editor e sincronizador de letras — marcar o tempo de cada linha tocando a música e
salvar o .lrc

## Escopo
- Editor na aba Tocando Agora para a faixa atual: tabela editável (tempo `mm:ss.xx` e
  texto), colar texto puro para criar linhas, deslocar todos os tempos (±), ordenar,
  pré-visualizar o LRC e salvar como letra enviada da conta.
- Modo sincronizar no player: botão **Marcar linha** (ou Enter / barra de espaço com foco
  no player) grava o tempo atual na próxima linha; **Voltar linha** desfaz; **Concluir**
  envia os tempos ao servidor, que salva o `.lrc`.
- `core/lyrics.py`: `format_stamp`, `build_lrc` (com `[ti:]`/`[ar:]`), `shift_lines` e
  validação (tempos crescentes não obrigatórios; negativos viram 0).

## Critérios de aceite
- Testes de formatação, ida e volta (build → parse), deslocamento e evento do componente.
- Teste no navegador do modo sincronizar.
