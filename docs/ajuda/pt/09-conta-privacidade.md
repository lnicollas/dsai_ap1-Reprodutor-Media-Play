# Conta e privacidade

## Preferências
Em **⚙️ Configurações → Preferências**: idioma, página inicial, faixas por página, tema
(Clássico, Escuro, Claro, Alto contraste ou Sépia), tamanho do texto, reduzir animações,
restaurar a última fila e confirmação antes de limpar a fila.

## Segurança
- **Trocar senha** pede a senha atual.
- **Registro de atividades** lista logins, importações, exclusões e backups da conta.
- **🔌 Navidrome** cadastra, testa e remove a conexão com um servidor próprio.
  Use apenas HTTPS público, sem credenciais na URL. A senha é cifrada no servidor
  somente se `MEDIA_PLAY_CREDENTIAL_KEY` estiver configurada; marque **Salvar nesta
  conta** e confirme **Sim, exigir chave de credenciais** para gravar. Nada disso
  aparece no navegador, nos backups ou nos logs.
- **🗑 Excluir conta** apaga a conta e todos os dados; não dá para desfazer.

## Backup
**Dados e backup** mostra o espaço usado e gera um zip com biblioteca, playlists, histórico,
letras, capas e ajustes (os áudios são opcionais). Na restauração, escolha **Mesclar** ou
**Substituir**. O arquivo é conferido antes de qualquer mudança.

## O que o servidor guarda
Só os dados da sua conta, numa pasta separada por usuário. Senhas são guardadas com PBKDF2.
O app não envia dados a serviços externos; rádios e links são abertos pelo seu navegador.
