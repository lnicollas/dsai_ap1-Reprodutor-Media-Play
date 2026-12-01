# Configurações da conta

Data: 2026-11-28
Pedido: Configurações da conta — trocar senha, excluir conta, preferências

## Escopo
- Nova aba **⚙️ Configurações**.
- Trocar senha: senha atual + nova (mínimo 12, diferente da atual) + confirmação; novo
  salt PBKDF2.
- Excluir conta: digitar o nome de usuário e a senha; apaga o registro e todo o diretório
  da conta (músicas, playlists, histórico, letras, podcasts) e encerra a sessão.
- Preferências (`preferences.json`): idioma, página inicial, itens por página na
  Biblioteca (10–200), restaurar a última fila ao entrar, confirmação antes de limpar fila.
- Mostrar uso de espaço da conta por tipo de arquivo.

## Critérios de aceite
- Testes de troca de senha (atual errada, curta, igual), exclusão (dados apagados, login
  falha depois) e preferências (validação e padrão); AppTest da aba.
