# Player web sem remontagem ao navegar e editar a fila

Data: 2026-11-27
Pedido: resolva (player remontado de forma intermitente após o histórico de reprodução)

## Problema
Desde 628c858 o componente de áudio roda dentro de `@st.fragment`. Cada evento do
componente (play, pausa, seek, troca de faixa) dispara um rerun do fragmento que, no
corpo do fragmento, chama `st.rerun()` de escopo do app. A instrumentação mostrou que
essa cadeia fragmento → rerun completo às vezes faz o Streamlit descartar e recriar o
iframe: o elemento `<audio>` é recriado e a reprodução é interrompida. O
`browser_check.py` falhava em cerca de 1 a cada 3 execuções; em 769c134 passava 8 de 8.

## Investigação
- Callback `on_change` com `st.rerun()` mantendo o fragmento: reduziu, mas ainda remontava
  (2 de 10), agora em reruns completos simples após uma pausa.
- `runner.fastReruns = false`: piorou (6 de 10).
- Renderizar o player no fim do script, com fragmento: 1 de 10.
- Sem o fragmento: nenhuma remontagem. Dentro de `@st.fragment`, reruns completos às
  vezes recriam o componente no Streamlit 1.67.

## Decisão
- O componente de áudio sai do `@st.fragment`.
- O evento do componente é tratado no callback `on_change`, antes do rerun completo que
  o próprio widget dispara; não há mais `st.rerun()` extra para refletir o estado.
- Para não fechar editores com confirmações de escuta, o servidor envia
  `history_live` (aba Histórico aberta). Com `history_live`, a confirmação é enviada na
  hora e as métricas atualizam ao vivo. Nas demais abas, ela fica pendente e segue no
  próximo evento de transporte (pausa, play, seek, troca ou fim de faixa), ou é enviada
  ao abrir o Histórico.
- Erros de gravação do histórico no callback são guardados na sessão e exibidos junto
  ao player.
- Deduplicação por `sequence`, validação no servidor e acknowledgements continuam iguais.

## Limitação
- Uma confirmação pendente fora da aba Histórico se perde se a página for fechada antes
  de qualquer outro evento de transporte.

## Fora de escopo
- Mudanças nas regras de contagem do histórico.

## Critérios de aceite
- `browser_check.py` passa em execuções repetidas, inclusive "Returning to library
  remounted the player" e "Tocar depois" sem recarregar a mídia.
- `browser_flow.py` e os testes unitários continuam passando.
- Testes unitários cobrem o callback: sequência repetida ignorada, confirmação gravada e
  reconhecida, erro exibido no player e `history_live` só na aba Histórico.
