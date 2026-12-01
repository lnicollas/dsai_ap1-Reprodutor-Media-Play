# navidrome-connection Specification

## Purpose

Permitir que cada conta conecte sua própria instância Navidrome por HTTPS sem
expor credenciais e sem transformar o servidor da aplicação em proxy aberto.

## Requirements

### Requirement: Conexão privada da conta
O sistema SHALL permitir cadastrar, testar, atualizar e remover uma conexão
Navidrome por conta autenticada, sem mostrar o segredo salvo na UI.

#### Scenario: Outra conta
- **WHEN** outra conta acessa a configuração ou tenta usar a conexão
- **THEN** não vê endereço privado, credenciais, catálogo ou ações da primeira

### Requirement: Criptografia obrigatória em repouso
O sistema SHALL persistir credenciais somente criptografadas e autenticadas
com chave configurada no servidor; SHALL recusar salvar sem a chave.

#### Scenario: Falta de chave
- **WHEN** a chave do servidor não está configurada ou não é válida
- **THEN** não grava senha nem token, e explica como habilitar a conexão

#### Scenario: Chave trocada
- **WHEN** a chave muda e o segredo anterior não pode ser decifrado
- **THEN** a conexão falha sem vazar dados nem substituir o segredo antigo

### Requirement: Destino de rede validado
O sistema SHALL aceitar somente domínio público HTTPS sem credenciais
embutidas, recusar IPs privados/loopback e impedir redirecionamentos a destinos inseguros.

#### Scenario: DNS rebinding ou redirect
- **WHEN** a resposta DNS ou um redirect leva a endereço privado
- **THEN** a requisição é bloqueada antes de enviar a credencial

### Requirement: Falhas e limites controlados
O sistema SHALL impor limites de tempo, tamanho e páginas, e mostrar erros
sem incluir segredos, URLs autenticadas ou dados internos nos logs.

#### Scenario: Servidor fora do ar
- **WHEN** a conexão expira ou o servidor retorna falha
- **THEN** a conta recebe erro recuperável e mantém seus dados locais intactos

### Requirement: Exclusão da conexão
O sistema SHALL apagar as credenciais ao remover a conexão ou excluir a conta;
backups comuns SHALL omitir quaisquer segredos.

#### Scenario: Excluir conta
- **WHEN** o dono exclui sua conta
- **THEN** a conexão e seus segredos persistidos deixam de existir
