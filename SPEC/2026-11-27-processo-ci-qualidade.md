# Processo, CI e métricas de qualidade

Data: 2026-11-27
Pedido: Aruma o processo, corrige a ci, cria prompts/sessoes por cobertura cm diff cover

## Contexto
O último commit do `main` (628c858) deixou o CI vermelho:
- `tests/test_history_ui.py` chamava `AppTest.from_file("app.py")` com caminho relativo,
  resolvido contra `tests/` e não contra a raiz do projeto.
- `tests/browser_flow.py` falhava de forma intermitente ao escolher "Link externo" numa
  regra inteligente: a confirmação de escuta do histórico (após 5 s de áudio) dispara um
  rerun que fecha o dropdown no meio da seleção.

## Escopo e decisões
- Corrigir os dois testes sem alterar o comportamento do app.
- `choose_rule_option` repete a seleção (até 3 tentativas) quando um rerun a interrompe.
- Cobertura: `coverage` mede `app`, `core` e `ui`; `diff-cover` compara com o último
  commit da AP1 (`009bb84`) e falha abaixo de 70% de cobertura de linhas novas.
- Duplicação: `jscpd` sobre `app.py`, `core`, `ui`, `tests` e `assets`, limite de 5%.
- Segredos: `gitleaks` varre todo o histórico em cada push e pull request.
- Dependências: Dependabot semanal para `pip` e GitHub Actions.
- Sessões do agente passam a ficar em `prompts/sessoes/AAAA-MM-DD.md`, uma por dia com
  commit de agente, incluindo tokens ou custo da sessão.
- Arquivos gerados (`__pycache__/*.pyc`) deixam de ser versionados.

## Fora de escopo
- Reescrever testes ou trocar framework de testes (continua `unittest`).
- Mudanças de funcionalidade no app.

## Critérios de aceite
- `python -m unittest discover -s tests` passa em Ubuntu e Windows.
- `browser_check.py` e `browser_flow.py` passam no CI.
- Jobs `coverage`, `duplication` e `secrets` verdes no `main`.
- `.github/dependabot.yml` presente.
- `prompts/sessoes/` com a sessão do dia e instruções de formato.
