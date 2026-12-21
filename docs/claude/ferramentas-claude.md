# Ferramentas do Claude Code (plugins)

> Detalhe movido do CLAUDE.md da raiz (dez/2026). Regras curtas e críticas ficam lá; aqui o porquê e o histórico.

Esta máquina tem plugins do Claude Code que ampliam o que está disponível — use-os quando couber:

- **superpowers** — fluxo de desenvolvimento dirigido por skills. É a origem dos `docs/superpowers/specs/` e `plans/`. Use `brainstorming` antes de desenhar feature, `writing-plans` para planejar, `test-driven-development` ao implementar e `verification-before-completion` antes de afirmar que algo está pronto.
- **context7** (MCP) — puxa documentação **atualizada** de libs direto da fonte. Use ao mexer com as versões de ponta do projeto (React 19, Tailwind v4, Vite 8, SQLAlchemy 2, Pydantic v2) em vez de confiar na memória.
- **LSP** (Pyright + TypeScript) — inteligência de código real: `hover`, `goToDefinition`, `findReferences`, `documentSymbol`. Prefira o LSP a varrer arquivos no escuro ao navegar tipos/símbolos. Requer os binários `pyright-langserver` e `typescript-language-server` no PATH (via npm).
- **code-review** — revisão automatizada do diff (espelha a skill `/code-review`); use antes de fechar uma feature.
- **semgrep** + **Security Guidance** — varredura estática de vulnerabilidades e guia de libs seguras. Relevante aqui por causa de JWT, isolamento de tenant e upload de arquivos.
- **commit-commands** — `commit` seguindo a convenção (PT-BR sem acentos, uma linha — ver CLAUDE.md). Não use `commit-push-pr`: o fluxo da casa é commit e push direto na `main`, sem PR.
- **playwright** (MCP) — automação de browser / E2E (login, abrir OS, gerar certificado) quando precisar validar fluxo ponta a ponta.
- **frontend-design** / **skill-creator** — design de UI nova e criação de skills próprias do projeto.
- **gh** (GitHub CLI) — autenticado; útil para consultar o repositório no GitHub (não abrimos PR).
