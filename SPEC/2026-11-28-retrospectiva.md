# Retrospectiva (estilo "Wrapped")

Data: 2026-11-28
Pedido: Retrospectiva — página de estatísticas do mês ou ano, com gráficos, a partir do
histórico

## Escopo
`core/retrospective.py` (funções puras) e página **🎁 Retrospectiva**:
- Períodos: anos e meses que têm reproduções, no fuso de São Paulo.
- Números: reproduções, minutos ouvidos (duração da faixa, limitada a 1 h por evento;
  eventos novos guardam a duração), músicas, artistas e álbuns diferentes.
- Destaques: top 5 músicas, artistas, álbuns e gêneros; dia mais ativo; maior sequência
  de dias seguidos com reprodução; primeira música do período; descoberta (faixa ouvida
  pela primeira vez no período com mais reproduções).
- Gráficos (`st.bar_chart`): reproduções por dia (mês) ou por mês (ano), por dia da
  semana e por hora do dia.
- Comparação com o período anterior (variação percentual de reproduções).
- Período sem dados mostra mensagem, sem erro.

## Critérios de aceite
- Testes de agregação, fuso, sequência, períodos disponíveis e comparação.
- AppTest da página com histórico sintético.
