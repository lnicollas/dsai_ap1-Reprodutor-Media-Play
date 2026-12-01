# Embaralhamento inteligente e BPM

Data: 2026-11-28

## Escopo
- `core/smart_shuffle.py`: embaralha evitando o mesmo artista e o mesmo álbum em sequência
  sempre que possível; opção de priorizar menos tocadas (peso pelo histórico); semente
  reprodutível para testes.
- BPM: o navegador estima o andamento da faixa atual (energia em blocos + autocorrelação,
  60–200 BPM) e envia ao servidor, que guarda `bpm` na biblioteca. BPM também pode ser
  editado à mão.
- Modo "Sessão de energia": ordena a fila por BPM crescente ou decrescente.
- Na fila: botões Embaralhar inteligente e Ordenar por BPM (só as próximas faixas).

## Critérios de aceite
- Testes de propriedade do embaralhamento (mesmas faixas, sem artistas vizinhos quando há
  solução), ordenação por BPM e gravação do evento do componente.
