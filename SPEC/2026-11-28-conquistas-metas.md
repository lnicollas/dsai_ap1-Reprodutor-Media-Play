# Conquistas e metas

Data: 2026-11-28
Pedido: Conquistas e metas na aba Histórico ou Retrospectiva

## Escopo
- Seção **Conquistas e metas** na Retrospectiva.
- `core/achievements.py` calcula conquistas a partir do histórico, biblioteca e
  playlists: primeira música; 10, 100 e 1.000 reproduções; sequência de 3, 7 e 30 dias;
  10 e 50 artistas; 5 gêneros; coruja (10 reproduções entre 0h e 5h); madrugador (10
  entre 5h e 8h); maratona (60 min num dia); álbum completo (todas as faixas de um álbum
  com 3+ faixas); curador (5 playlists); repetição (mesma faixa 10 vezes num dia).
  Cada uma com progresso atual/alvo e data de conquista quando houver.
- Metas semanais por conta (`goals.json`): reproduções, minutos e artistas novos por
  semana (segunda a domingo, fuso de São Paulo). Progresso da semana atual e histórico das
  últimas 8 semanas.

## Critérios de aceite
- Testes de cada conquista, datas, metas e semanas; AppTest da seção.
